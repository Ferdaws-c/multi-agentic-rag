"""MCP text-query cleanup retains facts and leaves database intents untouched."""
from contextlib import ExitStack
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from mcp import Client

import rag_core
import source_connections
from source_connections import SourceStore, example_database, rank_sources
from space_mcp import _retrieval_query, build_server


class RetrievalQueryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.index = self.root / "knowledge_base.db"
        self.stack.enter_context(patch.object(rag_core, "DB_FILE", self.index))
        self.store = SourceStore(self.root / "sources")
        with closing(sqlite3.connect(self.index)) as connection, connection:
            connection.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY,filename TEXT,content TEXT,embedding TEXT,section TEXT)")
            connection.executemany("INSERT INTO documents(filename,content,embedding,section) VALUES(?,?,?,?)", [
                ("hardware_warranty.txt", "SmartHome Hub hardware has a 3-year limited hardware warranty from the original purchase date.", "[1,0]", "Hardware warranty"),
                ("other_policy.txt", "Other Hub hardware has a 999-year warranty.", "[0,1]", "Hardware warranty"),
            ])
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://space-demo.example/shipping", "resolved_url": "https://space-demo.example/shipping",
            "name": "Shipping policy SYNTHETIC FIXTURE", "text": "SYNTHETIC EVALUATION FIXTURE\n\nStandard shipping for SmartHome Hub orders takes 4 days. Every order includes a tracking number.",
            "fetched_at": "2026-10-23T12:00:00+00:00", "truncated": False,
        }):
            self.web = self.store.add_web("https://space-demo.example/shipping")

    async def test_command_and_filename_boilerplate_retrieves_real_document_without_embeddings(self):
        query = "Retrieve the 'hardware_warranty' section from the document named 'hardware_warranty.txt'"
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("document_search", {
                "query": query, "focus_query": query, "document_filter": ["hardware_warranty.txt"],
            })
        self.assertFalse(result.is_error)
        payload = result.structured_content
        self.assertEqual(payload["retrieval_mode"], "lexical")
        self.assertEqual({source["filename"] for source in payload["sources"]}, {"hardware_warranty.txt"})
        self.assertIn("3-year", payload["sources"][0]["content"])
        self.assertNotIn("999-year", str(payload))
        self.assertEqual(set(rag_core._tokens(payload["retrieval_query"])), {"hardware", "warranty"})
        self.assertEqual(payload["retrieval_focus_query"], payload["retrieval_query"])

    async def test_command_and_url_boilerplate_retrieves_real_saved_web_passage(self):
        query = "Fetch 'Shipping policy SYNTHETIC FIXTURE' webpage from URL https://space-demo.example/shipping extract average shipping time"
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("web_search", {"query": query, "source_id": self.web})
        self.assertFalse(result.is_error)
        payload = result.structured_content
        self.assertTrue(payload["sources"])
        self.assertIn("4 days", payload["sources"][0]["content"])
        self.assertEqual(payload["sources"][0]["url"], "https://space-demo.example/shipping")
        self.assertEqual(payload["sources"][0]["source_id"], self.web)
        for removed in ("Fetch", "webpage", "URL", "https://", ".example"):
            self.assertNotIn(removed, payload["retrieval_query"])
        self.assertIn("shipping", payload["retrieval_query"])
        self.assertIn("space-demo", payload["retrieval_query"])
        self.assertIn("extract", payload["retrieval_query"])

    async def test_explicit_navigation_wrapper_retrieves_saved_fact_without_embeddings(self):
        query = "Navigate to the URL 'https://space-demo.example/shipping' and retrieve the 'standard_shipping_time' value from the HTML content."
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("web_search", {"query": query, "limit": 1})
        self.assertFalse(result.is_error)
        payload = result.structured_content
        self.assertEqual(len(payload["sources"]), 1)
        self.assertIn("4 days", payload["sources"][0]["content"])
        self.assertEqual(payload["sources"][0]["source_id"], self.web)
        self.assertIn("standard shipping time", payload["retrieval_query"])
        for removed in ("Navigate", "retrieve", "value", "HTML", "content"):
            self.assertNotIn(removed, payload["retrieval_query"])

    async def test_web_body_phrase_breaks_equal_score_tie_against_real_example_domain_text(self):
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://example.com/", "resolved_url": "https://example.com/", "name": "Example Domain",
            "text": "This domain is for use in documentation examples without needing permission. This is not a service; avoid relying on it for testing and monitoring purposes.",
            "fetched_at": "2026-10-23T12:00:00+00:00", "truncated": False,
        }):
            example = self.store.add_web("https://example.com/")
        query = "standard shipping time Example Domain"
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("web_search", {"query": query, "limit": 1})
            domain = await client.call_tool("web_search", {"query": "documentation examples", "limit": 1})
        self.assertEqual(result.structured_content["sources"][0]["source_id"], self.web)
        self.assertIn("4 days", result.structured_content["sources"][0]["content"])
        self.assertEqual(domain.structured_content["sources"][0]["source_id"], example)
        both = self.store.search_web(query, limit=5)["sources"]
        self.assertEqual(len(both), 2)
        self.assertEqual(both[0]["lexical_score"], both[1]["lexical_score"])
        self.assertGreater(both[0]["matched_body_bigrams"], both[1]["matched_body_bigrams"])

    def test_body_phrase_tiebreak_is_opt_in_and_lexical_admission_stays_unchanged(self):
        sources = [
            {"filename": "Example Domain", "section": "Example Domain", "content": "This domain is for use in documentation examples."},
            {"filename": "Delivery notes", "section": "Delivery notes", "content": "Standard shipping takes 4 days."},
        ]
        query = "standard shipping time Example Domain"
        ordinary = rank_sources(query, sources)
        web = rank_sources(query, sources, body_phrase_tiebreak=True)
        self.assertEqual(ordinary[0]["filename"], "Example Domain")
        self.assertEqual(web[0]["filename"], "Delivery notes")
        self.assertEqual({source["filename"]: source["lexical_score"] for source in ordinary},
                         {source["filename"]: source["lexical_score"] for source in web})
        self.assertNotIn("matched_body_bigrams", ordinary[0])
        self.assertEqual(rank_sources("quantum zebra telemetry", sources, body_phrase_tiebreak=True), [])

    async def test_cleanup_does_not_turn_unknown_facts_into_evidence(self):
        async with Client(build_server(self.store)) as client:
            for tool, arguments in (
                ("document_search", {"query": "Retrieve quantum zebra telemetry section from document", "document_filter": ["hardware_warranty.txt"]}),
                ("web_search", {"query": "Fetch quantum zebra telemetry webpage output", "source_id": self.web}),
            ):
                with self.subTest(tool=tool):
                    result = await client.call_tool(tool, arguments)
                    self.assertFalse(result.is_error)
                    self.assertEqual(result.structured_content["sources"], [])
                    self.assertIn("quantum zebra telemetry", result.structured_content["retrieval_query"])

    async def test_missing_explicit_document_scope_remains_empty_after_cleanup(self):
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("document_search", {
                "query": "Retrieve hardware_warranty section from hardware_warranty.txt", "document_filter": ["not-indexed.txt"],
            })
        self.assertEqual(result.structured_content["sources"], [])
        self.assertTrue(result.structured_content["retrieval_query"])

    async def test_database_search_receives_unchanged_count_intent(self):
        database = self.store.add_database("products.sqlite", example_database())
        original = "How many products are there?"
        with patch.object(self.store, "search_databases", wraps=self.store.search_databases) as search:
            async with Client(build_server(self.store)) as client:
                result = await client.call_tool("database_search", {"query": original, "source_id": database})
        search.assert_called_once_with(original, database, 5)
        self.assertIn("products_count = 3", result.structured_content["sources"][0]["content"])

    def test_facts_dates_entities_comparisons_and_return_policy_are_preserved(self):
        query = "Compare SmartHome Hub return policy after 2026-10-23 with stock >= 30 and shipping before 2026-11-01"
        self.assertEqual(_retrieval_query(query), query)
        command = _retrieval_query("Return the SmartHome Hub return policy text")
        self.assertIn("SmartHome Hub return policy", command)
        self.assertFalse(command.startswith("Return"))
        for factual in ("Return policy duration is 30 days", "Refund and return policy after 2026-10-23", "Return values for stock"):
            self.assertEqual(_retrieval_query(factual), factual)
        self.assertEqual(_retrieval_query("Compare SmartHome Hub across documents, database and web pages"), "Compare SmartHome Hub")

    def test_url_host_path_words_and_filename_stem_survive_without_suffix_noise(self):
        cleaned = _retrieval_query("Fetch URL https://docs.example.com/products/SmartHome_Hub/warranty.pdf?utm_source=demo")
        self.assertIn("docs example", cleaned)
        self.assertIn("products SmartHome Hub warranty", cleaned)
        for noise in ("https", ".com", ".pdf", "utm_source"):
            self.assertNotIn(noise, cleaned)

    def test_natural_fact_queries_preserve_entity_and_technical_names(self):
        for query in ("What is Fetch.ai token price on 2026-10-23?",
                      "What did Provide Corporation report in 2026?",
                      "Which voltage is specified for the Output connector?",
                      "How does extract work in the text output section?",
                      "What did Navigate Corporation provide in its HTML content?",
                      "Navigate Corporation shipping policy"):
            with self.subTest(query=query):
                self.assertEqual(_retrieval_query(query), query)

    def test_only_leading_imperative_is_removed_from_factual_subject(self):
        for query, expected in (("Retrieve Fetch.ai token price on 2026-10-23", "Fetch.ai token price on 2026-10-23"),
                                ("Retrieve Provide Corporation revenue in 2026", "Provide Corporation revenue in 2026"),
                                ("Fetch Extract Industries warranty", "Extract Industries warranty"),
                                ("Retrieve Output connector voltage >= 30", "Output connector voltage >= 30"),
                                ("Fetch.ai token price", "Fetch.ai token price")):
            with self.subTest(query=query):
                self.assertEqual(_retrieval_query(query), expected)

    def test_empty_cleaned_query_retains_original_text(self):
        self.assertEqual(_retrieval_query("  Retrieve document section text  "), "Retrieve document section text")


if __name__ == "__main__":
    unittest.main()
