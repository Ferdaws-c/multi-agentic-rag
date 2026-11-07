"""Repeated facts retain distinct SQL, snapshot, and passage provenance."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from agent_roles import AgentTask, EvidenceAssessment, ResearchPlan, SpecialistAction
import rag_core
import research_workflow
import source_connections
from source_connections import SourceStore, example_database


class EvidenceIdentityTests(unittest.TestCase):
    def test_exact_duplicate_sources_are_deduplicated(self):
        source = {"source_type": "document", "filename": "policy.pdf", "content": "A three-year warranty.",
                  "page": 2, "section": "Warranty", "chunk_index": 4}
        self.assertEqual(research_workflow.review_evidence([{"sources": [source, dict(source)]}]), [source])

    def test_different_sql_or_parameters_with_equal_result_text_are_retained(self):
        source = {"source_type": "database", "source_id": "db-one", "filename": "products.sqlite · AI query",
                  "content": "matching_count = 2", "sql": "SELECT COUNT(*) AS matching_count FROM products WHERE stock > ?",
                  "parameters": [30]}
        changed_parameter = {**source, "parameters": [35]}
        corrected_sql = {**source, "sql": "SELECT COUNT(*) AS matching_count FROM products WHERE stock >= ?"}
        another_database = {**source, "source_id": "db-two"}
        sources = [source, changed_parameter, corrected_sql, another_database]
        self.assertEqual(research_workflow.review_evidence([{"sources": sources}], limit=8), sources)

    def test_refreshed_snapshot_and_different_url_with_same_text_are_retained(self):
        source = {"source_type": "web", "source_id": "page-one", "filename": "Warranty policy",
                  "content": "A three-year warranty.", "url": "https://example.com/warranty",
                  "fetched_at": "2026-10-21T12:00:00+00:00"}
        refreshed = {**source, "fetched_at": "2026-10-22T12:00:00+00:00"}
        another_url = {**source, "url": "https://example.com/another-policy"}
        sources = [source, refreshed, another_url]
        self.assertEqual(research_workflow.review_evidence([{"sources": sources}]), sources)

    def test_equal_document_passages_keep_page_section_and_chunk_provenance(self):
        source = {"source_type": "document", "filename": "policy.pdf", "content": "A three-year warranty.",
                  "page": 2, "section": "Hardware", "chunk_index": 4}
        sources = [source, {**source, "page": 3}, {**source, "section": "Accessories"}, {**source, "chunk_index": 5}]
        self.assertEqual(research_workflow.review_evidence([{"sources": sources}]), sources)


class ProvenanceRetryTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(patch.object(rag_core, "DB_FILE", self.root / "empty-index.db"))
        self.store = SourceStore(self.root / "sources")
        self.reviewed_pools = []

    def roles(self, specialist, actions):
        task = AgentTask(specialist, "SmartHome Hub warranty" if specialist == "web" else "Count products with stock at least 37", "Find the requested evidence.")

        def evaluate(_question, pool, _catalog, round_number):
            self.reviewed_pools.append([dict(source) for source in pool])
            if round_number == 1:
                return EvidenceAssessment(False, "A corrected source receipt is needed.", ["The requested condition or current snapshot."], [task], [])
            return EvidenceAssessment(True, "The corrected receipt supports the answer.", [], [], ["E2"])

        return SimpleNamespace(plan=Mock(return_value=ResearchPlan([task], "Use the relevant specialist.")),
                               act=Mock(side_effect=actions), evaluate=evaluate)

    def test_corrected_sql_with_same_count_reaches_evaluator_as_new_evidence(self):
        source_id = self.store.add_database("products.sqlite", example_database())
        original_sql = "SELECT COUNT(*) AS matching_count FROM products WHERE stock > 30"
        corrected_sql = "SELECT COUNT(*) AS matching_count FROM products WHERE stock >= 37"
        roles = self.roles("database", [
            SpecialistAction("database_query", {"source_id": source_id, "sql": original_sql}, "Initial filter."),
            SpecialistAction("database_query", {"source_id": source_id, "sql": corrected_sql}, "Correct the requested filter."),
        ])
        with patch.object(research_workflow, "AgentRoles", return_value=roles):
            result = research_workflow.research_answer("In the database, how many products have stock at least 37?", self.store,
                                                      agent_client=object(), max_rounds=2)
        self.assertEqual(result["status"], "answered")
        self.assertEqual([len(pool) for pool in self.reviewed_pools], [1, 2])
        first, second = self.reviewed_pools[-1]
        self.assertEqual(first["content"], second["content"])
        self.assertEqual(second["evidence_id"], "E2")
        self.assertEqual(result["sources"][0]["sql"], corrected_sql)
        self.assertEqual(result["sources"][0]["source_id"], source_id)

    def test_refreshed_same_text_reaches_evaluator_as_new_snapshot_evidence(self):
        snapshot = {"url": "https://example.com/warranty", "resolved_url": "https://example.com/warranty", "name": "Warranty policy",
                    "text": "SmartHome Hub hardware has a three-year warranty. Keep the original receipt for service.",
                    "fetched_at": "2026-10-21T12:00:00+00:00", "truncated": False}
        with patch.object(source_connections, "fetch_page", return_value=snapshot):
            source_id = self.store.add_web(snapshot["url"])
        roles = self.roles("web", [
            SpecialistAction("web_search", {"source_id": source_id, "query": "SmartHome Hub warranty"}, "Inspect the saved snapshot."),
            SpecialistAction("web_refresh", {"source_id": source_id}, "Fetch the requested latest snapshot."),
        ])
        refreshed = {**snapshot, "fetched_at": "2026-10-22T12:00:00+00:00"}
        with patch.object(research_workflow, "AgentRoles", return_value=roles), patch.object(source_connections, "fetch_page", return_value=refreshed) as fetch:
            result = research_workflow.research_answer("What is the latest SmartHome Hub warranty on the web? Please refresh the page.",
                                                      self.store, agent_client=object(), max_rounds=2)
        fetch.assert_called_once_with(snapshot["url"])
        self.assertEqual(result["status"], "answered")
        self.assertEqual([len(pool) for pool in self.reviewed_pools], [1, 2])
        first, second = self.reviewed_pools[-1]
        self.assertEqual(first["content"], second["content"])
        self.assertNotEqual(first["fetched_at"], second["fetched_at"])
        self.assertEqual(result["sources"][0]["evidence_id"], "E2")
        self.assertEqual(result["sources"][0]["fetched_at"], refreshed["fetched_at"])


if __name__ == "__main__":
    unittest.main()
