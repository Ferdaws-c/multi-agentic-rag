"""Multi-agent handoffs through the actual MCP SDK, including stdio transport."""
import asyncio
from contextlib import ExitStack
from functools import partial
import json
from pathlib import Path
from contextlib import closing
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from mcp import Client, StdioServerParameters

import rag_core
from research_workflow import plan_research, research_answer, review_evidence
import source_connections
from source_connections import SourceStore, example_database
from space_mcp import build_server

# These regression tests deliberately exercise the original model-free path.
# AI-directed role decisions and review loops have their own integration suite.
research_answer = partial(research_answer, research_mode="classic")


class Fixtures:
    def fixture(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.store = SourceStore(self.root / "connected_sources")
        self.sid = self.store.add_database("inventory.sqlite", example_database())
        self.db = self.root / "knowledge_base.db"
        self.stack.enter_context(patch.object(rag_core, "DB_FILE", self.db))
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY,filename TEXT,content TEXT,embedding TEXT,section TEXT)")
            conn.execute("INSERT INTO documents(filename,content,embedding,section) VALUES(?,?,?,?)",
                         ("hub.txt", "SmartHome Hub hardware has a 3-year warranty.", "[1,0]", "SmartHome Hub warranty"))
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://example.com/hub", "resolved_url": "https://example.com/hub", "name": "SmartHome Hub shipping",
            "text": "SmartHome Hub orders ship in 4 days. The online store includes tracking.",
            "truncated": False, "fetched_at": "2026-10-22T12:00:00+00:00",
        }):
            self.wid = self.store.add_web("https://example.com/hub")


class WorkflowTests(Fixtures, unittest.TestCase):
    def setUp(self):
        self.fixture()

    def test_three_specialists_handoff_sources_and_preserve_links_queries_and_trace(self):
        result = research_answer("Compare SmartHome Hub across documents, database and web pages", self.store)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(set(result["source_types"]), {"document", "database", "web"})
        agents = {step["agent"]: step for step in result["research_trace"]}
        self.assertEqual(len(agents), 6)
        self.assertTrue(all(step["status"] == "complete" for step in agents.values()))
        self.assertIn("3-year", result["answer"])
        self.assertIn("stock = 24", result["answer"])
        self.assertIn("4 days", result["answer"])
        web = next(source for source in result["sources"] if source["source_type"] == "web")
        database = next(source for source in result["sources"] if source["source_type"] == "database")
        self.assertEqual(web["url"], "https://example.com/hub")
        self.assertIn("2026", web["fetched_at"])
        self.assertIn("SELECT", database["sql"])
        json.dumps(result)  # Chat persistence accepts the complete result shape.

    def test_planner_routes_table_count_to_database_without_unrelated_document_numbers(self):
        tasks = plan_research("How many products are there?", self.store)
        self.assertEqual([task.tool for task in tasks], ["database_search"])
        result = research_answer("How many products are there?", self.store)
        self.assertEqual(result["source_types"], ["database"])
        self.assertIn("products_count = 3", result["answer"])
        self.assertNotIn("3-year", result["answer"])

    def test_one_failed_connector_keeps_other_results_and_discloses_failure(self):
        with patch.object(self.store, "search_databases", side_effect=ValueError("Database unavailable")):
            result = research_answer("SmartHome Hub", self.store)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(set(result["source_types"]), {"document", "web"})
        self.assertTrue(result["warnings"])
        self.assertEqual(next(step for step in result["research_trace"] if step["agent"] == "Database specialist")["status"], "error")

    def test_corrupt_database_cannot_abort_planning_or_other_specialists(self):
        (self.store.root / f"{self.sid}.sqlite").write_bytes(b"Damaged database copy")
        result = research_answer("SmartHome Hub", self.store)
        self.assertEqual(result["status"], "answered")
        self.assertEqual(set(result["source_types"]), {"document", "web"})
        self.assertTrue(result["warnings"])

    def test_no_evidence_never_loads_model_or_invents_answer(self):
        factory = Mock(side_effect=AssertionError("No model should load"))
        result = research_answer("Quantum zebras dancing on Neptune", self.store, answer_mode="grounded", chat_client_factory=factory)
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["sources"], [])
        factory.assert_not_called()

    def test_wrong_ai_quantity_falls_back_to_cited_original_records(self):
        chat = SimpleNamespace(settings=SimpleNamespace(temperature=1,max_tokens=None,random_seed=None))
        chat.complete_streaming_chat = lambda messages: iter([SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content="The SmartHome Hub stock is 999."))])])
        result = research_answer("What is the stock of SmartHome Hub?", self.store, chat_client=chat, answer_mode="grounded")
        self.assertEqual(result["answer_method"], "none")
        self.assertEqual(result["status"], "generation_unavailable")
        self.assertIn("stock = 24", " ".join(s["content"] for s in result["sources"]))
        self.assertNotIn("999", result["answer"])

    def test_social_and_overview_routes_still_work_without_mcp_or_models(self):
        factory = Mock(side_effect=AssertionError("Unexpected model"))
        with patch("research_workflow._retrieve", side_effect=AssertionError("Unexpected retrieval")):
            social = research_answer("u love me", self.store, chat_client_factory=factory)
            overview = research_answer("whats the documdent about", self.store, chat_client_factory=factory)
        self.assertEqual(social["status"], "assistant_help")
        self.assertEqual(overview["answer_kind"], "overview")
        self.assertIn("3-year", overview["answer"])
        factory.assert_not_called()

    def test_reviewer_deduplicates_and_balances_evidence(self):
        source = {"filename": "a.txt", "source_type": "document", "content": "Exact evidence"}
        web = {"filename": "Page", "source_type": "web", "content": "Web evidence"}
        result = review_evidence([{"sources": [source, source]}, {"sources": [web]}])
        self.assertEqual(result, [source, web])


class MCPTests(Fixtures, unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.fixture()

    async def test_discovery_typed_calls_and_error_responses_over_protocol(self):
        async with Client(build_server(self.store)) as client:
            tools = (await client.list_tools()).tools
            names = {tool.name for tool in tools}
            self.assertTrue({"document_search", "database_query", "database_search", "web_search", "web_refresh", "list_sources"} <= names)
            self.assertTrue(next(tool for tool in tools if tool.name == "database_query").annotations.read_only_hint)
            result = await client.call_tool("database_search", {"query": "How many products are there?"})
            self.assertFalse(result.is_error)
            self.assertIn("products_count = 3", result.structured_content["sources"][0]["content"])
            blocked = await client.call_tool("database_query", {"source_id": self.sid, "sql": "DROP TABLE products"})
            self.assertTrue(blocked.is_error)
            schema = await client.call_tool("database_schema", {"source_id": self.sid})
            self.assertEqual(schema.structured_content["tables"][0]["table"], "products")
            invalid = await client.call_tool("database_search", {"query": {"invalid": "argument"}})
            self.assertTrue(invalid.is_error)
            resource = await client.read_resource("space://sources")
            self.assertIn("hub.txt", resource.contents[0].text)

    async def test_external_stdio_client_uses_same_tools_and_workspace(self):
        server = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).resolve().parents[1] / "space_mcp.py"), "--workspace", str(self.root)])
        async with Client(server, read_timeout_seconds=15) as client:
            catalog = await client.call_tool("list_sources", {})
            self.assertEqual(catalog.structured_content["documents"], ["hub.txt"])
            result = await client.call_tool("database_query", {"source_id": self.sid, "sql": "SELECT COUNT(*) AS count FROM products"})
            self.assertEqual(result.structured_content["rows"], [[3]])


if __name__ == "__main__":
    unittest.main()
