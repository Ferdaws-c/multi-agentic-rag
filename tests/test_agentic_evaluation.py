"""Evaluation integrity checks; these never initialize native inference."""
from contextlib import redirect_stderr, redirect_stdout
import copy
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import agentic_evaluation as evaluation
import rag_core
import sdk_utils
import source_connections


class EvaluationCheckTests(unittest.TestCase):
    def setUp(self):
        self.case = next(case for case in evaluation.CASES if case.name == "sql_filtered_count")
        self.sql = "SELECT COUNT(*) AS products_count FROM products WHERE stock > ?"
        self.result = {
            "answer": "products_count = 2", "status": "answered", "research_mode": "agentic",
            "stop_reason": "sufficient_evidence",
            "sources": [{"source_type": "database", "source_id": "db1", "content": "products_count = 2",
                         "sql": self.sql, "parameters": [30]}],
            "research_trace": [
                {"agent": "Research planner", "decision_source": "model", "status": "complete"},
                {"agent": "Database specialist", "decision_source": "model", "status": "complete"},
                {"agent": "Database tool", "decision_source": "tool", "status": "complete", "tool": "database_query",
                 "arguments": {"source_id": "db1", "sql": self.sql, "parameters": [30]}},
                {"agent": "Evidence evaluator", "decision_source": "model", "status": "sufficient"},
            ],
        }

    def checks(self, result):
        return {check["check"]: check["passed"] for check in evaluation.check_result(self.case, result)}

    def test_count_requires_selected_evidence_from_the_successful_sql_request(self):
        self.assertTrue(all(self.checks(self.result).values()))
        wrong = copy.deepcopy(self.result)
        wrong["sources"][0].update(content="id = 2", sql="SELECT id FROM products WHERE id = 2", parameters=[])
        checks = self.checks(wrong)
        self.assertTrue(checks["actual filtered COUNT SQL"])
        self.assertFalse(checks["selected evidence matches the successful filtered COUNT request"])
        self.assertFalse(checks["SQL evidence returns 2"])

    def test_sql_parameters_and_source_identity_must_match_the_receipt(self):
        for changed in ({"parameters": [300]}, {"source_id": "another_database"}):
            with self.subTest(changed=changed):
                result = copy.deepcopy(self.result)
                result["sources"][0].update(changed)
                self.assertFalse(self.checks(result)["selected evidence matches the successful filtered COUNT request"])

    def test_failed_query_or_error_only_role_cannot_prove_success(self):
        failed_tool = copy.deepcopy(self.result)
        failed_tool["research_trace"][2]["status"] = "error"
        self.assertFalse(self.checks(failed_tool)["actual filtered COUNT SQL"])
        failed_planner = copy.deepcopy(self.result)
        failed_planner["research_trace"][0]["status"] = "error"
        self.assertFalse(self.checks(failed_planner)["Research planner made a real model decision"])
        failed_specialist = copy.deepcopy(self.result)
        failed_specialist["research_trace"][1]["status"] = "error"
        self.assertFalse(self.checks(failed_specialist)["database specialist made a model decision"])

    def test_unfiltered_count_is_not_a_filtered_query(self):
        result = copy.deepcopy(self.result)
        result["research_trace"][2]["arguments"].update(sql="SELECT COUNT(*) FROM products", parameters=[])
        self.assertFalse(self.checks(result)["actual filtered COUNT SQL"])

    def test_typed_aggregate_requires_its_executed_sql_receipt(self):
        result = copy.deepcopy(self.result)
        tool = result["research_trace"][2]
        tool.update(tool="database_aggregate", arguments={"source_id": "db1", "table": "products", "aggregate": "count",
            "filters": [{"column": "stock", "operator": ">", "value": 30}]},
            executed_sql=self.sql, query_parameters=[30], source_id="db1")
        self.assertTrue(all(self.checks(result).values()))
        del tool["executed_sql"]
        self.assertFalse(self.checks(result)["actual filtered COUNT SQL"])

    def test_typed_aggregate_receipt_must_match_selected_evidence(self):
        result = copy.deepcopy(self.result)
        result["research_trace"][2].update(tool="database_aggregate", arguments={"source_id": "db1", "table": "products"},
            executed_sql=self.sql, query_parameters=[300], source_id="db1")
        self.assertFalse(self.checks(result)["selected evidence matches the successful filtered COUNT request"])

    def test_count_counterexamples_catch_coincidentally_correct_conditions(self):
        self.assertTrue(evaluation._count_condition_matches(self.sql, [30]))
        for sql, parameters in ((self.sql.replace("> ?", ">= ?"), [30]),
                                (self.sql + " AND price_usd < 100", [30]),
                                ("SELECT COUNT(DISTINCT stock) FROM products WHERE stock > 30", []),
                                ("SELECT 2", [])):
            with self.subTest(sql=sql):
                self.assertFalse(evaluation._count_condition_matches(sql, parameters))


