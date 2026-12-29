import tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
import app
class TestEvidence(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();app.DB=Path(self.tmp.name)/"test.db";self.client=TestClient(app.app)
    def tearDown(self):self.tmp.cleanup()
    def test_ingest_and_answer(self):
        self.assertEqual(self.client.post("/api/demo").status_code,200)
        r=self.client.post("/api/ask",json={"question":"When are severity 1 incidents acknowledged?"}).json()
        self.assertIn("15 minutes",r["answer"]);self.assertIn(r["citations"][0],{s["citation"] for s in r["sources"]})
        self.assertEqual(self.client.post("/api/demo").json()["documents"][0]["status"],"duplicate")
    def test_empty_and_unrelated(self):
        self.assertIn("Insufficient",self.client.post("/api/ask",json={"question":"Where is the moon?"}).json()["answer"])
        self.client.post("/api/demo")
        self.assertIn("Insufficient",self.client.post("/api/ask",json={"question":"photosynthesis chlorophyll?"}).json()["answer"])
    def test_optional_model_contract_with_mock(self):
        from unittest.mock import patch
        import json
        self.client.post("/api/demo")
        with patch("app.embed",side_effect=lambda texts:[[1.0,0.0] for _ in texts]):
            result=self.client.post("/api/ask",json={"question":"severity incident acknowledgement","retrieval":"hybrid"}).json()
        self.assertGreater(len(result["sources"]),0)
        with patch("app.chat",return_value={"text":json.dumps({"answer":"fake answer","citations":["INVALID"]}),"model":"test","input_tokens":1,"output_tokens":1}):
            bad=self.client.post("/api/ask",json={"question":"severity incident acknowledgement","generation":"ollama"})
        self.assertEqual(bad.status_code,502)
    def test_validation_and_home(self):
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.post("/api/documents",json={"title":"","text":"x"}).status_code,422)
if __name__=="__main__":unittest.main()
