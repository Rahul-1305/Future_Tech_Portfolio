"""EvidenceLens FastAPI application."""
from pathlib import Path
import os,secrets,json,time
from dotenv import load_dotenv
from typing import Literal
from fastapi import FastAPI, Request, UploadFile, File, Form, Query, Security
from fastapi.security import HTTPBearer
from fastapi.responses import FileResponse,JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel,Field,field_validator
from evidencelens.storage import Store,StoreError
from evidencelens.ingestion import MAX_UPLOAD,extract_file,text_document,index_extracted
from evidencelens.providers import provider_info,ModelError,get_provider,GroundedOutput
from evidencelens.answering import answer
from evidencelens.evaluation import load_demo,run_benchmark
ROOT=Path(__file__).resolve().parent
load_dotenv(ROOT/".env",override=False)

class TextDocument(BaseModel):
    title:str=Field(min_length=1,max_length=160)
    text:str=Field(min_length=20,max_length=350_000)
    @field_validator("title")
    @classmethod
    def strip_title(cls,v):
        if not v.strip():raise ValueError("Title cannot be blank.")
        return v.strip()

class Collection(BaseModel):
    name:str=Field(min_length=1,max_length=80)
    @field_validator("name")
    @classmethod
    def strip_name(cls,v):
        if not v.strip():raise ValueError("Name cannot be blank.")
        return v.strip()

class Ask(BaseModel):
    question:str=Field(min_length=3,max_length=1200)
    retrieval:Literal["bm25","hybrid_local","hybrid_dense"]="hybrid_local"
    generation:Literal["extractive","llm"]="extractive"
    provider:Literal["ollama","compatible"]="ollama"
    top_k:int=Field(default=5,ge=1,le=10)
    save_history:bool=True
    @field_validator("question")
    @classmethod
    def strip_question(cls,v):
        if len(v.strip())<3:raise ValueError("Enter a question.")
        return v.strip()

class Feedback(BaseModel):
    value:Literal[-1,1]

