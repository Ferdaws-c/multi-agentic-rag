"""Natural SQL explanations preserve the distinction between results and filters."""
import unittest

from database_evidence import numeric_filters, writer_source_text
from rag_core import _supported_answer, answer_from_sources
from tests.test_rag_core import Chat


class DatabaseEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.source = {"source_type": "database", "filename": "inventory.sqlite", "content": "count = 2",
                       "sql": 'SELECT COUNT("stock") AS "count" FROM "products" WHERE "stock" > ?',
                       "parameters": [30]}
        self.question = "How many products have stock greater than 30?"

    def test_writer_can_explain_count_using_the_executed_query_receipt(self):
        answer = "There are 2 products with stock greater than 30."
        client = Chat(answer)
        result = answer_from_sources(self.question, [self.source], client)
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual(result["answer"], answer)
        self.assertIn('FROM "products"', client.messages[-1]["content"])
        self.assertIn("stock greater than 30", client.messages[-1]["content"])
        self.assertEqual(result["sources"][0]["content"], "count = 2")

    def test_filter_values_never_substitute_for_the_returned_count(self):
        for answer in ("There are 30 products with stock greater than 30.",
                       "There are 3 products with stock greater than 30.",
                       "There are 30 products; the query returned 2.",
                       "The count is 30, although the result shows 2 products with stock above 30.",
                       "There are 2 products with stock less than 30.",
                       "There are 2 products with stock at least 30.",
                       "There are 2 products with stock greater than 2."):
            with self.subTest(answer=answer):
                self.assertFalse(_supported_answer(answer, [self.source], self.question))

    def test_parameter_bindings_ignore_literals_and_keep_predicates_separate(self):
        source = {**self.source, "sql": "SELECT COUNT(*) FROM products WHERE name = '?' AND price_usd > ? AND stock >= ? -- ?",
                  "parameters": [10, 30]}
        self.assertEqual(numeric_filters(source), [("price_usd", ">", "10"), ("stock", ">=", "30")])
        self.assertIn("stock at least 30", writer_source_text(source))

    def test_literal_filters_work_and_complex_sql_is_not_inferred(self):
        self.assertEqual(numeric_filters({**self.source, "sql": 'SELECT COUNT(*) FROM products WHERE stock > 30', "parameters": []}),
                         [("stock", ">", "30")])
        self.assertEqual(numeric_filters({**self.source, "sql": 'SELECT COUNT(*) FROM products WHERE stock > ? OR stock = 0'}), [])
        source = {**self.source, "parameters": ["30"]}
        self.assertEqual(numeric_filters(source), [("stock", ">", "30")])
        self.assertTrue(_supported_answer("There are 2 products with stock above 30.", [source], self.question))

    def test_query_limits_do_not_become_result_values(self):
        source = {**self.source, "sql": self.source["sql"] + " LIMIT 50"}
        self.assertFalse(_supported_answer("There are 50 products with stock greater than 30.", [source], self.question))
        self.assertTrue(_supported_answer("There are 2 matching products.", [source], self.question))
        self.assertTrue(_supported_answer("The number of products with stock above 30 is 2.", [source], self.question))
        self.assertTrue(_supported_answer("The result shows 2 products where 'stock' exceeds 30.", [source], self.question))
        self.assertTrue(_supported_answer("There are 2 products with more than 30 in stock.", [source], self.question))
        self.assertTrue(_supported_answer("There are 2 products with over 30 units in stock.", [source], self.question))
        self.assertTrue(_supported_answer("There are 2 products with more than 30 items in stock.", [source], self.question))
        self.assertFalse(_supported_answer("There are 2 products with at least 30 in stock.", [source], self.question))
        self.assertFalse(_supported_answer("There are 30 products with more than 30 in stock.", [source], self.question))


if __name__ == "__main__":
    unittest.main()
