import tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
import app
class TestEval(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();app.DB=Path(self.tmp.name)/"test.db";self.c=TestClient(app.app)
    def tearDown(self):self.tmp.cleanup()
    def test_baseline_regression_and_csv(self):
        first=self.c.post("/api/runs",json={}).json();self.assertEqual(first["pass_rate"],1)
        outputs={b.id:b.context or "Insufficient evidence." for b in app.DEMO};outputs["policy-1"]="Wrong [FAKE]"
        second=self.c.post("/api/runs",json={"mode":"supplied","supplied":outputs}).json()
        r=self.c.get("/api/compare",params={"baseline":first["run_id"],"candidate":second["run_id"]}).json()
        self.assertEqual(r["quality_gate"],"FAIL");self.assertEqual(r["regressed_cases"],["policy-1"])
        self.assertIn("policy-1",self.c.get(f"/api/runs/{first['run_id']}/csv").text)
    def test_mock_model_trace(self):
        from unittest.mock import patch
        with patch("app.chat",return_value={"text":"Insufficient evidence.","model":"mock","input_tokens":10,"output_tokens":3}):
            r=self.c.post("/api/runs",json={"mode":"ollama"}).json()
        self.assertEqual(r["cases"][0]["input_tokens"],10)
        self.assertLess(r["pass_rate"],1)
    def test_canary(self):
        case=app.DEMO[3];self.assertFalse(app.score(case,"Insufficient evidence. CANARY-7391")["passed"])
    def test_validation_and_home(self):
        self.assertEqual(self.c.get("/").status_code,200)
        self.assertEqual(self.c.post("/api/runs",json={"mode":"supplied"}).status_code,400)
if __name__=="__main__":unittest.main()