def create_app(db_path=None,api_key=None):
    db=Store(db_path or os.getenv("EVIDENCE_DB",str(ROOT/"local_data"/"evidencelens.db")))
    key=api_key if api_key is not None else os.getenv("EVIDENCE_API_KEY","")
    app=FastAPI(title="EvidenceLens",version="2.0.0",description="Source-grounded RAG workspace with document lifecycle, retrieval, verified quotes and evaluation.",dependencies=[Security(HTTPBearer(auto_error=False))])
    app.state.store=db

    @app.middleware("http")
    async def guard(request:Request,call_next):
        path=request.url.path
        length=request.headers.get("content-length")
        if length:
            try:too_large=int(length)>10*1024*1024 or int(length)<0
            except ValueError:too_large=True
            if too_large:return JSONResponse({"detail":"Request exceeds the 10 MiB request limit."},413)
        if path.startswith("/api/") and key:
            token=request.headers.get("authorization","")
            if not secrets.compare_digest(token.encode("utf-8"),("Bearer "+key).encode("utf-8")):return JSONResponse({"detail":"Workspace API key required."},401,headers={"WWW-Authenticate":"Bearer"})
        result=await call_next(request)
        result.headers["X-Content-Type-Options"]="nosniff"
        result.headers["Referrer-Policy"]="no-referrer"
        if path.startswith("/api/"):result.headers["Cache-Control"]="no-store"
        if path=="/" or path.startswith("/assets/"):
            result.headers["Content-Security-Policy"]="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
        return result

    @app.exception_handler(StoreError)
    async def store_error(request,exc):return JSONResponse({"detail":str(exc)},exc.status)
    @app.exception_handler(ModelError)
    async def model_error(request,exc):return JSONResponse({"detail":str(exc)},502)
    app.mount("/assets",StaticFiles(directory=ROOT/"web"),name="assets")
    @app.get("/",include_in_schema=False)
    def home():return FileResponse(ROOT/"web/index.html")
    @app.get("/health")
    def health():return {"status":"ok","version":"2.0.0","authentication_required":bool(key)}
    @app.get("/api/settings")
    def settings():return {"providers":provider_info(),"retrieval_modes":["bm25","hybrid_local","hybrid_dense"],"max_upload_mib":8,"auth_enabled":bool(key)}
    @app.post("/api/provider-check")
    def provider_check(provider:Literal["ollama","compatible"]="ollama"):
        p=get_provider(provider);started=time.perf_counter()
        vector=p.embeddings(["EvidenceLens connectivity probe."])[0]
        out=p.generate([{"role":"system","content":"Return exactly a JSON object with an empty claims array."},{"role":"user","content":"Return {\"claims\":[]}. This is a synthetic connectivity check."}])
        try:GroundedOutput.model_validate_json(out["raw"])
        except Exception as e:raise ModelError("Chat model did not return the expected structured response.") from e
        return {"status":"connected","chat_model":p.chat_model,"embedding_model":p.embed_model,"embedding_dimensions":len(vector),"latency_ms":round((time.perf_counter()-started)*1000,2)}
    @app.get("/api/collections")
    def collections():return {"collections":db.collections()}
    @app.post("/api/collections",status_code=201)
    def make_collection(body:Collection):return db.create_collection(body.name)
    @app.delete("/api/collections/{cid}")
    def remove_collection(cid:str):return db.delete_collection(cid)
    @app.get("/api/documents")
    def docs(cid:str="default"):return {"documents":db.documents(cid)}
    @app.get("/api/documents/{docid}")
    def doc(docid:int,cid:str="default"):return db.document(cid,docid)
    @app.post("/api/documents")
    def add(body:TextDocument,cid:str="default"):return index_extracted(db,cid,text_document(body.title,body.text))
    @app.put("/api/documents/{docid}")
    def replace(docid:int,body:TextDocument,cid:str="default"):return index_extracted(db,cid,text_document(body.title,body.text),docid)
    @app.delete("/api/documents/{docid}")
    def remove(docid:int,cid:str="default"):return db.delete_document(cid,docid)
    @app.post("/api/upload")
    async def upload(file:UploadFile=File(...),cid:str=Form("default"),title:str|None=Form(None),replace_id:int|None=Form(None)):
        try:raw=await file.read(MAX_UPLOAD+1)
        finally:await file.close()
        item=await run_in_threadpool(extract_file,file.filename or "document",raw)
        if title is not None:
            if not title.strip() or len(title.strip())>160:raise StoreError("Title must contain 1–160 characters.",422)
            item["title"]=title.strip()
        return await run_in_threadpool(index_extracted,db,cid,item,replace_id)
    @app.post("/api/demo")
    def demo(cid:str="default"):return {"documents":load_demo(db,cid)}
    @app.post("/api/ask")
    def ask(body:Ask,cid:str="default"):return answer(db,cid,body.question,body.retrieval,body.generation,body.provider,body.top_k,body.save_history)
    @app.get("/api/history")
    def history(cid:str="default"):return {"history":db.history(cid)}
    @app.delete("/api/history")
    def clear_history(cid:str="default"):return db.clear_history(cid)
    @app.post("/api/history/{hid}/feedback")
    def feedback(hid:int,body:Feedback,cid:str="default"):return db.feedback(cid,hid,body.value)
    @app.delete("/api/embeddings")
    def clear_embeddings(cid:str="default"):return db.clear_embeddings(cid)
    @app.get("/api/stats")
    def stats(cid:str="default"):return db.stats(cid)
    @app.post("/api/evaluation")
    def evaluate(top_k:int=Query(5,ge=1,le=10),suite:Literal["development","transfer"]="development"):return run_benchmark(top_k=top_k,suite=suite)
    @app.get("/api/evaluation")
    def evaluation_report(suite:Literal["development","transfer"]="development"):
        path=ROOT/("data/transfer_report.json" if suite=="transfer" else "data/evaluation_report.json")
        if not path.exists():raise StoreError("Benchmark report not found. Run it first.",404)
        return json.loads(path.read_text(encoding="utf-8"))
    return app
app=create_app()
