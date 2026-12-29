import tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
import app,store
class TestOps(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();store.DB=Path(self.tmp.name)/"test.db";self.c=TestClient(app.app);self.c.post("/api/demo")
    def tearDown(self):self.tmp.cleanup()
    def test_real_mcp_and_approval(self):
        r=self.c.post("/api/triage",json={"incident_id":"INC-101"})
        self.assertEqual(r.status_code,200,r.text)
        result=r.json();self.assertIn("get_incident",result["mcp_tools"]);p=result["proposal"]["proposal_id"]
        self.assertEqual(store.lookup("INC-101")["status"],"open")
        self.assertEqual(self.c.post(f"/api/proposals/{p}",json={"decision":"approve"}).json()["status"],"approved")
        self.assertEqual(store.lookup("INC-101")["status"],"escalated")
        self.assertFalse(self.c.post(f"/api/proposals/{p}",json={"decision":"approve"}).json()["changed"])
    def test_rejection(self):
        proposal=store.proposal("INC-102","investigate","test")
        self.c.post(f"/api/proposals/{proposal['proposal_id']}",json={"decision":"reject"})
        self.assertEqual(store.lookup("INC-102")["status"],"open")
    def test_model_cannot_override_p1_policy(self):
        from unittest.mock import patch
        with patch("app.chat",return_value={"text":'{"action":"investigate","reason":"test"}'}):
            result=self.c.post("/api/triage",json={"incident_id":"INC-101","mode":"ollama"})
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(result.json()["proposal"]["action"],"escalate")
        self.assertEqual(store.lookup("INC-101")["status"],"open")
    def test_home(self):self.assertEqual(self.c.get("/").status_code,200)
if __name__=="__main__":unittest.main()
