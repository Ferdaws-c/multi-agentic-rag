"""Scope, MCP budget, and source authorization checks through real tools."""
from contextlib import ExitStack
import json
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import rag_core
import research_workflow
import source_connections
from agent_roles import EvidenceAssessment
from source_connections import SourceStore, example_database


class ScriptedChat:
    def __init__(self, decisions):
        self.decisions = iter(decisions)
        self.requests = []
        self.settings = SimpleNamespace(temperature=1.0, max_tokens=1000, random_seed=None, response_format=None)

    def complete_chat(self, messages):
        self.requests.append(json.loads(messages[1]["content"].split("\n", 1)[1]))
        return {"choices": [{"message": {"content": json.dumps(next(self.decisions))}}]}


def plan(*specialists):
    return {"tasks": [{"specialist": specialist, "query": "SmartHome Hub hardware warranty", "reason": "Find the requested fact."}
                      for specialist in specialists], "reason": "Use the relevant source specialists."}


def document_action():
    return {"tool": "document_search", "arguments": {"query": "SmartHome Hub hardware warranty", "document_filter": ["hub.txt"]},
            "reason": "Find the hardware warranty passage."}


def sufficient():
    return {"sufficient": True, "reason": "The passage directly states the hardware warranty.",
            "missing": [], "followups": [], "evidence_ids": ["E1"]}


def insufficient():
    return {"sufficient": False, "reason": "There is no usable source evidence.",
            "missing": ["The requested fact."], "followups": [], "evidence_ids": []}


class WorkflowEdgeTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.store = SourceStore(self.root / "sources")
        self.index = self.root / "knowledge_base.db"
        self.stack.enter_context(patch.object(rag_core, "DB_FILE", self.index))
        with closing(sqlite3.connect(self.index)) as conn, conn:
            conn.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY,filename TEXT,content TEXT,embedding TEXT,section TEXT)")
            conn.executemany("INSERT INTO documents(filename,content,embedding,section) VALUES(?,?,?,?)", [
                ("hub.txt", "SmartHome Hub hardware has a 3-year warranty.", "[1,0]", "SmartHome Hub hardware warranty"),
                ("ub.txt", "SmartHome Hub hardware has a 999-year warranty.", "[1,0]", "SmartHome Hub hardware warranty"),
            ])

    def add_web(self):
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://example.com/hub", "resolved_url": "https://example.com/hub", "name": "Hub warranty page",
            "text": "SmartHome Hub hardware has a 3-year warranty. Shipping takes four days.",
            "fetched_at": "2026-10-21T12:00:00+00:00", "truncated": False,
        }):
            return self.store.add_web("https://example.com/hub")

    def test_string_scope_uses_exact_name_in_both_model_catalog_and_tool_results(self):
        model = ScriptedChat([plan("document"), document_action(), sufficient()])
        result = research_workflow.research_answer("How long is the SmartHome Hub hardware warranty?", self.store,
                                                  agent_client=model, document_filter="hub.txt", max_rounds=1)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(model.requests[0]["catalog"]["documents"], ["hub.txt"])
        self.assertEqual({source["filename"] for source in result["sources"]}, {"hub.txt"})
        self.assertNotIn("999", result["answer"])

    def test_document_research_does_not_spend_budget_on_unselected_database_schemas(self):
        for number in range(11):
            self.store.add_database(f"unrelated-{number}.sqlite", example_database())
        model = ScriptedChat([plan("document"), document_action(), sufficient()])
        with patch.object(self.store, "database_schema", wraps=self.store.database_schema) as schemas:
            result = research_workflow.research_answer("How long is the SmartHome Hub hardware warranty?", self.store,
                                                      agent_client=model, document_filter=["hub.txt"], max_rounds=1)
        self.assertEqual(result["status"], "answered")
        schemas.assert_not_called()
        self.assertEqual(result["tool_calls"], 2)

    def test_plural_database_request_cannot_pass_with_only_document_evidence(self):
        sid = self.store.add_database("inventory.sqlite", example_database())
        model = ScriptedChat([plan("document", "database"), document_action(),
            {"tool": "database_query", "arguments": {"source_id": sid, "sql": "SELECT COUNT(*) AS count FROM products"}, "reason": "Count products."},
            sufficient()])
        with patch.object(research_workflow.AgentRoles, "evaluate", return_value=EvidenceAssessment(True, "Enough evidence.", [], [], ["E1"])):
            result = research_workflow.research_answer("Compare SmartHome Hub in documents and databases", self.store,
                                                      agent_client=model, document_filter=["hub.txt"], max_rounds=1)
        self.assertEqual(result["status"], "insufficient_evidence")
        assessment = next(step for step in result["research_trace"] if step["agent"] == "Evidence evaluator")
        self.assertTrue(assessment["sufficient"])  # Keep the actual optimistic model decision visible.
        guard = next(step for step in result["research_trace"]
                     if step["agent"] == "Source coverage check" and "Coverage guard" in step["detail"])
        self.assertEqual(guard["decision_source"], "rule")
        self.assertIn("database", guard["missing_source_types"])

    def test_source_requirements_distinguish_document_topics_from_connectors(self):
        cases = {
            "Explain SQL joins in this document.": {"document"},
            "Explain database engines from the uploaded PDF.": {"document"},
            "What is the web architecture in the document?": {"document"},
            "Count products in the database using SQL.": {"database"},
            "Use the saved web page for shipping time.": {"web"},
            "According to the saved Example Domain web page, what is it for?": {"web"},
            "Do not use databases; answer from the document.": {"document"},
            "Compare documents and databases.": {"document", "database"},
            "Search documents and saved web pages.": {"document", "web"},
            "Use all three source types: document, database, web.": {"document", "database", "web"},
            "How long is the hardware warranty?": set(),
        }
        for question, expected in cases.items():
            with self.subTest(question=question):
                self.assertEqual(research_workflow._required_kinds(question, ["document", "database", "web"]), expected)

    def test_refresh_requires_freshness_request_before_any_network_call(self):
        web = self.add_web()
        action = {"tool": "web_refresh", "arguments": {"source_id": web}, "reason": "Refresh the connected page."}
        model = ScriptedChat([plan("web"), action])
        with patch.object(self.store, "refresh_web", side_effect=AssertionError("Network must not run")) as refresh:
            result = research_workflow.research_answer("What is the SmartHome Hub warranty?", self.store,
                                                      agent_client=model, max_rounds=1)
        refresh.assert_not_called()
        self.assertEqual(result["stop_reason"], "agent_error")
        self.assertEqual(result["research_mode"], "agentic")
        self.assertEqual(result["sources"], [])

    def test_disabled_web_source_is_rechecked_after_model_decision(self):
        web = self.add_web()
        action = {"tool": "web_refresh", "arguments": {"source_id": web}, "reason": "Read the latest connected page."}
        model = ScriptedChat([plan("web"), action, insufficient()])
        complete = model.complete_chat

        def disable_before_tool(messages):
            result = complete(messages)
            if len(model.requests) == 2:
                self.store.set_enabled(web, False)
            return result

        model.complete_chat = disable_before_tool
        with patch.object(self.store, "refresh_web", side_effect=AssertionError("Disabled source must not use network")) as refresh:
            result = research_workflow.research_answer("Check the latest warranty from the saved website.", self.store,
                                                      agent_client=model, max_rounds=1)
        refresh.assert_not_called()
        self.assertEqual(result["sources"], [])
        self.assertTrue(result["warnings"])
        self.assertTrue(any(step.get("tool") == "web_refresh" and step["status"] == "error"
                            for step in result["research_trace"]))

    def test_explicit_no_refresh_request_overrides_freshness_keyword(self):
        web = self.add_web()
        action = {"tool": "web_refresh", "arguments": {"source_id": web}, "reason": "Refresh the connected page."}
        model = ScriptedChat([plan("web"), action, sufficient()])
        with patch.object(self.store, "refresh_web", return_value=web) as refresh:
            result = research_workflow.research_answer(
                "Use the saved web page; do not refresh it. What is the SmartHome Hub warranty?", self.store,
                agent_client=model, max_rounds=1)
        refresh.assert_not_called()
        self.assertEqual(result["stop_reason"], "agent_error")
        self.assertEqual(result["sources"], [])

    def test_explicit_refresh_updates_snapshot_then_searches_it_through_mcp(self):
        web = self.add_web()
        action = {"tool": "web_refresh", "arguments": {"source_id": web}, "reason": "Read the latest connected policy."}
        model = ScriptedChat([plan("web"), action, sufficient()])
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://example.com/hub", "resolved_url": "https://example.com/hub", "name": "Hub warranty page",
            "text": "SmartHome Hub hardware has a 5-year warranty. This is the newly published warranty policy.",
            "fetched_at": "2026-10-22T18:30:00+00:00", "truncated": False,
        }) as fetch:
            result = research_workflow.research_answer(
                "What is the latest SmartHome Hub warranty on the web? Please refresh the page.", self.store,
                agent_client=model, max_rounds=1)
        fetch.assert_called_once_with("https://example.com/hub")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["tool_calls"], 3)
        self.assertIn("5-year", result["answer"])
        self.assertNotIn("3-year", result["answer"])
        self.assertEqual(result["sources"][0]["url"], "https://example.com/hub")
        self.assertEqual(result["sources"][0]["fetched_at"], "2026-10-22T18:30:00+00:00")
        self.assertIn("5-year", self.store.get(web)["content"])
        tools = [step.get("tool") for step in result["research_trace"] if step["decision_source"] == "tool"]
        self.assertIn("web_refresh", tools)
        self.assertIn("web_search", tools)

    def test_parallel_specialists_never_exceed_shared_mcp_budget(self):
        web = self.add_web()
        action = {"tool": "web_search", "arguments": {"source_id": web, "query": "SmartHome Hub hardware warranty"},
                  "reason": "Read the saved page."}
        model = ScriptedChat([plan("document", "web"), document_action(), action])
        result = research_workflow.research_answer("Compare SmartHome Hub warranty across documents and web", self.store,
                                                  agent_client=model, document_filter=["hub.txt"], max_rounds=1,
                                                  max_tool_calls=2)
        self.assertLessEqual(result["tool_calls"], 2)
        self.assertEqual(result["stop_reason"], "tool_budget")
        self.assertEqual(result["sources"], [])

    def test_model_unavailable_never_silently_runs_classic_workflow(self):
        factory = Mock(side_effect=RuntimeError("Local model offline"))
        with patch.object(research_workflow, "_classic_answer", side_effect=AssertionError("No silent classic fallback")) as classic:
            result = research_workflow.research_answer("How long is the SmartHome Hub hardware warranty?", self.store,
                                                      agent_client_factory=factory)
        classic.assert_not_called()
        self.assertEqual(result["status"], "agent_unavailable")
        self.assertEqual(result["research_mode"], "agentic")
        self.assertEqual(result["tool_calls"], 0)
        self.assertEqual(result["sources"], [])

    def test_budget_stop_waits_for_already_started_document_reader(self):
        web = self.add_web()
        action = {"tool": "web_search", "arguments": {"source_id": web, "query": "hardware warranty"},
                  "reason": "Read the saved page."}
        model = ScriptedChat([plan("document", "web"), document_action(), action])
        original_read = rag_core._read_rows
        started, finished = threading.Event(), threading.Event()

        def delayed_read(document_filter=None):
            if document_filter:
                with closing(sqlite3.connect(self.index)) as connection:
                    connection.execute("SELECT * FROM documents").fetchall()
                    started.set()
                    time.sleep(.1)
                    rows = original_read(document_filter)
                finished.set()
                return rows
            return original_read(document_filter)

        with patch.object(rag_core, "_read_rows", side_effect=delayed_read):
            result = research_workflow.research_answer(
                "Compare SmartHome Hub warranty across documents and web", self.store,
                agent_client=model, document_filter=["hub.txt"], max_rounds=1, max_tool_calls=2)
        self.assertTrue(started.is_set())
        self.assertTrue(finished.is_set(), "A tool worker still owns the index after research returned")
        self.assertEqual(result["stop_reason"], "tool_budget")
        self.assertLessEqual(result["tool_calls"], 2)


if __name__ == "__main__":
    unittest.main()
