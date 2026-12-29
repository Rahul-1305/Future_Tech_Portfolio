import unittest,json,tempfile,subprocess,sys
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
import app,scanner
class TestSecurity(unittest.TestCase):
    def test_redacted_findings(self):
        c=TestClient(app.app);r=c.post("/api/demo").json()
        self.assertEqual(r["quality_gate"],"FAIL");self.assertIn("generic-secret",{f["rule"] for f in r["findings"]})
        self.assertNotIn("DEMO-ONLY-123456789",json.dumps(r))
        self.assertEqual(r["sbom"]["components"][0]["purl"],"pkg:pypi/fastapi@0.115.0")
    def test_npm_inventory(self):
        files={"package-lock.json":json.dumps({"packages":{"":{},"node_modules/@scope/demo":{"version":"1.2.3"}}})}
        r=scanner.report(files);self.assertEqual(r["dependencies"][0]["name"],"@scope/demo");self.assertEqual(r["quality_gate"],"PASS_LOCAL_ONLY")
    def test_osv_gate(self):
        with patch("scanner.osv_query",return_value=[{"package":"pkg:pypi/demo@1","advisory_ids":["TEST-123"]}]):
            self.assertEqual(scanner.report({"requirements.txt":"demo==1"},True)["quality_gate"],"FAIL")
    def test_cli_exit(self):
        with tempfile.TemporaryDirectory() as d:
            Path(d,"config.py").write_text('password = "DEMO_ONLY_12345"')
            p=subprocess.run([sys.executable,"cli.py",d],capture_output=True,text=True)
            self.assertEqual(p.returncode,1);self.assertNotIn("DEMO_ONLY_12345",p.stdout)
    def test_home(self):self.assertEqual(TestClient(app.app).get("/").status_code,200)
if __name__=="__main__":unittest.main()
