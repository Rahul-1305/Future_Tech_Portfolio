"""FTS5 BM25, local reranking, cached dense embeddings and reciprocal rank fusion."""
from collections import Counter
import re,math,time
from .providers import ModelError

STOP=set("""a an and are as at be been by can could did do does for from had has have how i if in into is it its may of on or our please should so than that the their them then there these they this those to up was were what when where which who why will with would you your me tell find get know give about information details explain much many long need allowed according policy policies""".split())
GENERIC=set("early quickly often frequently much many long time period required require requirement needs need maximum max minimum before after during deadline take occur weekdays days day weeks week years year minutes minute hours hour must should can per business calendar new around within cost watch bring times monthly yearly annual notice".split())
ALIASES={
    "escorts":"accompany","escort":"accompany","accompanied":"accompany","accompanies":"accompany","transportation":"transit","subsidy":"allowance","claim":"allowance","claims":"allowance","audited":"audit","auditing":"audit","communicated":"communicat","communication":"communicat","supplier":"vendor","suppliers":"vendor","vendors":"vendor",
    "assessment":"review","assessments":"review","reviews":"review",
    "nightly":"night","remotely":"remote",
    "stipend":"allowance","rollout":"deploy","rollouts":"deploy",
    "watch":"monitor","monitoring":"monitor","monitors":"monitor",
    "retention":"retain","retained":"retain","retaining":"retain",
    "acknowledgment":"acknowledg","acknowledgement":"acknowledg","acknowledged":"acknowledg","acknowledge":"acknowledg",
    "response":"acknowledg","clearance":"approv","capped":"cap","approvals":"approv","approval":"approv","approve":"approv","approved":"approv",
    "reimbursement":"reimburs","reimburse":"reimburs","reimbursed":"reimburs",
    "release":"release","releases":"release","released":"release",
    "records":"record","credentials":"credential","submitted":"submit","submitting":"submit",
    "required":"requir","requirement":"requir","requires":"requir","requiring":"requir",
    "financial":"financial","international":"international","status":"status","access":"access",
}
def rewrite(text):
    text=re.sub(r"\bp([1-5])\b",r"severity \1",text,flags=re.I)
    return re.sub(r"\bprofessional development\b","learning development",text,flags=re.I)
def raw_tokens(text):return [t for t in re.findall(r"[^\W_]+",rewrite(text).casefold(),re.UNICODE) if (t not in STOP and len(t)>1) or t.isdigit()]
def stem(s):
    if s in ALIASES:return ALIASES[s]
    if len(s)>5 and s.endswith("ies"):return ALIASES.get(s[:-3]+"y",s[:-3]+"y")
    if len(s)>5 and s.endswith("ing"):return s[:-3].rstrip(s[-4]) if s[-4]==s[-5] else s[:-3]
    if len(s)>4 and s.endswith("ed"):return s[:-2]
    if len(s)>4 and s.endswith("s") and not s.endswith("ss"):return ALIASES.get(s[:-1],s[:-1])
    return s
def tokens(text):return [stem(x) for x in raw_tokens(text)]
def concepts(text):return {stem(t) for t in raw_tokens(text) if t not in GENERIC}
def expression(q):
    # Literal FTS words plus selected domain aliases, never raw user FTS syntax.
    words=list(dict.fromkeys(raw_tokens(q)))
    for w in words[:]:
        alias=ALIASES.get(w)
        if alias and alias not in words:words.append(alias)
    return " OR ".join('"'+w+'"' for w in words[:30])
def charvec(text):
    s=" "+" ".join(raw_tokens(text))+" "
    return Counter(s[i:i+3] for i in range(len(s)-2))
def sparse_cos(a,b):
    dot=sum(n*b[k] for k,n in a.items());na=sum(n*n for n in a.values());nb=sum(n*n for n in b.values())
    return dot/math.sqrt(na*nb) if na and nb else 0
def dense_cos(a,b):
    if len(a)!=len(b):raise ModelError("Cached embedding dimension differs from query. Change the model tag or rebuild embeddings.")
    dot=sum(x*y for x,y in zip(a,b));na=sum(x*x for x in a);nb=sum(y*y for y in b)
    return max(-1,min(1,dot/math.sqrt(na*nb))) if na and nb else 0
