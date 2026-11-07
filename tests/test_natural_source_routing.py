"""Ordinary questions exercise real MCP tools without naming a source."""
import json
from contextlib import closing
import sqlite3
import unittest
from unittest.mock import patch

import source_connections
from research_workflow import research_answer
from tests.test_agentic_workflow import ScriptedModel, plan, action, review
from tests.test_rag_core import Chat
from tests.test_research import Fixtures


class NaturalSourceRoutingTests(Fixtures, unittest.TestCase):
    def setUp(self):
        self.fixture()

    def test_device_and_accessory_durations_require_separate_evidence(self):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE documents SET section='Hardware Warranty'")
            db.execute("INSERT INTO documents(filename,content,embedding,section) VALUES(?,?,?,?)",
                       ('hub.txt', 'Included accessories have a 90-day warranty.', '[1,0]', 'Accessories Warranty'))
        model = ScriptedModel([
            plan(('document', 'hub and accessories coverage')),
            action('document_search', query='hub accessories warranty', document_filter=['hub.txt'], limit=1),
            review(True, ['E2']),  # Reviewer incorrectly selects accessories alone.
            review(True, ['E1', 'E2']),
        ])
        result = research_answer('How long are the hub and its accessories covered?', self.store,
            agent_client=model, chat_client=Chat('The hub hardware is covered for 3 years. Included accessories are covered for 90 days.'),
            answer_mode='grounded')
        self.assertEqual(result['answer_method'], 'generated')
        self.assertIn('3 years', result['answer'])
        self.assertIn('90 days', result['answer'])
        self.assertEqual(len(result['sources']), 2)
        self.assertEqual(len(model.messages), 4)

    def test_return_window_does_not_become_a_required_warranty_duration(self):
        from rag_core import answer_from_sources
        sources = [
            {"id": 1, "filename": "terms.txt", "section": "Hardware Warranty", "content": "The hub hardware is covered by a 3-year warranty."},
            {"id": 2, "filename": "terms.txt", "section": "Accessories Warranty", "content": "Included accessories are covered for 90 days."},
            {"id": 3, "filename": "terms.txt", "section": "Return and Refund Policy", "content": "The hub can be returned within 30 days."},
        ]
        result = answer_from_sources("How long are the hub and its accessories covered?", sources,
            Chat("The hub is covered for 3 years. Its accessories are covered for 90 days."), "grounded")
        self.assertEqual(result["answer_method"], "generated")
        self.assertNotIn("30 days", result["answer"])

    def test_stock_comparator_is_repaired_before_real_sql_execution(self):
        model = ScriptedModel([
            plan(('database', 'products with more than 30 in stock')),
            action('database_aggregate', source_id=self.sid, table='products', aggregate='count',
                   filters=[{'column': 'stock', 'operator': '>=', 'value': 30}]),
            action('database_aggregate', source_id=self.sid, table='products', aggregate='count',
                   filters=[{'column': 'stock', 'operator': '>', 'value': 30}]),
            review(True, ['E1']),
        ])
        result = research_answer('How many of our products have more than 30 in stock?', self.store,
            agent_client=model, chat_client=Chat('There are 2 products with stock greater than 30.'), answer_mode='grounded')
        self.assertEqual(result['answer_method'], 'generated')
        self.assertIn('"stock" > ?', result['sources'][0]['sql'])
        receipts = [s for s in result['research_trace'] if s.get('executed_sql')]
        self.assertEqual(len(receipts), 1)
        self.assertNotIn('>=', receipts[0]['executed_sql'])

    def test_valid_executed_sql_can_recover_from_an_inconclusive_reviewer(self):
        model = ScriptedModel([
            plan(('database', 'products with stock above 30')),
            action('database_aggregate', source_id=self.sid, table='products', aggregate='count',
                   filters=[{'column': 'stock', 'operator': '>', 'value': 30}]),
            review(False, missing=['stock count']),
            {'supported': True},
        ])
        result = research_answer('How many products have more than 30 in stock?', self.store,
            agent_client=model, chat_client=Chat('There are 2 products with more than 30 in stock.'),
            answer_mode='grounded', max_rounds=1)
        self.assertEqual(result['answer_method'], 'generated')
        self.assertTrue(result['claims_verified'])
        self.assertTrue(any(s['agent'] == 'SQL answer recovery' for s in result['research_trace']))
        self.assertEqual(result['sources'][0]['parameters'], [30])

    def test_inventory_ranking_cannot_be_answered_only_from_a_web_page(self):
        model = ScriptedModel([
            plan(('web', 'most interesting item')),
            plan(('database', 'which inventory item has the most stock')),
            action('database_query', source_id=self.sid,
                   sql='SELECT name, stock FROM products ORDER BY stock DESC LIMIT 1'),
            review(True, ['E1']),
        ])
        result = research_answer('Which item do we have the most of?', self.store,
            agent_client=model, chat_client=Chat('The Motion Sensor has the most stock, with 58 units.'), answer_mode='grounded')
        self.assertEqual(result['answer_method'], 'generated')
        self.assertEqual(result['source_types'], ['database'])
        self.assertIn('Motion Sensor', result['answer'])
        catalog = json.loads(model.messages[0][1]['content'].split('\n', 1)[1])['catalog']
        self.assertIn(self.sid, catalog['schemas'])
        self.assertEqual(catalog['required_specialists'], ['database'])

    def test_ranking_repairs_an_invented_generic_category_filter(self):
        model = ScriptedModel([
            plan(('database', 'highest stocked item')),
            action('database_query', source_id=self.sid,
                   sql="SELECT name, stock FROM products WHERE category = 'item' ORDER BY stock DESC LIMIT 1"),
            action('database_query', source_id=self.sid,
                   sql='SELECT name, stock FROM products ORDER BY stock DESC LIMIT 1'),
            review(True, ['E1']),
        ])
        result = research_answer('Which item do we have the most of?', self.store,
            agent_client=model, chat_client=Chat('The Motion Sensor has the most stock, with 58 units.'), answer_mode='grounded')
        self.assertEqual(result['answer_method'], 'generated')
        self.assertNotIn('WHERE', result['sources'][0]['sql'])
        self.assertIn('Motion Sensor', result['answer'])

    def test_pronoun_followup_keeps_the_previously_named_brand_scope(self):
        with patch.object(source_connections, 'fetch_page', return_value={
            'url': 'https://trailapp.co/', 'resolved_url': 'https://trailapp.co/',
            'name': 'مسار — موقع العائلة', 'text': 'تنبيهات الوصول الى المنزل.',
            'fetched_at': '2026-10-24T12:00:00+00:00', 'truncated': False,
        }):
            site = self.store.add_web('https://trailapp.co/')
        model = ScriptedModel([plan(('web', 'home arrival alerts')),
            action('web_search', query='home arrival alerts'), review(True, ['E1'])])
        result = research_answer('Will it alert me when someone gets home?', self.store,
            agent_client=model, chat_history=[{'role': 'user', 'content': "What's Trail? What would I use it for?"}])
        self.assertEqual({s['source_id'] for s in result['sources']}, {site})
        self.assertTrue(any(s.get('retrieval_mode') == 'scoped_snapshot' for s in result['research_trace']))


