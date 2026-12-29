import unittest
from evidencelens.evaluation import run_benchmark
class EvaluationTests(unittest.TestCase):
    def test_development_suite_quality_gate(self):
        report=run_benchmark(suite="development")
        self.assertEqual(report["answerable_cases"],28);self.assertEqual(report["unanswerable_cases"],12)
        for r in report["runs"]:
            self.assertGreaterEqual(r["recall_at_k"],.9)
            self.assertGreaterEqual(r["answer_accuracy"],.85)
            self.assertGreaterEqual(r["abstention_rate_on_unknown"],.85)
    def test_transfer_suite_quality_gate(self):
        report=run_benchmark(suite="transfer")
        self.assertEqual(report["corpus_documents"],5)
        for r in report["runs"]:self.assertGreaterEqual(r["overall_pass_rate"],.75)
