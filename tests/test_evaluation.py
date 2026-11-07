"""Checks for the public-fixture evaluation runner and its failure behavior."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import rag_core
import test_suite as evaluation


class EvaluationTests(unittest.TestCase):
    def result(self, answer="3 years", **overrides):
        result = {"answer": answer, "status": "answered", "answer_method": "extractive",
                  "sources": [{"filename": "warranty.txt", "excerpt": "3-year warranty"}],
                  "timings": {"retrieval": .1, "generation": .0, "total": .1}}
        result.update(overrides)
        return result

    def test_wrong_warranty_quantity_does_not_pass(self):
        case = evaluation.TEST_CASES[0]
        self.assertFalse(evaluation._check_result(case, self.result("13 years"))[0])
        self.assertTrue(evaluation._check_result(case, self.result("Three years."))[0])

    def test_positive_poe_claim_cannot_pass_on_other_negative_word(self):
        case = next(c for c in evaluation.TEST_CASES if c.name == "No Power over Ethernet")
        answer = "There is no battery. The hub supports PoE."
        self.assertFalse(evaluation._check_result(case, self.result(answer))[0])
        self.assertTrue(evaluation._check_result(case, self.result("The device does not support Power over Ethernet (PoE)."))[0])

    def test_answer_without_evidence_fails(self):
        passed, reasons = evaluation._check_result(evaluation.TEST_CASES[0], self.result(sources=[]))
        self.assertFalse(passed)
        self.assertTrue(any("evidence" in reason for reason in reasons))

    def test_refusal_cannot_present_sources_as_supporting_evidence(self):
        case = next(case for case in evaluation.TEST_CASES if case.expected_status == "insufficient_evidence")
        passed, reasons = evaluation._check_result(case, self.result("No information.", status="insufficient_evidence"))
        self.assertFalse(passed)
        self.assertTrue(any("refusal" in reason for reason in reasons))

    def test_social_guidance_is_distinct_from_missing_document_evidence(self):
        case = next(case for case in evaluation.TEST_CASES if case.expected_status == "assistant_help")
        help_result = self.result("I'm here to help you explore your documents.", status="assistant_help", answer_method="direct", sources=[])
        self.assertTrue(evaluation._check_result(case, help_result)[0])
        self.assertFalse(evaluation._check_result(case, self.result("No information.", status="insufficient_evidence", sources=[]))[0])
        self.assertFalse(evaluation._check_result(case, {**help_result, "sources": [{"filename": "warranty.txt", "excerpt": "3 years"}]})[0])
        self.assertFalse(evaluation._check_result(case, {**help_result, "answer_method": "generated"})[0])

    def test_missing_index_guard_does_not_create_a_database(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "missing.db"
            with patch.object(rag_core, "DB_FILE", database):
                valid, message = evaluation._check_corpus()
            self.assertFalse(valid)
            self.assertFalse(database.exists())
            self.assertIn("Index", message)

    def test_custom_documents_named_like_samples_are_not_evaluated(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder) / "custom.db"
            with closing(sqlite3.connect(database)) as conn, conn:
                conn.execute("CREATE TABLE documents(filename TEXT, content TEXT)")
                conn.executemany("INSERT INTO documents VALUES (?,?)", [(name, "My private project document") for name in evaluation.SAMPLE_FILES])
            with patch.object(rag_core, "DB_FILE", database):
                valid, message = evaluation._check_corpus()
            self.assertFalse(valid)
            self.assertIn("Custom documents", message)

    def test_default_cli_runs_without_models_and_writes_actual_answers(self):
        case = evaluation.TEST_CASES[0]
        entry = {"case": case, "result": self.result(), "passed": True, "reasons": [], "elapsed": .1}
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "report.txt"
            with patch.object(evaluation, "_check_corpus", return_value=(True, "Sample ready")), patch.object(evaluation, "run_tests", return_value=[entry]) as run, patch.object(evaluation, "init_models") as models, redirect_stdout(StringIO()):
                code = evaluation.main(["--output", str(output)])
            self.assertEqual(code, 0)
            models.assert_not_called()
            self.assertEqual(run.call_args.kwargs["mode"], "extractive")
            self.assertIn("Answer: 3 years", output.read_text())

    def test_cli_returns_failure_when_fact_check_fails(self):
        case = evaluation.TEST_CASES[0]
        entry = {"case": case, "result": self.result("6 years"), "passed": False, "reasons": ["Wrong warranty"], "elapsed": .1}
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "report.txt"
            with patch.object(evaluation, "_check_corpus", return_value=(True, "Sample ready")), patch.object(evaluation, "run_tests", return_value=[entry]), redirect_stdout(StringIO()):
                code = evaluation.main(["--output", str(output)])
            self.assertEqual(code, 1)
            self.assertIn("FAIL", output.read_text())
            self.assertIn("6 years", output.read_text())

    def test_grounded_cli_refuses_missing_models_without_downloading(self):
        fake_model = SimpleNamespace(is_cached=False)
        fake_manager = SimpleNamespace(catalog=SimpleNamespace(get_model=lambda name: fake_model))
        with patch.object(evaluation, "_check_corpus", return_value=(True, "Sample ready")), patch("sdk_utils.init_sdk", return_value=fake_manager), patch.object(evaluation, "init_models") as models, redirect_stdout(StringIO()), redirect_stderr(StringIO()) as error:
            code = evaluation.main(["--mode", "grounded"])
        self.assertEqual(code, 2)
        models.assert_not_called()
        self.assertIn("No download was started", error.getvalue())


if __name__ == "__main__":
    unittest.main()