class WriterClaimReviewTests(unittest.TestCase):
    def test_generated_absence_is_verified_without_inventing_product_limitations(self):
        from feature_grounding import supported_source_absence
        source = {"filename": "Trail", "content": "مشاركة موقع العائلة وتنبيهات الوصول."}
        self.assertTrue(supported_source_absence('The provided text does not contain information about video calls.', ['video calls'], [source]))
        self.assertFalse(supported_source_absence('The product cannot make video calls.', ['video calls'], [source]))
        self.assertFalse(supported_source_absence('The page does not mention video calls but the app supports them.', ['video calls'], [source]))
        updated = {**source, 'content': source['content'] + ' يدعم مكالمات الفيديو.'}
        self.assertFalse(supported_source_absence('The page does not mention video calls.', ['video calls'], [updated]))

    def test_unsupported_capability_is_blocked_across_languages(self):
        from rag_core import _supported_answer
        from feature_grounding import unsupported_features
        source = {"filename": "Trail", "content": "مشاركة موقع العائلة وتنبيهات الوصول والمغادرة."}
        claim = "Trail can be used for making video calls."
        self.assertFalse(_supported_answer(claim, [source], "Can I make video calls?", semantic_verified=True))
        self.assertEqual(unsupported_features("The supplied page does not mention video calls.", [source]), [])
        updated = {**source, "content": source["content"] + " يدعم مكالمات الفيديو."}
        self.assertEqual(unsupported_features(claim, [updated]), [])
        mixed = "Trail offers video calls. The page does not mention offline use."
        self.assertEqual(unsupported_features(mixed, [source]), ['video calls'])

    def test_shared_vocabulary_does_not_publish_an_unverified_added_feature(self):
        from rag_core import answer_from_sources, _supported_answer

        class ReviewedChat(Chat):
            def __init__(self, answer):
                super().__init__(answer)
                self.reviews = 0

            def complete_chat(self, messages):
                self.reviews += 1
                return {"choices": [{"message": {"content": '{"supported": false}'}}]}

        source = {"filename": "Acme", "source_type": "web", "content":
                  "The Acme app shares family locations on a map, provides arrival alerts, and records detailed trip history."}
        draft = source["content"] + " It also offers calendar synchronization."
        self.assertTrue(_supported_answer(draft, [source], "What does Acme do?"))
        client = ReviewedChat(draft)
        result = answer_from_sources("What does Acme do?", [source], client, "grounded")
        self.assertEqual(client.reviews, 2)
        self.assertEqual(result["status"], "generation_unavailable")
        self.assertNotIn("calendar synchronization", result["answer"])

    def test_semantic_review_never_overrides_wrong_quantities(self):
        from rag_core import _supported_answer
        source = {"filename": "policy", "content": "Hardware is covered by a 3-year warranty."}
        self.assertFalse(_supported_answer("Hardware is covered for 99 years.", [source],
                         "How long is the warranty?", semantic_verified=True))


if __name__ == '__main__':
    unittest.main()
