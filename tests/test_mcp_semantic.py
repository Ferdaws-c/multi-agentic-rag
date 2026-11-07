"""Real MCP protocol checks for lazy hybrid retrieval and disclosed fallbacks."""
from contextlib import ExitStack
import json
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from mcp import Client

import rag_core
from embedding_index import write_metadata
import source_connections
from source_connections import SourceStore, example_database
from space_mcp import build_server


class SemanticMCPTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.store = SourceStore(self.root / "sources")
        self.index = self.root / "knowledge_base.db"
        self.stack.enter_context(patch.object(rag_core, "DB_FILE", self.index))
        with closing(sqlite3.connect(self.index)) as conn, conn:
            conn.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY,filename TEXT,content TEXT,embedding TEXT,section TEXT,page INTEGER)")
            conn.executemany("INSERT INTO documents(filename,content,embedding,section,page) VALUES(?,?,?,?,?)", [
                ("less-relevant.txt", "The Hub hardware warranty covers three years.", "[0,1]", "Hub hardware warranty", 2),
                ("more-relevant.txt", "The Hub hardware warranty covers three years.", "[1,0]", "Hub hardware warranty", 7),
            ])

    @staticmethod
    def embedding_client(vector=None):
        client = Mock()
        client.generate_embeddings.return_value = SimpleNamespace(
            data=[SimpleNamespace(embedding=vector if vector is not None else [1.0, 0.0])])
        return client

    async def test_lazy_factory_semantically_ranks_actual_mcp_document_results(self):
        embedding = self.embedding_client()
        factory = Mock(return_value=embedding)
        async with Client(build_server(self.store, embedding_client_factory=factory)) as client:
            catalog = await client.call_tool("list_sources", {})
            self.assertEqual(catalog.structured_content["retrieval"]["documents_configured_mode"], "hybrid")
            factory.assert_not_called()
            result = await client.call_tool("document_search", {"query": "Hub hardware warranty"})
            self.assertFalse(result.is_error)
            payload = result.structured_content
            self.assertEqual(payload["retrieval_mode"], "hybrid")
            self.assertFalse(payload["semantic_fallback"])
            self.assertEqual(payload["warnings"], [])
            self.assertEqual(payload["sources"][0]["filename"], "more-relevant.txt")
            self.assertEqual(payload["sources"][0]["page"], 7)
            self.assertGreater(payload["sources"][0]["semantic_score"], payload["sources"][1]["semantic_score"])
            self.assertTrue(all(source["retrieval_mode"] == "hybrid" for source in payload["sources"]))
            await client.call_tool("document_search", {"query": "Hub hardware warranty"})
        factory.assert_called_once_with()
        self.assertEqual(embedding.generate_embeddings.call_count, 2)

    async def test_mcp_adapter_preserves_known_model_identity_for_hybrid_search(self):
        embedding = self.embedding_client()
        embedding.model_id = "qwen3-embedding-0.6b-generic-cpu:1"
        with closing(sqlite3.connect(self.index)) as connection, connection:
            write_metadata(connection, embedding, 2)
        async with Client(build_server(self.store, embedding_client=embedding)) as client:
            result = await client.call_tool("document_search", {"query": "Hub hardware warranty"})
        self.assertEqual(result.structured_content["retrieval_mode"], "hybrid")
        self.assertFalse(result.structured_content["semantic_fallback"])

    async def test_mcp_discloses_identity_mismatch_without_comparing_wrong_vectors(self):
        embedding = self.embedding_client()
        embedding.model_id = "qwen3-embedding-0.6b-generic-cpu:1"
        with closing(sqlite3.connect(self.index)) as connection, connection:
            write_metadata(connection, SimpleNamespace(model_id="other-model:1"), 2)
        async with Client(build_server(self.store, embedding_client=embedding)) as client:
            result = await client.call_tool("document_search", {"query": "Hub hardware warranty"})
        payload = result.structured_content
        self.assertEqual(payload["retrieval_mode"], "lexical")
        self.assertTrue(payload["semantic_fallback"])
        self.assertIn("Refresh index", " ".join(payload["warnings"]))
        embedding.generate_embeddings.assert_not_called()
        json.dumps(payload)

    async def test_default_server_stays_model_free_and_reports_lexical(self):
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("document_search", {"query": "Hub hardware warranty"})
        self.assertFalse(result.is_error)
        payload = result.structured_content
        self.assertEqual(payload["retrieval_mode"], "lexical")
        self.assertFalse(payload["semantic_fallback"])
        self.assertTrue(payload["sources"])
        self.assertTrue(all(source["semantic_score"] == 0 for source in payload["sources"]))

    async def test_missing_document_scope_does_not_load_model(self):
        factory = Mock(side_effect=AssertionError("Should not need an embedding model"))
        async with Client(build_server(self.store, embedding_client_factory=factory)) as client:
            missing = await client.call_tool("document_search", {
                "query": "Hub hardware warranty", "document_filter": ["not-in-index.txt"]})
        self.assertEqual(missing.structured_content["sources"], [])
        factory.assert_not_called()

    async def test_generated_section_query_with_approximate_filename_still_searches_selected_document(self):
        for query in ("Retrieve hardware_warranty section from hardware_warranties.txt and provide its content.",
                      "Summarize the hardware warranty from hardware_warranties.txt."):
            with self.subTest(query=query):
                embedding = self.embedding_client()
                if query.startswith("Summarize"):
                    # The user-facing router still refuses an unknown explicit
                    # file, while an MCP search must retrieve in its real scope.
                    self.assertEqual(rag_core.get_top_chunks(query, embedding, document_filter=["more-relevant.txt"]), [])
                    embedding.generate_embeddings.assert_not_called()
                async with Client(build_server(self.store, embedding_client=embedding)) as client:
                    result = await client.call_tool("document_search", {
                        "query": query, "focus_query": query, "document_filter": ["more-relevant.txt"],
                    })
                self.assertFalse(result.is_error)
                payload = result.structured_content
                self.assertEqual(payload["retrieval_mode"], "hybrid")
                self.assertFalse(payload["semantic_fallback"])
                self.assertEqual({source["filename"] for source in payload["sources"]}, {"more-relevant.txt"})
                self.assertIn("three years", payload["sources"][0]["content"])
                embedding.generate_embeddings.assert_called_once_with([payload["retrieval_query"]])

    async def test_lexical_fallback_does_not_reinterpret_tool_query_as_missing_file_request(self):
        query = "Hub hardware warranty"
        generated_focus = "Summarize the Hub hardware warranty from hardware_warranties.txt."
        factory = Mock(side_effect=RuntimeError("Embedding runtime offline"))
        async with Client(build_server(self.store, embedding_client_factory=factory)) as client:
            result = await client.call_tool("document_search", {
                "query": query, "focus_query": generated_focus, "document_filter": ["more-relevant.txt"],
            })
        self.assertFalse(result.is_error)
        payload = result.structured_content
        self.assertEqual(payload["retrieval_mode"], "lexical")
        self.assertTrue(payload["semantic_fallback"])
        self.assertEqual({source["filename"] for source in payload["sources"]}, {"more-relevant.txt"})

    async def test_user_overview_routing_stays_available_outside_mcp_search(self):
        embedding = self.embedding_client()
        sources = rag_core.get_top_chunks("What are all my documents about?", embedding)
        self.assertTrue(sources)
        self.assertTrue(all(source["selection_method"] == "document_overview" for source in sources))
        embedding.generate_embeddings.assert_not_called()

    async def test_factory_failure_returns_keyword_evidence_with_clear_warning(self):
        factory = Mock(side_effect=RuntimeError("Embedding runtime offline"))
        async with Client(build_server(self.store, embedding_client_factory=factory)) as client:
            result = await client.call_tool("document_search", {"query": "Hub hardware warranty"})
        self.assertFalse(result.is_error)
        payload = result.structured_content
        self.assertEqual(payload["retrieval_mode"], "lexical")
        self.assertTrue(payload["semantic_fallback"])
        self.assertTrue(payload["sources"])
        self.assertIn("keyword search", payload["warnings"][0])
        self.assertIn("offline", payload["warnings"][0])
        self.assertTrue(all(source["semantic_fallback"] for source in payload["sources"]))

    async def test_invalid_or_incompatible_model_vectors_never_claim_semantic_search(self):
        for vector in ([], [1, 0, 0], [float("nan"), 1], [0, 0]):
            with self.subTest(vector=vector):
                embedding = self.embedding_client(vector)
                async with Client(build_server(self.store, embedding_client=embedding)) as client:
                    result = await client.call_tool("document_search", {"query": "Hub hardware warranty"})
                self.assertFalse(result.is_error)
                payload = result.structured_content
                self.assertEqual(payload["retrieval_mode"], "lexical")
                self.assertTrue(payload["semantic_fallback"])
                self.assertTrue(payload["warnings"])
                self.assertTrue(payload["sources"])

    async def test_scope_is_applied_before_semantic_search(self):
        embedding = self.embedding_client()
        async with Client(build_server(self.store, embedding_client=embedding)) as client:
            result = await client.call_tool("document_search", {
                "query": "Hub hardware warranty", "document_filter": ["less-relevant.txt"]})
        self.assertEqual(result.structured_content["retrieval_mode"], "hybrid")
        self.assertEqual({source["filename"] for source in result.structured_content["sources"]}, {"less-relevant.txt"})

    async def test_mcp_semantic_search_retrieves_paraphrase_without_keyword_overlap(self):
        question = "How long am I protected if the unit breaks?"
        embedding = self.embedding_client()
        # The regular document answer path retains its existing lexical gate.
        self.assertEqual(rag_core.get_top_chunks(question, embedding), [])
        async with Client(build_server(self.store, embedding_client=embedding)) as client:
            result = await client.call_tool("document_search", {"query": question})
        payload = result.structured_content
        self.assertFalse(result.is_error)
        self.assertEqual(payload["retrieval_mode"], "hybrid")
        self.assertEqual(len(payload["sources"]), 1)
        source = payload["sources"][0]
        self.assertEqual(source["filename"], "more-relevant.txt")
        self.assertEqual(source["retrieval_match"], "semantic")
        self.assertEqual(source["lexical_score"], 0)
        self.assertEqual(source["semantic_score"], 1)
        self.assertIn("three years", source["content"])
        # The caller must opt into semantic candidates again when selecting
        # evidence; ordinary grounded answering does not silently loosen scope.
        self.assertEqual(rag_core._evidence([source], question), [])
        self.assertEqual(rag_core._evidence([source], question, allow_semantic_only=True), [source])

    async def test_weak_semantic_similarity_is_not_treated_as_evidence(self):
        with closing(sqlite3.connect(self.index)) as conn, conn:
            conn.execute("DELETE FROM documents")
            conn.execute("INSERT INTO documents(filename,content,embedding,section,page) VALUES(?,?,?,?,?)",
                         ("warranty.txt", "The Hub hardware warranty covers three years.", "[1,0]", "Hub warranty", 2))
        for vector in ([0.0, 1.0], [.54, (1 - .54 ** 2) ** .5]):
            with self.subTest(vector=vector):
                async with Client(build_server(self.store, embedding_client=self.embedding_client(vector))) as client:
                    result = await client.call_tool("document_search", {"query": "How do penguins migrate?"})
                payload = result.structured_content
                self.assertEqual(payload["sources"], [])
                self.assertEqual(payload["retrieval_mode"], "hybrid")
                self.assertFalse(payload["semantic_fallback"])

    async def test_mcp_schema_rejects_unbounded_queries_and_limits(self):
        async with Client(build_server(self.store)) as client:
            for arguments in ({"query": "x" * 5001}, {"query": "Hub", "limit": 0},
                              {"query": "Hub", "limit": 13}, {"query": "   "}):
                with self.subTest(arguments=arguments):
                    result = await client.call_tool("document_search", arguments)
                    self.assertTrue(result.is_error)

    async def test_disabled_source_cannot_be_inspected_or_refreshed_through_mcp(self):
        database = self.store.add_database("inventory.sqlite", example_database())
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://example.com/page", "resolved_url": "https://example.com/page", "name": "Page",
            "text": "Hub hardware warranty.", "fetched_at": "2026-10-22T12:00:00+00:00", "truncated": False,
        }):
            web = self.store.add_web("https://example.com/page")
        self.store.set_enabled(database, False)
        self.store.set_enabled(web, False)
        with patch.object(self.store, "refresh_web", side_effect=AssertionError("Disabled source must not use network")) as refresh:
            async with Client(build_server(self.store)) as client:
                for tool, arguments in (("database_schema", {"source_id": database}),
                                        ("database_search", {"source_id": database, "query": "Hub"}),
                                        ("web_search", {"source_id": web, "query": "Hub"}),
                                        ("web_refresh", {"source_id": web})):
                    with self.subTest(tool=tool):
                        result = await client.call_tool(tool, arguments)
                        self.assertTrue(result.is_error)
            refresh.assert_not_called()


if __name__ == "__main__":
    unittest.main()
