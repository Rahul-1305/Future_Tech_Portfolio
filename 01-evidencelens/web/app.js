"use strict";
const $ = id => document.getElementById(id);
const state = {cid:localStorage.getItem("el-collection")||"default",key:sessionStorage.getItem("el-key")||"",collections:[],docs:[],history:[],settings:null,response:null,question:"",view:"ask",editId:null,replId:null,report:null,askEpoch:0};
function element(tag,cls,text){const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=String(text);return e}
function button(text,cls,fn){const e=element("button",cls,text);e.type="button";e.addEventListener("click",fn);return e}
function notify(text,error=false){$("notice").textContent=text;$("notice").classList.toggle("error",error);$("notice").hidden=false}
function clearNotice(){$("notice").hidden=true}
function route(path,cid=state.cid){return path+(path.includes("?")?"&":"?")+"cid="+encodeURIComponent(cid)}
async function api(path,options={}){
    const headers=new Headers(options.headers||{});if(state.key)headers.set("Authorization","Bearer "+state.key);
    let body=options.body;if(body!==undefined&&!(body instanceof FormData)){body=JSON.stringify(body);headers.set("Content-Type","application/json")}
    const res=await fetch(path,{...options,headers,body});
    let data;try{data=await res.json()}catch{throw new Error("Server returned an unexpected response.")}
    if(res.status===401&&path!=="/health"){if(!$("authDialog").open)$("authDialog").showModal();throw new Error("API key required.")}
    if(!res.ok){const detail=typeof data.detail==="string"?data.detail:Array.isArray(data.detail)?data.detail.map(x=>x.msg).join("; "):"Request failed";throw new Error(detail)}
    return data;
}
async function busy(btn,fn){btn.disabled=true;try{clearNotice();await fn()}catch(e){notify(e.message,true)}finally{btn.disabled=false}}
function activeCollection(){return state.collections.find(c=>c.id===state.cid)}
function switchView(view){
    state.view=view;for(const name of ["ask","library","evaluation"]){$(name+"View").hidden=name!==view;document.querySelector('[data-view="'+name+'"]').classList.toggle("active",name===view)}
    $("viewLabel").textContent=({ask:"Ask questions",library:"Document library",evaluation:"Evaluation"})[view];
    if(view==="evaluation"&&!state.report)void loadReport();
}
document.querySelectorAll(".nav-btn").forEach(b=>b.addEventListener("click",()=>switchView(b.dataset.view)));
async function initialize(){
    const health=await api("/health");
    $("connection").textContent=health.authentication_required?"Protected workspace":"Local workspace";
    if(health.authentication_required&&!state.key){$("authDialog").showModal();return}
    state.settings=await api("/api/settings");
    $("provider").replaceChildren(...state.settings.providers.map(p=>{const o=element("option","",p.name+" · "+p.chat_model);o.value=p.id;return o}));
    await reload();
}
async function reload(){
    const data=await api("/api/collections");
    state.collections=data.collections;
    if(!state.collections.some(x=>x.id===state.cid))state.cid="default";
    localStorage.setItem("el-collection",state.cid);
    $("collection").replaceChildren(...state.collections.map(c=>{const o=element("option","",c.name);o.value=c.id;return o}));
    $("collection").value=state.cid;$("collectionLabel").textContent=activeCollection()?.name||"Knowledge base";$("deleteCollection").hidden=state.cid==="default";
    const cid=state.cid;
    const [docs,stats,history]=await Promise.all([api(route("/api/documents",cid)),api(route("/api/stats",cid)),api(route("/api/history",cid))]);
    if(cid!==state.cid)return;
    state.docs=docs.documents;state.history=history.history;
    $("navDocs").textContent=stats.documents;$("topStat").textContent=stats.documents+" document"+(stats.documents===1?"":"s");
    for(const [id,key] of [["docCount","documents"],["chunkCount","chunks"],["questionCount","saved_questions"],["helpfulCount","helpful"]])$(id).textContent=stats[key];
    $("emptyState").hidden=stats.documents>0;$("suggestions").hidden=stats.documents===0;
    renderDocs();renderHistory();
}
function resetAnswer(){state.askEpoch++;state.response=null;state.question="";$("welcome").hidden=false;$("answerPane").hidden=true;$("answerFooter").hidden=true;$("sourceCount").textContent="0";$("evidenceSubtitle").textContent="Retrieved source passages";$("sourceList").replaceChildren(element("div","source-empty","Sources appear here after you ask a question."));$("sendQuestion").disabled=false}
$("collection").addEventListener("change",async()=>{state.cid=$("collection").value;resetAnswer();clearNotice();try{await reload()}catch(e){notify(e.message,true)}});
$("newCollection").addEventListener("click",()=>busy($("newCollection"),async()=>{const name=prompt("Collection name");if(!name?.trim())return;const c=await api("/api/collections",{method:"POST",body:{name:name.trim()}});state.cid=c.id;resetAnswer();await reload();notify("Collection created.")}));
$("deleteCollection").addEventListener("click",()=>busy($("deleteCollection"),async()=>{if(!confirm("Delete this collection, its documents, embeddings and saved history?"))return;await api("/api/collections/"+encodeURIComponent(state.cid),{method:"DELETE"});state.cid="default";resetAnswer();await reload();notify("Collection deleted.")}));
$("authForm").addEventListener("submit",async e=>{e.preventDefault();state.key=$("apiKey").value;sessionStorage.setItem("el-key",state.key);try{await initialize();$("authDialog").close();$("apiKey").value="";$("authError").textContent=""}catch(error){sessionStorage.removeItem("el-key");state.key="";$("authError").textContent="Unable to unlock workspace. Check the API key."}});
$("settingsToggle").addEventListener("click",()=>{$("settingsDialog").showModal()});
function syncSettings(){
    const retrieval=$("retrieval").value;const generation=$("generation").value;
    $("modePill").textContent=(generation==="llm"?"LLM synthesis":"Extractive")+" · "+({bm25:"BM25",hybrid_local:"Hybrid search",hybrid_dense:"Dense hybrid"})[retrieval];
    $("topKValue").textContent=$("topK").value;const external=retrieval==="hybrid_dense"||generation==="llm";
    $("provider").disabled=!external;
    $("providerHint").textContent=external?($("provider").value==="compatible"?"Selected provider receives your question and relevant document content; confirm its privacy terms and costs.":"Ollama uses the server-configured endpoint; start it and pull the specified models first."):"Extractive and local hybrid modes work without an API key.";
}
for(const id of ["retrieval","generation","provider","topK"]){$(id).addEventListener("input",syncSettings);$(id).addEventListener("change",syncSettings)}syncSettings();
function renderHistory(){
    $("historyList").replaceChildren();
    if(!state.history.length){$("historyList").append(element("p","","No saved questions yet."));return}
    for(const h of state.history){const b=button(h.question,"history-item",()=>{state.askEpoch++;$("sendQuestion").disabled=false;switchView("ask");showAnswer(h.question,{...h.response,history_id:h.id},h.feedback)});b.title=h.question;$("historyList").append(b)}
}
$("clearHistory").addEventListener("click",()=>busy($("clearHistory"),async()=>{if(!confirm("Clear all saved questions in this collection?"))return;await api(route("/api/history"),{method:"DELETE"});resetAnswer();await reload();notify("Saved questions cleared.")}));
async function loadDemo(){await api(route("/api/demo"),{method:"POST"});await reload();notify("Ten example policy documents are ready to search.")}
for(const id of ["loadDemo","demoLibrary"])$(id).addEventListener("click",()=>busy($(id),loadDemo));
$("uploadShortcut").addEventListener("click",()=>{switchView("library");$("fileInput").click()});
$("uploadButton").addEventListener("click",()=>$("fileInput").click());
for(const chip of document.querySelectorAll(".question-chip"))chip.addEventListener("click",()=>{$("question").value=chip.firstChild.textContent.trim();$("question").focus()});
async function uploadFiles(files,replaceId=null){
    if(!files.length)return;const cid=state.cid;const results=[];
    $("uploadButton").disabled=true;
    try{for(const file of files){
        const f=new FormData();f.append("file",file);f.append("cid",cid);if(replaceId!==null)f.append("replace_id",String(replaceId));
        try{const out=await api("/api/upload",{method:"POST",body:f});results.push(file.name+": "+out.status+(out.warnings.length?" ("+out.warnings.join("; ")+")":""))}
        catch(e){results.push(file.name+": "+e.message)}
    }if(cid===state.cid){resetAnswer();await reload();notify(results.join(" · "),results.some(s=>!s.includes(": indexed")&&!s.includes(": replaced")&&!s.includes(": duplicate")))}}
    finally{$("uploadButton").disabled=false}
}
$("fileInput").addEventListener("change",async e=>{try{await uploadFiles([...e.target.files])}catch(err){notify(err.message,true)}finally{e.target.value=""}});
$("replaceInput").addEventListener("change",async e=>{try{await uploadFiles([...e.target.files],state.replId)}catch(err){notify(err.message,true)}finally{e.target.value="";state.replId=null}});
const dz=$("dropZone");dz.addEventListener("click",()=>$("fileInput").click());dz.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();$("fileInput").click()}});
dz.addEventListener("dragover",e=>{e.preventDefault();dz.classList.add("drag")});dz.addEventListener("dragleave",()=>dz.classList.remove("drag"));dz.addEventListener("drop",async e=>{e.preventDefault();dz.classList.remove("drag");try{await uploadFiles([...e.dataTransfer.files])}catch(err){notify(err.message,true)}});
$("addText").addEventListener("click",()=>{state.editId=null;$("textDialogTitle").textContent="Index text";$("textSubmit").textContent="Index document";$("docTitle").value="";$("docText").value="";$("textDialog").showModal()});
$("textForm").addEventListener("submit",async e=>{e.preventDefault();await busy($("textSubmit"),async()=>{const target=state.editId;const body={title:$("docTitle").value,text:$("docText").value};const r=await api(route("/api/documents"+(target===null?"":"/"+target)),{method:target===null?"POST":"PUT",body});$("textDialog").close();resetAnswer();await reload();notify(r.status==="duplicate"?"This document is already indexed.":r.title+" — "+r.status+".")})});
function renderDocs(){
    const q=$("docSearch").value.toLowerCase().trim();const docs=state.docs.filter(d=>(d.title+" "+d.filename).toLowerCase().includes(q));$("docTable").replaceChildren();$("docEmpty").hidden=docs.length>0;
    for(const d of docs){
        const tr=element("tr");
        const name=element("td");name.append(button(d.title,"doc-link",()=>openDocument(d.id)),element("span","doc-file",d.filename));
        const type=element("td");type.append(element("span","type-tag",d.kind.toUpperCase()));
        const chunks=element("td","",d.chunk_count),version=element("td","","v"+d.version),actions=element("td"),wrap=element("div","action-buttons");
        if(["text","md","txt"].includes(d.kind)){wrap.append(button("Edit","text-btn",async()=>{try{const info=await api(route("/api/documents/"+d.id));state.editId=d.id;$("textDialogTitle").textContent="Replace document text";$("textSubmit").textContent="Save new version";$("docTitle").value=info.title;$("docText").value=info.sections.map(s=>"# "+s.heading+"\n"+s.text).join("\n\n");$("textDialog").showModal()}catch(e){notify(e.message,true)}}))}
        wrap.append(button("Replace","text-btn",()=>{state.replId=d.id;$("replaceInput").click()}));
        wrap.append(button("Delete","text-btn",async()=>{if(!confirm("Delete "+d.title+" and any associated saved answers?"))return;try{await api(route("/api/documents/"+d.id),{method:"DELETE"});resetAnswer();await reload();notify("Document deleted.")}catch(e){notify(e.message,true)}}));
        actions.append(wrap);tr.append(name,type,chunks,version,actions);$("docTable").append(tr)
    }
}
$("docSearch").addEventListener("input",renderDocs);
function markedText(text,quote){const p=element("p");const index=quote?text.indexOf(quote):-1;if(index<0){p.textContent=text;return p}p.append(document.createTextNode(text.slice(0,index)),element("mark","",quote),document.createTextNode(text.slice(index+quote.length)));return p}
async function openDocument(id,quote=null,sourceVersion=null){
    try{const d=await api(route("/api/documents/"+id));if(sourceVersion!==null&&d.version!==sourceVersion){notify("This source has been replaced. Ask the question again to retrieve current evidence.",true);return}
        $("previewTitle").textContent=d.title;$("previewMeta").textContent=d.filename+" · v"+d.version+" · "+d.chunks.length+" indexed chunks";$("previewBody").replaceChildren();
        for(const s of d.sections){const block=element("section","preview-section");block.append(element("h3","",s.heading+(s.page?" · Page "+s.page:"")),markedText(s.text,quote));$("previewBody").append(block)}
        $("docDialog").showModal();const mark=$("previewBody").querySelector("mark");if(mark)mark.scrollIntoView({block:"center"})
    }catch(e){notify(e.message,true)}
}
function showSource(id){const cards=[...$("sourceList").querySelectorAll(".source-card")];for(const c of cards)c.classList.toggle("highlight",c.dataset.citation===id);const c=cards.find(c=>c.dataset.citation===id);if(c){c.scrollIntoView({block:"nearest",behavior:"smooth"})}}
function showAnswer(question,r,feedback=null){
    state.response=r;state.question=question;$("welcome").hidden=true;$("answerPane").hidden=false;$("answerFooter").hidden=false;$("questionText").textContent=question;
    $("answerMode").textContent=(r.generation==="extractive"?"Verbatim extract":"Model synthesis")+(r.abstained?" · Insufficient evidence":" · "+r.citations.length+" cited source"+(r.citations.length===1?"":"s"));
    $("answerText").replaceChildren();
    if(!r.claims.length)$("answerText").append(element("p","",r.answer));else for(const claim of r.claims){const p=element("p","",claim.text+" ");p.append(button(claim.citation,"inline-citation",()=>showSource(claim.citation)));$("answerText").append(p)}
    const t=r.trace;
    $("trace").replaceChildren(element("span","",Math.round(t.total_ms)+" ms total"),element("span","",r.retrieval.replaceAll("_"," ")),element("span","",t.corpus_chunks+" chunks searched"));
    if(t.model)$("trace").append(element("span","",t.model));
    if(t.embedding_model)$("trace").append(element("span","",t.cache_hits+" cached / "+t.new_embeddings+" new vectors"));
    if(t.input_tokens!==null&&t.input_tokens!==undefined)$("trace").append(element("span","",t.input_tokens+" in / "+t.output_tokens+" out"));
    for(const id of ["helpful","unhelpful"]){$(id).disabled=!r.history_id;$(id).classList.toggle("selected",(id==="helpful"&&feedback===1)||(id==="unhelpful"&&feedback===-1))}
    $("sourceCount").textContent=r.sources.length;$("evidenceSubtitle").textContent=r.citations.length+" cited · "+r.sources.length+" retrieved";$("sourceList").replaceChildren();
    if(!r.sources.length){$("sourceList").append(element("div","source-empty","No relevant passages were retrieved."))}
    r.sources.forEach((s,i)=>{
        const claims=r.claims.filter(c=>c.citation===s.citation);const card=element("article","source-card"+(claims.length?" cited":""));card.dataset.citation=s.citation;
        const top=element("div","source-top");top.append(element("span","citation-id",s.citation),element("span","rank-label","Rank "+(i+1)+" · "+Number(s.score).toFixed(2)));
        card.append(top,element("h3","",s.title),element("p","source-loc",s.heading+(s.page?" · Page "+s.page:"")+" · v"+s.version));
        if(claims.length)for(const c of claims)card.append(element("blockquote","",c.quote));
        else card.append(element("p","source-preview",s.body.length>250?s.body.slice(0,250)+"…":s.body));
        card.append(button("Open source ↗","text-btn",()=>openDocument(s.doc_id,claims[0]?.quote,s.version)));$("sourceList").append(card)
    });$("conversationScroll").scrollTop=0;
}
$("askForm").addEventListener("submit",async e=>{
    e.preventDefault();const question=$("question").value.trim();if(question.length<3)return;clearNotice();
    const epoch=++state.askEpoch;const cid=state.cid;state.response=null;$("sendQuestion").disabled=true;
    $("welcome").hidden=true;$("answerPane").hidden=false;$("answerFooter").hidden=true;$("questionText").textContent=question;$("answerMode").textContent="Retrieving evidence";$("answerText").replaceChildren(element("div","loading","Searching your documents…"));$("sourceCount").textContent="0";$("sourceList").replaceChildren(element("div","source-empty","Retrieving source passages…"));
    const body={question,retrieval:$("retrieval").value,generation:$("generation").value,provider:$("provider").value,top_k:Number($("topK").value),save_history:$("saveHistory").checked};
    try{const result=await api(route("/api/ask",cid),{method:"POST",body});if(epoch!==state.askEpoch||cid!==state.cid)return;showAnswer(question,result);$("question").value="";await reload()}
    catch(error){if(epoch===state.askEpoch){$("answerMode").textContent="Request failed";$("answerText").replaceChildren(element("p","error-text",error.message));$("sourceList").replaceChildren(element("div","source-empty","No results available."));notify(error.message,true)}}
    finally{if(epoch===state.askEpoch)$("sendQuestion").disabled=false}
});
$("copyAnswer").addEventListener("click",()=>busy($("copyAnswer"),async()=>{if(state.response){await navigator.clipboard.writeText(state.response.answer);notify("Answer copied.")}}));
for(const [id,value] of [["helpful",1],["unhelpful",-1]])$(id).addEventListener("click",()=>busy($(id),async()=>{if(!state.response?.history_id)return;await api(route("/api/history/"+state.response.history_id+"/feedback"),{method:"POST",body:{value}});$("helpful").classList.toggle("selected",value===1);$("unhelpful").classList.toggle("selected",value===-1);await reload();notify("Feedback saved.")}));
$("evalDataset").addEventListener("change",loadReport);
$("checkProvider").addEventListener("click",()=>busy($("checkProvider"),async()=>{try{const r=await api("/api/provider-check?provider="+$("provider").value,{method:"POST"});$("providerHint").textContent="Connected: "+r.chat_model+" · "+r.embedding_dimensions+"-dimensional embeddings."}catch(e){$("providerHint").textContent=e.message;throw e}}));
$("clearCache").addEventListener("click",()=>busy($("clearCache"),async()=>{if(!confirm("Clear cached model embeddings for this collection? Documents will be kept."))return;const r=await api(route("/api/embeddings"),{method:"DELETE"});$("providerHint").textContent=r.cleared_vectors+" vectors cleared. Dense retrieval will rebuild them."}));
function displayReport(report){
    state.report=report;$("downloadReport").disabled=false;
    $("evalSummary").textContent=report.dataset+" · "+report.corpus_documents+" documents · "+report.answerable_cases+" answerable / "+report.unanswerable_cases+" unanswerable cases · Top "+report.top_k+" retrieval";
    $("benchmarkGrid").replaceChildren();
    const labels={bm25:"BM25 baseline",hybrid_local:"Local hybrid retrieval"};
    for(const run of report.runs){
        const card=element("article","benchmark-card");card.append(element("h3","",labels[run.retrieval]||run.retrieval));
        for(const [key,label] of [["recall_at_k","Recall@"+report.top_k],["mrr_at_k","Mean reciprocal rank"],["answer_accuracy","Answer accuracy"],["abstention_rate_on_unknown","Unknown-question abstention"],["overall_pass_rate","Overall pass rate"]]){
            const row=element("div","metric-row"),top=element("div","metric-top"),meter=element("div","meter"),bar=element("div");
            top.append(element("span","",label),element("strong","",(run[key]*100).toFixed(1)+"%"));bar.style.width=Math.max(0,Math.min(100,run[key]*100))+"%";meter.append(bar);row.append(top,meter);card.append(row)
        }card.append(element("div","metric-caption","Median "+run.median_latency_ms+" ms · p95 "+run.p95_latency_ms+" ms"));$("benchmarkGrid").append(card)
    }
    $("evalMode").replaceChildren(...report.runs.map(r=>{const o=element("option","",labels[r.retrieval]||r.retrieval);o.value=r.retrieval;return o}));$("evalMode").value=report.runs.at(-1).retrieval;renderCases();
}
function renderCases(){
    $("evalRows").replaceChildren();const run=state.report?.runs.find(r=>r.retrieval===$("evalMode").value);if(!run){$("evalEmpty").hidden=false;return}
    const rows=run.details.filter(c=>!$("failOnly").checked||!c.passed);$("evalEmpty").hidden=rows.length>0;$("evalEmpty").textContent="No cases match this filter.";
    for(const c of rows){const tr=element("tr"),q=element("td");q.append(element("strong","",c.question),element("div","result-answer",c.answer));const result=element("td");result.append(element("span",c.passed?"pass":"fail",c.passed?"PASS":"FAIL"));tr.append(element("td","",c.id),q,element("td","",c.expected||"Abstain"),element("td","",c.rank??"—"),result);$("evalRows").append(tr)}
}
for(const id of ["failOnly","evalMode"])$(id).addEventListener("change",renderCases);
async function loadReport(){try{displayReport(await api("/api/evaluation?suite="+$("evalDataset").value))}catch(e){$("evalSummary").textContent="Run a synthetic benchmark to generate a report."}}
$("runBenchmark").addEventListener("click",()=>busy($("runBenchmark"),async()=>{$("evalDataset").disabled=true;try{displayReport(await api("/api/evaluation?suite="+$("evalDataset").value,{method:"POST"}));notify("Benchmark completed. Results are from the synthetic test set.")}finally{$("evalDataset").disabled=false}}));
$("downloadReport").addEventListener("click",()=>{if(!state.report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(state.report,null,2)],{type:"application/json"}));const a=element("a");a.href=url;a.download="evidencelens-evaluation.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
initialize().catch(e=>notify(e.message,true));
