"""Exercise real JSON-over-HTTP adapter contracts using a deterministic test double, not a live LLM."""
import json,os,tempfile,threading,unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import create_app

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append((self.path,body))
        if self.path in {"/api/embed","/embeddings"}:
            if self.server.mode=="bad_vector":vectors=[[0,0]]*len(body["input"])
            else:vectors=[[1.0,0.05,0.1] if "incident" in text.lower() else [.05,1.0,.1] for text in body["input"]]
            out={"embeddings":vectors} if self.path=="/api/embed" else {"data":[{"index":i,"embedding":v} for i,v in enumerate(vectors)]}
        elif self.path in {"/api/chat","/chat/completions"}:
            if "synthetic connectivity check" in body["messages"][-1]["content"]:
                raw=json.dumps({"claims":[]})
                out={"message":{"content":raw}} if self.path=="/api/chat" else {"choices":[{"message":{"content":raw}}]}
                data=json.dumps(out).encode();self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data);return
            payload=json.loads(body["messages"][-1]["content"]);source=next((s for s in payload["evidence"] if "15 minutes" in s["text"]),payload["evidence"][0])
            quote="Severity 1 incidents require acknowledgement within 15 minutes."
            claim={"text":"Severity 1 incidents should be acknowledged within 15 minutes.","citation":source["citation"],"quote":quote}
            if self.server.mode=="bad_citation":claim["citation"]="C99999"
            if self.server.mode=="bad_quote":claim["quote"]="This quote does not appear in the source."
            if self.server.mode=="bad_number":claim["text"]="Severity 1 incidents should be acknowledged within 50 minutes."
            raw=json.dumps({"claims":[claim]}) if self.server.mode!="bad_json" else "not json"
            out={"message":{"content":raw},"prompt_eval_count":50,"eval_count":20} if self.path=="/api/chat" else {"choices":[{"message":{"content":raw}}],"usage":{"prompt_tokens":50,"completion_tokens":20}}
        else:
            self.send_error(404);return
        data=json.dumps(out).encode();self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(data)));self.end_headers();self.wfile.write(data)

class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=ThreadingHTTPServer(("127.0.0.1",0),Handler);self.server.calls=[];self.server.mode="ok"
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.url=f"http://127.0.0.1:{self.server.server_port}"
        self.env=patch.dict(os.environ,{"OLLAMA_URL":self.url,"OLLAMA_MODEL":"test-model","OLLAMA_EMBED_MODEL":"test-vector","COMPATIBLE_API_BASE":self.url,"COMPATIBLE_CHAT_MODEL":"test-compatible","COMPATIBLE_EMBED_MODEL":"test-compatible-vector"});self.env.start()
        self.app=create_app(Path(self.tmp.name)/"test.db",api_key="");self.client=TestClient(self.app);self.client.post("/api/demo")
    def tearDown(self):
        self.client.close();self.env.stop();self.server.shutdown();self.server.server_close();self.thread.join();self.tmp.cleanup()
    def ask(self,**kwargs):
        return self.client.post("/api/ask",json={"question":"How quickly should severity 1 incidents be acknowledged?",**kwargs})
    def test_real_http_ollama_contract_and_cache(self):
        r=self.ask(retrieval="hybrid_dense",generation="llm");self.assertEqual(r.status_code,200,r.text)
        a=r.json();self.assertIn("15 minutes",a["answer"]);self.assertGreater(a["trace"]["new_embeddings"],0);self.assertEqual(a["trace"]["input_tokens"],50)
        first=len([p for p,b in self.server.calls if p=="/api/embed"])
        r2=self.ask(retrieval="hybrid_dense").json();self.assertEqual(r2["trace"]["new_embeddings"],0)
        self.assertEqual(len([p for p,b in self.server.calls if p=="/api/embed"])-first,1)
        self.assertGreater(self.client.delete("/api/embeddings").json()["cleared_vectors"],0)
        self.assertGreater(self.ask(retrieval="hybrid_dense").json()["trace"]["new_embeddings"],0)
    def test_compatible_contract(self):
        r=self.ask(retrieval="hybrid_dense",generation="llm",provider="compatible")
        self.assertEqual(r.status_code,200,r.text);self.assertEqual(r.json()["trace"]["model"],"test-compatible")
        self.assertIn("/embeddings",[p for p,b in self.server.calls]);self.assertIn("/chat/completions",[p for p,b in self.server.calls])
    def test_provider_health_probe(self):
        response=self.client.post("/api/provider-check?provider=ollama")
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["embedding_dimensions"],3)
    def test_bad_citation_rejected(self):
        self.server.mode="bad_citation";self.assertEqual(self.ask(generation="llm").status_code,502)
    def test_bad_quote_rejected(self):
        self.server.mode="bad_quote";self.assertEqual(self.ask(generation="llm").status_code,502)
    def test_bad_number_rejected(self):
        self.server.mode="bad_number";self.assertEqual(self.ask(generation="llm").status_code,502)
    def test_invalid_json_rejected(self):
        self.server.mode="bad_json";self.assertEqual(self.ask(generation="llm").status_code,502)
    def test_invalid_vectors_rejected(self):
        self.server.mode="bad_vector";self.assertEqual(self.ask(retrieval="hybrid_dense").status_code,502)
    def test_document_replacement_invalidates_cache(self):
        self.ask(retrieval="hybrid_dense")
        docs=self.client.get("/api/documents").json()["documents"];d=next(x for x in docs if x["title"]=="Incident response playbook")
        self.client.put("/api/documents/"+str(d["id"]),json={"title":d["title"],"text":"Severity 1 incidents require acknowledgement within 25 minutes."})
        r=self.ask(retrieval="hybrid_dense");self.assertEqual(r.status_code,200,r.text);self.assertGreater(r.json()["trace"]["new_embeddings"],0);self.assertIn("25 minutes",r.json()["answer"])

if __name__=="__main__":unittest.main()
