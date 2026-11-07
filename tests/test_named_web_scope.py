"""Explicit named-page constraints must survive model-generated search plans."""
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import source_connections
from research_workflow import _named_web_scope, research_answer
from source_connections import SourceStore, example_database


class NamedPageScopeTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.store = SourceStore(Path(self.directory.name))
        self.domain = self.add_page("Example Domain", "This domain is for use in documentation examples.")
        self.shipping = self.add_page("Shipping policy", "Shipping takes four business days.")

    def add_page(self, name, content, url=None):
        url = url or "https://example.com/" + name.lower().replace(" ", "-")
        with patch.object(source_connections, "fetch_page", return_value={
            "url": url, "resolved_url": url, "name": name, "text": content,
            "fetched_at": "2026-10-24T12:00:00+00:00", "truncated": False,
        }):
            return self.store.add_web(url)

    def test_complete_title_normalizes_case_and_punctuation(self):
        for question in ("What is the saved Example Domain web page for?",
                         "Read EXAMPLE-DOMAIN page.", "Check website Example Domain."):
            with self.subTest(question=question):
                self.assertEqual(_named_web_scope(question, self.store), [self.domain])

    def test_generic_partial_and_document_topic_mentions_are_unscoped(self):
        for question in ("Search the saved web pages for shipping.",
                         "Read Example Domain Archive page.",
                         "Check website Example Domain Archive.",
                         "What does Example Domain mean?",
                         "Explain what the Example Domain page means in this PDF.",
                         "Do not use the saved Example Domain web page."):
            with self.subTest(question=question):
                self.assertIsNone(_named_web_scope(question, self.store))

    def test_positive_source_in_next_clause_survives_negated_mention(self):
        self.assertEqual(_named_web_scope(
            "Do not use the Example Domain page; use the Shipping policy web page.", self.store), [self.shipping])
        self.assertEqual(_named_web_scope(
            "Don't use the Example Domain page; use the Shipping policy page.", self.store), [self.shipping])

    def test_document_request_and_factual_negation_do_not_drop_explicit_web_scope(self):
        for question in ("Report the warranty from this document and the purpose of the Example Domain page.",
                         "Which service is not provided by the Example Domain page?"):
            with self.subTest(question=question):
                self.assertEqual(_named_web_scope(question, self.store), [self.domain])

    def test_multiple_explicit_pages_are_retained(self):
        self.assertEqual(set(_named_web_scope(
            "Compare the Example Domain page and the Shipping policy web page.", self.store)),
            {self.domain, self.shipping})

    def test_disabled_named_page_remains_a_hard_constraint(self):
        self.store.set_enabled(self.domain, False)
        self.assertEqual(_named_web_scope("Read Example Domain page.", self.store), [self.domain])

    def test_arabic_short_name_before_tagline_and_exact_hostname(self):
        zone = self.add_page("زون — تطمن على من تحب، في كل مكان", "مشاركة موقع آمنة للعائلة.", "https://zoneapp.co/")
        for question in (
            "بناءً على موقع زون المحفوظ في المكتبة، ما هو تطبيق زون؟ ولمن هو مخصص؟ وما أبرز مميزاته؟ اذكر المصدر.",
            "بناء على مَوْقِع زُون المحفوظ، ما مميزاته؟",
            "Based on the saved website zoneapp.co, what does it offer?",
            "What is https://zoneapp.co/ for?", "Read zoneapp.co.",
        ):
            with self.subTest(question=question):
                self.assertEqual(_named_web_scope(question, self.store), [zone])
        self.store.set_enabled(zone, False)
        self.assertEqual(_named_web_scope("ما هو موقع زون؟", self.store), [zone])

    def test_bare_brand_names_are_supported_and_hosts_require_exact_boundaries(self):
        zone = self.add_page("زون — تطمن على من تحب، في كل مكان", "مشاركة الموقع.", "https://zoneapp.co/")
        for question in ("ما هو تطبيق زون؟", "What's Zone? What would I use it for?"):
            self.assertEqual(_named_web_scope(question, self.store), [zone])
        for question in (
            "ما هو موقع زون اخر؟",
            "Read notzoneapp.co", "Read zoneapp.co.evil.example", "Read https://other.example/zoneapp.co",
            "Do not use zoneapp.co.", "Don't use https://zoneapp.co/.",
            "لا تستخدم موقع زون المحفوظ.", "لا تستخدم zoneapp.co.",
            "اشرح موقع زون المذكور في الملف.",
        ):
            with self.subTest(question=question):
                self.assertIsNone(_named_web_scope(question, self.store))

    def test_arabic_request_survives_english_agent_queries_without_distractor(self):
        zone = self.add_page("زون — تطمن على من تحب، في كل مكان",
                             "زون يجمع عائلتك في دائرة واحدة على الخريطة. مشاركة موقع آمنة وتنبيهات وصول ذكية.",
                             "https://zoneapp.co/")
        self.add_page("Architecture overview - Model Context Protocol",
                      "The AI app uses tools. App features include notifications and tool execution.",
                      "https://modelcontextprotocol.io/docs/learn/architecture")
        requests = []
        decisions = iter([
            {"tasks": [{"specialist": "web", "query": "Zone app features"}], "reason": "Read the named page."},
            {"tool": "web_search", "arguments": {"query": "Zone app features", "limit": 1}, "reason": "Read the saved source."},
            {"sufficient": True, "reason": "The page describes family location sharing.", "missing": [], "followups": [], "evidence_ids": ["E1"]},
        ])

        def complete(messages):
            requests.append(json.loads(messages[1]["content"].split("\n", 1)[1]))
            return {"choices": [{"message": {"content": json.dumps(next(decisions))}}]}

        client = SimpleNamespace(complete_chat=complete, settings=SimpleNamespace(
            temperature=1.0, max_tokens=1000, random_seed=None, response_format=None))
        result = research_answer(
            "بناءً على موقع زون المحفوظ في المكتبة، ما هو تطبيق زون؟ ولمن هو مخصص؟ وما أبرز مميزاته؟ اذكر المصدر.",
            self.store, agent_client=client, max_rounds=1)
        self.assertEqual(result["status"], "answered")
        self.assertEqual({s["source_id"] for s in result["sources"]}, {zone})
        self.assertEqual({s["url"] for s in result["sources"]}, {"https://zoneapp.co/"})
        self.assertIn("مشاركة موقع", result["answer"])
        self.assertNotIn("Model Context Protocol", result["answer"])
        self.assertEqual(requests[0]["catalog"]["required_specialists"], ["web"])
        self.assertEqual({s["id"] for s in requests[0]["catalog"]["connections"]}, {zone})
        search = next(s for s in result["research_trace"] if s.get("tool") == "web_search" and s["decision_source"] == "tool")
        self.assertEqual(search["retrieval_mode"], "scoped_snapshot")
        self.assertEqual(search["source_scope"], [zone])

    def test_workflow_hides_distractor_from_planner_and_enforces_tool_scope(self):
        database = self.store.add_database("inventory.sqlite", example_database())
        requests = []
        decisions = iter([
            {"tasks": [{"specialist": "web", "query": "documentation examples"}], "reason": "Read the named page."},
            {"tool": "web_search", "arguments": {"query": "documentation examples"}, "reason": "Find its purpose."},
            {"sufficient": True, "reason": "The page states its purpose.", "missing": [], "followups": [], "evidence_ids": ["E1"]},
        ])

        def complete(messages):
            requests.append(json.loads(messages[1]["content"].split("\n", 1)[1]))
            return {"choices": [{"message": {"content": json.dumps(next(decisions))}}]}

        client = SimpleNamespace(complete_chat=complete, settings=SimpleNamespace(
            temperature=1.0, max_tokens=1000, random_seed=None, response_format=None))
        result = research_answer("What is the saved Example Domain web page for?", self.store,
                                 agent_client=client, max_rounds=1)
        catalog = requests[0]["catalog"]["connections"]
        self.assertEqual({item["id"] for item in catalog}, {self.domain, database})
        self.assertEqual({source["source_id"] for source in result["sources"]}, {self.domain})
        self.assertEqual(result["status"], "answered")
        scope_step = next(step for step in result["research_trace"] if step["agent"] == "Source scope")
        self.assertEqual(scope_step["decision_source"], "rule")
        search = next(step for step in result["research_trace"]
                      if step.get("tool") == "web_search" and step["decision_source"] == "tool")
        self.assertTrue(search["scoped"])
        self.assertEqual(search["source_scope"], [self.domain])


if __name__ == "__main__":
    unittest.main()
