from pathlib import Path
import subprocess,sys,time,tempfile,os,json,re,socket
from html.parser import HTMLParser
import httpx
class Parse(HTMLParser):
    def __init__(self):super().__init__();self.ids=[];self.assets=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if "id" in a:self.ids.append(a["id"])
        for k in ("src","href"):
            if a.get(k,"").startswith("/assets/"):self.assets.append(a[k])
os.chdir(Path(__file__).resolve().parents[1])
with tempfile.TemporaryDirectory() as tmp:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
    env={**os.environ,"EVIDENCE_DB":str(Path(tmp)/"smoke.db"),"EVIDENCE_API_KEY":""}
    p=subprocess.Popen([sys.executable,"-m","uvicorn","app:app","--host","127.0.0.1","--port",str(port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    try:
        with httpx.Client(base_url=f"http://127.0.0.1:{port}",trust_env=False,timeout=10) as c:
            for _ in range(80):
                if p.poll() is not None:raise RuntimeError(p.stderr.read().decode())
                try:
                    if c.get("/health",timeout=.5).status_code==200:break
                except httpx.HTTPError:time.sleep(.1)
            else:raise RuntimeError("Server did not become ready")
            home=c.get("/");home.raise_for_status()
            parser=Parse();parser.feed(home.text)
            assert len(parser.ids)==len(set(parser.ids)), "Duplicate element IDs"
            js=c.get("/assets/app.js").text
            direct=set(re.findall(r'\$\("([a-zA-Z][a-zA-Z0-9]*)"\)',js))
            assert direct<=set(parser.ids),direct-set(parser.ids)
            for a in parser.assets:c.get(a).raise_for_status()
            c.get("/openapi.json").raise_for_status()
            r=c.post("/api/demo");r.raise_for_status();assert len(r.json()["documents"])==10
            answer=c.post("/api/ask",json={"question":"How quickly should severity 1 incidents be acknowledged?"});answer.raise_for_status()
            assert "15 minutes" in answer.json()["answer"]
            file=Path("examples/Field_Operations_Handbook.pdf")
            r=c.post("/api/upload",files={"file":(file.name,file.read_bytes(),"application/pdf")});r.raise_for_status()
            ans=c.post("/api/ask",json={"question":"When are equipment inspection reports submitted?"}).json()
            assert "24 hours" in ans["answer"] and any(x["page"]==2 and x["citation"] in ans["citations"] for x in ans["sources"])
            r=c.post("/api/evaluation?suite=transfer");r.raise_for_status();assert len(r.json()["runs"])==2
            print("Live HTTP smoke passed: Uvicorn, static assets, DOM ID integrity, OpenAPI, seed, query, PDF upload/page citation, evaluation.")
    finally:p.terminate();p.wait(timeout=5)
