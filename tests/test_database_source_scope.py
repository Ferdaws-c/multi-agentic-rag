"""Database scope is enforced by every MCP database tool, not just agent prompts."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from mcp import Client
import rag_core
from source_connections import SourceStore, example_database
from space_mcp import build_server


class DatabaseScopeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(patch.object(rag_core, "DB_FILE", self.root / "missing-index.db"))
        self.store = SourceStore(self.root / "sources")
        self.first = self.store.add_database("selected.sqlite", example_database())
        self.other = self.store.add_database("other.sqlite", example_database())

    async def test_catalog_and_all_tools_reject_other_databases_before_execution(self):
        async with Client(build_server(self.store, database_source_ids=[self.first])) as client:
            catalog = (await client.call_tool("list_sources", {})).structured_content
            self.assertEqual({s["id"] for s in catalog["connections"]}, {self.first})
            for tool, arguments in (
                ("database_schema", {}), ("database_search", {"query": "products"}),
                ("database_query", {"sql": "SELECT COUNT(*) FROM products"}),
                ("database_aggregate", {"table": "products", "aggregate": "count"}),
            ):
                with self.subTest(tool=tool):
                    result = await client.call_tool(tool, {"source_id": self.other, **arguments})
                    self.assertTrue(result.is_error)
            result = (await client.call_tool("database_aggregate", {"source_id": self.first, "table": "products",
                "aggregate": "count", "filters": [{"column": "stock", "operator": ">", "value": 30}]})).structured_content
            self.assertEqual(result["rows"], [[2]])

    async def test_empty_scope_never_means_search_all_databases(self):
        async with Client(build_server(self.store, database_source_ids=[])) as client:
            self.assertEqual((await client.call_tool("list_sources", {})).structured_content["connections"], [])
            result = (await client.call_tool("database_search", {"query": "count products"})).structured_content
            self.assertEqual(result["sources"], [])
            denied = await client.call_tool("database_schema", {"source_id": self.first})
            self.assertTrue(denied.is_error)

    async def test_unscoped_search_is_still_limited_to_selected_database(self):
        async with Client(build_server(self.store, database_source_ids=[self.first])) as client:
            result = (await client.call_tool("database_search", {"query": "count products"})).structured_content
            self.assertTrue(result["sources"])
            self.assertEqual({s["source_id"] for s in result["sources"]}, {self.first})


if __name__ == "__main__":
    unittest.main()
