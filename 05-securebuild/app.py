from fastapi import FastAPI,HTTPException
from pydantic import BaseModel,Field
from typing import Literal
from scanner import report
import json
from ui import dashboard
app=FastAPI(title="SecureBuild",description="Local secret scanning, dependency SBOM and optional public advisory checks.")
DEMO={"Dockerfile":"FROM python:latest\nWORKDIR /app\nCOPY . .\nCMD [\"python\", \"app.py\"]","requirements.txt":"fastapi==0.115.0\nuvicorn>=0.30\n","config.py":'api_key = "DEMO-ONLY-123456789"\n'}
class Scan(BaseModel):
    files:dict[str,str]=Field(min_length=1,max_length=100)
    advisory_mode:Literal["offline","osv"]="offline"
@app.get("/")
def home():
    return dashboard("SecureBuild","Review source for common secret exposures and dependency hygiene; export a CycloneDX software inventory.","Security & DevSecOps",[
        {"label":"Scan source files","path":"/api/scan","method":"POST","fields":[{"name":"files","type":"json","default":DEMO},{"name":"advisory_mode","type":"select","options":["offline","osv"]}],"hint":"Demo credentials are synthetic. OSV mode sends only public package names and versions to the advisory service."},
        {"label":"Example secure review","path":"/api/demo","method":"POST"}
    ],accent="#f1a7a0")
@app.post("/api/scan")
def scan(body:Scan):
    if sum(len(t) for t in body.files.values())>2_000_000:raise HTTPException(413,"Source submission too large")
    try:return report(body.files,body.advisory_mode=="osv")
    except RuntimeError as e:raise HTTPException(503,str(e))
@app.post("/api/demo")
def demo():return report(DEMO)