def vector_text(row):return row["title"]+" / "+row["heading"]+"\n"+row["body"]

def cache_vectors(store,cid,rows,provider):
    cache=store.cached_embeddings(cid,provider.model_key)
    missing=[row for row in rows if row["id"] not in cache]
    for i in range(0,len(missing),24):
        batch=missing[i:i+24];vectors=provider.embeddings([vector_text(row) for row in batch])
        new={row["id"]:vector for row,vector in zip(batch,vectors)}
        store.put_embeddings(new,provider.model_key);cache.update(new)
    return cache,len(missing)

def retrieve(store,cid,question,mode,k,provider=None):
    started=time.perf_counter();rows=store.corpus(cid)
    meta={"corpus_chunks":len(rows),"new_embeddings":0,"cache_hits":0,"mode":mode}
    if not rows:return [],meta|{"retrieval_ms":0}
    lex=store.lexical(cid,expression(question))
    qterms=set(tokens(question));qvec=charvec(question)
    if not qterms:return [],meta|{"retrieval_ms":0}
    freq=Counter(t for row in rows for t in set(tokens(vector_text(row))) if t in qterms)
    weights={q:math.log(1+(len(rows)-freq[q]+.5)/(freq[q]+.5)) for q in qterms}
    denominator=sum(weights.values()) or 1
    lmax=max(lex.values(),default=1) or 1
    semantics={}
    if mode=="hybrid_dense":
        if provider is None:raise ModelError("Dense retrieval requires an embedding provider.")
        cache,new=cache_vectors(store,cid,rows,provider)
        query=provider.embeddings([question])[0]
        semantics={row["id"]:dense_cos(query,cache[row["id"]]) for row in rows}
        meta.update(new_embeddings=new,cache_hits=len(rows)-new,embedding_model=provider.embed_model)
    ranked=[]
    lexical_rank={id:i for i,(id,_) in enumerate(sorted(lex.items(),key=lambda x:(-x[1],x[0])),1)}
    semantic_rank={id:i for i,(id,_) in enumerate(sorted(semantics.items(),key=lambda x:(-x[1],x[0])),1)}
    for row in rows:
        id=row["id"];text=vector_text(row);rt=set(tokens(text))
        coverage=sum(weights[t] for t in qterms&rt)/denominator
        bm=lex.get(id,0)/lmax
        char=sparse_cos(qvec,charvec(text))
        if mode=="bm25":
            if id not in lex:continue
            score=bm
        elif mode=="hybrid_local":
            if id not in lex or (coverage<.13 and char<.16):continue
            score=.55*bm+.30*coverage+.15*char
        elif mode=="hybrid_dense":
            dense=semantics[id]
            # RRF handles heterogeneous ranking scales; lexical and dense candidates
            # must still pass a simple minimum-evidence heuristic.
            if (id not in lex or coverage<.10) and dense<.48:continue
            rrf=(1/(30+lexical_rank[id]) if id in lexical_rank else 0)+1/(30+semantic_rank[id])
            score=.65*(rrf*15.5)+.20*coverage+.15*max(0,dense)
        else:raise ValueError("Unknown retrieval mode.")
        ranked.append({**row,"citation":"C"+str(id),"score":round(score,4),"bm25":round(lex.get(id,0),5),"coverage":round(coverage,4),"char_similarity":round(char,4),"dense_similarity":round(semantics[id],4) if id in semantics else None})
    ranked.sort(key=lambda r:(-r["score"],r["id"]))
    # Limit near-identical chunks from overlapping windows while preserving diverse sources.
    picked=[]
    for row in ranked:
        if any(r["doc_id"]==row["doc_id"] and sparse_cos(charvec(r["body"]),charvec(row["body"]))>.85 for r in picked):continue
        picked.append(row)
        if len(picked)>=k:break
    meta["retrieval_ms"]=round((time.perf_counter()-started)*1000,2)
    return picked,meta
