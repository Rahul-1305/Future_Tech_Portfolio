import tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
import app
class TestStream(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();app.DB=Path(self.tmp.name)/"test.db";self.c=TestClient(app.app)
    def tearDown(self):self.tmp.cleanup()
    def test_replay_and_duplicate(self):
        self.assertEqual(self.c.post("/api/demo",json={}).json()["inserted"],100)
        self.assertEqual(self.c.post("/api/demo",json={}).json()["duplicates"],100)
        self.assertEqual(self.c.post("/api/process",json={"limit":40}).json()["pending"],60)
        self.c.post("/api/process",json={});before=app.metrics()
        self.assertEqual(self.c.post("/api/process",json={}).json()["processed"],0)
        self.c.post("/api/replay",json={});self.assertEqual(before,app.metrics())
        self.assertEqual(sum(s["events"] for s in before["services"]),100)
    def test_conflict_and_late_event(self):
        e={"event_id":"one","service":"search","event_time":"2026-01-01T12:00:00Z","status":200,"latency_ms":10}
        self.c.post("/api/events",json={"events":[e]});self.c.post("/api/process",json={})
        self.assertEqual(self.c.post("/api/events",json={"events":[{**e,"status":500}]}).status_code,409)
        self.c.post("/api/events",json={"events":[{**e,"event_id":"late","status":500,"event_time":"2025-01-01T12:00:00Z"}]})
        self.c.post("/api/process",json={});self.assertEqual(app.metrics()["services"][0]["error_rate"],.5)
        self.assertEqual(self.c.get("/live").status_code,200)
    def test_kafka_commit_after_persistence(self):
        from kafka_bridge import persist_and_commit
        from unittest.mock import Mock
        raw=b'{"event_id":"kafka-1","service":"search","event_time":"2026-01-01T00:00:00Z","status":200,"latency_ms":1}'
        msg=Mock();msg.value.return_value=raw;consumer=Mock()
        def commit(**kwargs):
            self.assertEqual(app.metrics()["total_events"],1)
            self.assertFalse(kwargs["asynchronous"])
            return []
        consumer.commit.side_effect=commit
        self.assertEqual(persist_and_commit(consumer,msg)["inserted"],1)
        self.assertEqual(persist_and_commit(consumer,msg)["duplicates"],1)
        msg.value.return_value=b'invalid'
        with self.assertRaises(ValueError):persist_and_commit(consumer,msg)
        self.assertEqual(consumer.commit.call_count,2)
    def test_home(self):self.assertEqual(self.c.get("/").status_code,200)
if __name__=="__main__":unittest.main()
