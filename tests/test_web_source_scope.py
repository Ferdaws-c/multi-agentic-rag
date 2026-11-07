"""Trusted web inclusion scopes cannot be broadened by an AI tool argument."""
from contextlib import ExitStack
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

from mcp import Client

import rag_core
import source_connections
from source_connections import SourceStore, example_database
from space_mcp import build_server


class WebScopeTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.index = self.root / "knowledge.db"
        self.stack.enter_context(patch.object(rag_core, "DB_FILE", self.index))
        with closing(sqlite3.connect(self.index)) as connection, connection:
            connection.execute("CREATE TABLE documents(id INTEGER PRIMARY KEY,filename TEXT,content TEXT,embedding TEXT)")
            connection.execute("INSERT INTO documents(filename,content,embedding) VALUES('policy.txt','Hardware warranty lasts 3 years.','[1,0]')")
        self.store = SourceStore(self.root / "sources")
        self.database = self.store.add_database("products.sqlite", example_database())
        self.first = self.page("https://example.com/", "Example Domain", "This domain is for use in documentation examples without needing permission.")
        self.second = self.page("https://shipping.example/", "Shipping policy", "Standard shipping takes 4 days and every order has tracking.")

    def page(self, url, title, text):
        with patch.object(source_connections, "fetch_page", return_value={
            "url": url, "resolved_url": url, "name": title, "text": text,
            "fetched_at": "2026-10-24T12:00:00+00:00", "truncated": False,
        }):
            return self.store.add_web(url)

    def test_store_intersects_enabled_explicit_and_set_scope_without_broadening(self):
        both = self.store.search_web("documentation examples shipping", limit=8)
        self.assertEqual({source["source_id"] for source in both["sources"]}, {self.first, self.second})
        selected = self.store.search_web("documentation examples shipping", source_ids=[self.first])
        self.assertEqual({source["source_id"] for source in selected["sources"]}, {self.first})
        self.assertEqual(self.store.search_web("shipping", self.second, source_ids=[self.first])["sources"], [])
        for scope in ([], ["unknown-source"]):
            self.assertEqual(self.store.search_web("documentation examples shipping", source_ids=scope)["sources"], [])
        self.store.set_enabled(self.first, False)
        self.assertEqual(self.store.search_web("documentation examples shipping", source_ids=[self.first])["sources"], [])

    def test_named_snapshot_can_be_read_across_languages_without_fabricated_score(self):
        query = "ما الغرض من هذا الموقع؟"
        self.assertEqual(self.store.search_web(query)["sources"], [])
        result = self.store.search_web(query, source_ids=[self.first])
        self.assertEqual(result["retrieval_mode"], "scoped_snapshot")
        self.assertEqual({s["source_id"] for s in result["sources"]}, {self.first})
        self.assertTrue(all("score" not in s for s in result["sources"]))
        self.assertEqual(self.store.search_web(query, source_id=self.first)["sources"], [])
        self.assertEqual(self.store.search_web(query, source_ids=[])["sources"], [])
        self.assertEqual(self.store.search_web(query, self.second, source_ids=[self.first])["sources"], [])

    async def test_mcp_catalog_filters_only_web_and_search_cannot_escape_scope(self):
        async with Client(build_server(self.store, web_source_ids=[self.first])) as client:
            catalog = (await client.call_tool("list_sources", {})).structured_content
            self.assertEqual(catalog["documents"], ["policy.txt"])
            self.assertEqual({source["id"] for source in catalog["connections"]}, {self.database, self.first})
            result = await client.call_tool("web_search", {"query": "documentation examples shipping", "limit": 8})
            self.assertFalse(result.is_error)
            payload = result.structured_content
            self.assertEqual({source["source_id"] for source in payload["sources"]}, {self.first})
            self.assertTrue(payload["scoped"])
            self.assertEqual(payload["source_scope"], [self.first])
            outside = await client.call_tool("web_search", {"query": "shipping", "source_id": self.second})
            self.assertTrue(outside.is_error)
            count = await client.call_tool("database_aggregate", {"source_id": self.database, "table": "products"})
            self.assertEqual(count.structured_content["rows"], [[3]])

    async def test_empty_and_unknown_mcp_scopes_never_mean_all_web_sources(self):
        for scope in ([], ["unknown-source"]):
            with self.subTest(scope=scope):
                async with Client(build_server(self.store, web_source_ids=scope)) as client:
                    catalog = (await client.call_tool("list_sources", {})).structured_content
                    result = await client.call_tool("web_search", {"query": "documentation examples shipping"})
                    self.assertEqual({source["id"] for source in catalog["connections"]}, {self.database})
                    self.assertEqual(result.structured_content["sources"], [])
                    self.assertTrue(result.structured_content["scoped"])

    async def test_refresh_outside_scope_is_blocked_before_network(self):
        with patch.object(self.store, "refresh_web", side_effect=AssertionError("No out-of-scope fetch")) as refresh:
            async with Client(build_server(self.store, web_source_ids=[self.first])) as client:
                result = await client.call_tool("web_refresh", {"source_id": self.second})
            self.assertTrue(result.is_error)
            refresh.assert_not_called()

    async def test_refresh_inside_scope_and_dynamic_disable_still_respect_authorization(self):
        with patch.object(self.store, "refresh_web", return_value=self.first) as refresh:
            async with Client(build_server(self.store, web_source_ids=[self.first])) as client:
                allowed = await client.call_tool("web_refresh", {"source_id": self.first})
                self.assertFalse(allowed.is_error)
                self.store.set_enabled(self.first, False)
                blocked = await client.call_tool("web_refresh", {"source_id": self.first})
                search = await client.call_tool("web_search", {"query": "documentation examples"})
            refresh.assert_called_once_with(self.first)
            self.assertTrue(blocked.is_error)
            self.assertEqual(search.structured_content["sources"], [])

    async def test_none_scope_preserves_default_unscoped_behavior(self):
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("web_search", {"query": "documentation examples shipping", "limit": 8})
        self.assertEqual({source["source_id"] for source in result.structured_content["sources"]}, {self.first, self.second})
        self.assertFalse(result.structured_content["scoped"])
        self.assertIsNone(result.structured_content["source_scope"])

    async def test_named_small_document_reads_all_sections_without_other_files_or_embeddings(self):
        with closing(sqlite3.connect(self.index)) as conn, conn:
            conn.execute("INSERT INTO documents(filename,content,embedding) VALUES('other.txt','Unrelated facts','[1,0]')")
            conn.execute("INSERT INTO documents(filename,content,embedding) VALUES('policy.txt','Accessories warranty lasts 90 days.','[1,0]')")
        factory = Mock(side_effect=AssertionError("A complete small file needs no semantic search"))
        async with Client(build_server(self.store, document_names=["policy.txt"], embedding_client_factory=factory)) as client:
            catalog = (await client.call_tool("list_sources", {})).structured_content
            self.assertEqual(catalog["documents"], ["policy.txt"])
            result = (await client.call_tool("document_search", {"query": "warranty durations", "limit": 1})).structured_content
            self.assertEqual(result["retrieval_mode"], "scoped_document")
            self.assertEqual(len(result["sources"]), 2)
            self.assertEqual({s["filename"] for s in result["sources"]}, {"policy.txt"})
            outside = await client.call_tool("document_search", {"query": "facts", "document_filter": ["other.txt"]})
            self.assertTrue(outside.is_error)
        factory.assert_not_called()

    def test_invalid_scope_types_fail_instead_of_using_substring_membership(self):
        for scope in (self.first, {"id": self.first}, [None]):
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                self.store.search_web("documentation", source_ids=scope)
            with self.subTest(scope=scope), self.assertRaises(ValueError):
                build_server(self.store, web_source_ids=scope)


if __name__ == "__main__":
    unittest.main()