class EvaluationIsolationTests(unittest.TestCase):
    def test_document_modes_accept_complete_scoped_reads_without_calling_them_semantic(self):
        case = next(case for case in evaluation.CASES if case.name == "doc_warranty")
        for mode, status, expected in (("hybrid", "complete", True),
                                      ("scoped_document", "complete", True),
                                      ("lexical", "complete", False),
                                      ("scoped_document", "error", False)):
            with self.subTest(mode=mode, status=status):
                result = {"answer": "3 years", "sources": [], "research_trace": [
                    {"decision_source": "tool", "tool": "document_search",
                     "status": status, "retrieval_mode": mode}]}
                checks = {item["check"]: item for item in evaluation.check_result(case, result)}
                check = checks["supported document retrieval mode"]
                self.assertEqual(check["passed"], expected)
                self.assertNotIn("actual semantic document retrieval", checks)
                self.assertEqual(check["actual"], [mode] if status == "complete" else [])

    def test_fixture_preparation_never_reads_or_changes_the_original_index(self):
        embedding = SimpleNamespace(generate_embeddings=lambda inputs: SimpleNamespace(
            data=[SimpleNamespace(index=index, embedding=[1.0, 0.5]) for index, _ in enumerate(inputs)]))
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            original = base / "private-index.db"
            original.write_bytes(b"PRIVATE SENTINEL: not even a valid SQLite database")
            expected = original.read_bytes()
            workspace = base / "disposable"
            workspace.mkdir()
            with patch.object(rag_core, "DB_FILE", original), patch.object(source_connections, "fetch_page", side_effect=AssertionError("Unexpected network")) as network:
                with patch.object(rag_core, "DB_FILE", workspace / "knowledge.db"):
                    database, store = evaluation._prepare_workspace(workspace, embedding)
                    self.assertEqual(database, rag_core.DB_FILE)
                    self.assertEqual({row["filename"] for row in rag_core._read_rows()}, {evaluation.FIXTURE_DOCUMENT})
                    source = store.list("database")[0]
                    count = store.database_query(source["id"], "SELECT COUNT(*) FROM products WHERE stock > ?", [30])
                    self.assertEqual(count["rows"], [[2]])
                    web = store.get(store.list("web")[0]["id"])
                    self.assertIn("SYNTHETIC", web["name"])
                    self.assertIn("4 days", web["content"])
                    self.assertEqual(web["url"], evaluation.FIXTURE_WEB_URL)
                self.assertEqual(rag_core.DB_FILE, original)
                self.assertEqual(original.read_bytes(), expected)
                network.assert_not_called()

    def test_missing_cache_refuses_before_any_load_or_download(self):
        for missing in ("chat", "embedding"):
            with self.subTest(missing=missing):
                chat = SimpleNamespace(is_cached=missing != "chat", is_loaded=False, load=Mock(), download=Mock())
                embed = SimpleNamespace(is_cached=missing != "embedding", is_loaded=False, load=Mock(), download=Mock())
                for model in (chat, embed):
                    model.id = "fixture-cpu:1"
                    model.info = SimpleNamespace(runtime=SimpleNamespace(device_type="CPU", execution_provider="CPUExecutionProvider"))
                manager = SimpleNamespace(catalog=SimpleNamespace(get_model=Mock(side_effect=[chat, embed])))
                with patch.object(sdk_utils, "init_sdk", return_value=manager):
                    with self.assertRaisesRegex(RuntimeError, "No model download was started"):
                        evaluation._cached_models("missing-model")
                for model in (chat, embed):
                    model.load.assert_not_called()
                    model.download.assert_not_called()

    def test_cached_model_loading_has_no_download_path(self):
        chat = SimpleNamespace(is_cached=True, is_loaded=False, load=Mock(), download=Mock(), unload=Mock(),
                               get_chat_client=Mock(return_value="chat-client"))
        embed = SimpleNamespace(is_cached=True, is_loaded=False, load=Mock(), download=Mock(), unload=Mock(),
                                get_embedding_client=Mock(return_value="embedding-client"))
        manager = SimpleNamespace(catalog=SimpleNamespace(get_model=Mock(side_effect=[chat, embed])))
        for model in (chat, embed):
            model.id = "fixture-cpu:1"
            model.info = SimpleNamespace(runtime=SimpleNamespace(device_type="CPU", execution_provider="CPUExecutionProvider"))
        with patch.object(sdk_utils, "init_sdk", return_value=manager):
            client, embedding, owned = evaluation._cached_models("cached-model")
        self.assertEqual((client, embedding), ("chat-client", "embedding-client"))
        self.assertEqual(owned, [chat, embed])
        for model in (chat, embed):
            model.load.assert_called_once_with()
            model.download.assert_not_called()

    def test_case_listing_does_not_initialize_models(self):
        with patch.object(evaluation, "_cached_models") as native, redirect_stdout(io.StringIO()):
            self.assertEqual(evaluation.main(["--list-cases"]), 0)
        native.assert_not_called()

    def test_setup_failure_report_does_not_claim_completed_native_decisions(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report.json"
            with patch.object(evaluation, "_cached_models", side_effect=RuntimeError("Model is not cached")), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(evaluation.main(["--output", str(output)]), 2)
            report = json.loads(output.read_text())
        self.assertEqual(report["cases"], [])
        self.assertIn("not cached", report["environment_error"])
        self.assertFalse(report["scripted_agent_responses"])
        self.assertFalse(report["corpus"]["user_data_modified"])
        self.assertNotIn("summary", report)


if __name__ == "__main__":
    unittest.main()
