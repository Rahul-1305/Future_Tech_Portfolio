"""Repeatable offline retrieval and extractive-answer benchmark on synthetic data."""
import json,tempfile,math,statistics,datetime
from pathlib import Path
from .storage import Store
from .ingestion import text_document,index_extracted
from .answering import answer
ROOT=Path(__file__).resolve().parent.parent
def corpus_data():return json.loads((ROOT/"data/demo_corpus.json").read_text(encoding="utf-8"))
def load_demo(store,cid):
    return [index_extracted(store,cid,text_document(d["title"],d["text"])) for d in corpus_data()]
def run_benchmark(modes=("bm25","hybrid_local"),top_k=5,suite="development"):
    if suite not in {"development","transfer"}:raise ValueError("Unknown benchmark suite")
    transfer=suite=="transfer"
    cases=json.loads((ROOT/("data/transfer_cases.json" if transfer else "data/evaluation_cases.json")).read_text(encoding="utf-8"))
    documents=json.loads((ROOT/"data/transfer_corpus.json").read_text(encoding="utf-8")) if transfer else corpus_data()
    results=[]
    with tempfile.TemporaryDirectory() as tmp:
        db=Store(Path(tmp)/"evaluation.db")
        for document in documents:index_extracted(db,"default",text_document(document["title"],document["text"]))
        for mode in modes:
            details=[]
            for c in cases:
                r=answer(db,"default",c["question"],retrieval=mode,top_k=top_k,save=False)
                rank=next((i for i,s in enumerate(r["sources"],1) if s["title"]==c["source"]),None)
                source_ok=rank is not None
                answer_ok=(r["abstained"] if c["source"] is None else not r["abstained"] and c["expected"].casefold() in r["answer"].casefold() and any(s["title"]==c["source"] and s["citation"] in r["citations"] for s in r["sources"]))
                details.append({**c,"rank":rank,"source_retrieved":source_ok,"passed":answer_ok,"abstained":r["abstained"],"answer":r["answer"],"latency_ms":r["trace"]["total_ms"]})
            supported=[r for r in details if r["source"]]
            unknown=[r for r in details if not r["source"]]
            latencies=sorted(r["latency_ms"] for r in details)
            results.append({"retrieval":mode,"cases":len(details),"recall_at_k":round(sum(r["source_retrieved"] for r in supported)/len(supported),4),"mrr_at_k":round(sum(1/r["rank"] if r["rank"] else 0 for r in supported)/len(supported),4),"answer_accuracy":round(sum(r["passed"] for r in supported)/len(supported),4),"abstention_rate_on_unknown":round(sum(r["abstained"] for r in unknown)/len(unknown),4),"overall_pass_rate":round(sum(r["passed"] for r in details)/len(details),4),"p95_latency_ms":latencies[math.ceil(len(latencies)*.95)-1],"median_latency_ms":round(statistics.median(latencies),2),"details":details})
    return {"dataset":"EvidenceLens independent-corpus synthetic transfer suite" if transfer else "EvidenceLens synthetic development benchmark v2","suite":suite,"top_k":top_k,"answerable_cases":sum(bool(c["source"]) for c in cases),"unanswerable_cases":sum(not c["source"] for c in cases),"corpus_documents":len(documents),"runs":results,"scope":"Local synthetic benchmark; not real-world LLM quality or a production performance benchmark."}
