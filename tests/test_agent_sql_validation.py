"""Compile-only schema feedback checks; no native models or source files."""
import copy
import sqlite3
import unittest
from unittest.mock import patch

from agent_sql_validation import validate_query_schema


SCHEMA = {
    "name": "SYNTHETIC_example_products.sqlite",
    "tables": [
        {"table": "products", "columns": [{"name": "id", "type": "INTEGER"}, {"name": "stock", "type": "INTEGER"}, {"name": "category_id", "type": "INTEGER"}]},
        {"table": "categories", "columns": [{"name": "id", "type": "INTEGER"}, {"name": "name", "type": "TEXT"}]},
    ],
}


class QuerySchemaValidationTests(unittest.TestCase):
    def test_valid_filtered_count_and_bound_parameter(self):
        self.assertIsNone(validate_query_schema("SELECT COUNT(*) AS matching_products FROM products WHERE stock > ?", [30], SCHEMA))

    def test_overflowing_or_negative_literal_limits_are_rejected_before_execution(self):
        for literal in ("9223372036854775808", "1000000000000000000000000000000000000000", "-1", "(+9223372036854775808)"):
            with self.subTest(literal=literal), self.assertRaisesRegex(ValueError, "Omit LIMIT for aggregate"):
                validate_query_schema("SELECT COUNT(*) FROM products LIMIT " + literal, [], SCHEMA)

    def test_limit_100_subqueries_ctes_bindings_and_quoted_text_remain_valid(self):
        queries = [
            ("SELECT COUNT(*) FROM products LIMIT 100", []),
            ("SELECT id FROM products LIMIT 9223372036854775807", []),
            ("SELECT id FROM products LIMIT ?", [100]),
            ("SELECT id FROM products LIMIT (100)", []),
            ("SELECT id FROM products LIMIT 1 + 2", []),
            ("SELECT 'LIMIT 1000000000000000000000000000000' FROM products LIMIT 100", []),
            ("WITH selected AS (SELECT id FROM products LIMIT ?) SELECT id FROM selected LIMIT 100", [20]),
            ("SELECT id FROM (SELECT id FROM products LIMIT 100) LIMIT 10", []),
        ]
        for sql, parameters in queries:
            with self.subTest(sql=sql):
                self.assertIsNone(validate_query_schema(sql, parameters, SCHEMA))

    def test_database_filename_is_not_a_table(self):
        with self.assertRaisesRegex(ValueError, "no such table.*SYNTHETIC_example_products"):
            validate_query_schema('SELECT COUNT(*) FROM "SYNTHETIC_example_products.sqlite"', [], SCHEMA)

    def test_unknown_column_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "no such column.*inventory"):
            validate_query_schema("SELECT COUNT(*) FROM products WHERE inventory > 30", None, SCHEMA)

    def test_incorrect_parameter_count_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "bindings"):
            validate_query_schema("SELECT COUNT(*) FROM products WHERE stock > ?", [], SCHEMA)

    def test_cte_aliases_and_joins_compile(self):
        sql = """WITH available AS (
            SELECT category_id, COUNT(*) AS quantity FROM products WHERE stock > ? GROUP BY category_id
        ) SELECT c.name, a.quantity FROM available AS a JOIN categories AS c ON c.id = a.category_id"""
        self.assertIsNone(validate_query_schema(sql, [30], SCHEMA))

    def test_quoted_identifiers_and_malicious_type_text_are_only_names(self):
        schema = {"tables": [{"table": 'odd "table; --', "columns": [
            {"name": 'column "value', "type": "); ATTACH DATABASE '/private/user.db' AS secret; --"},
        ]}]}
        sql = 'SELECT "column ""value" FROM "odd ""table; --"'
        self.assertIsNone(validate_query_schema(sql, None, schema))

    def test_very_expensive_recursive_query_is_compiled_without_execution(self):
        sql = """WITH RECURSIVE enormous(x) AS (
            SELECT 1 UNION ALL SELECT x + 1 FROM enormous WHERE x < 1000000000000
        ) SELECT SUM(x) FROM enormous"""
        actual_connect = sqlite3.connect

        def guarded_connect(path):
            connection = actual_connect(path)
            # A regression that executes the trillion-row query is interrupted
            # immediately instead of hanging the test. Its EXPLAIN plan is tiny.
            connection.set_progress_handler(lambda: 1, 1000)
            return connection

        with patch("agent_sql_validation.sqlite3.connect", side_effect=guarded_connect):
            self.assertIsNone(validate_query_schema(sql, [], {"tables": []}))

    def test_only_memory_database_is_opened_and_connection_is_closed(self):
        actual_connect = sqlite3.connect
        connections = []

        def connect(path):
            self.assertEqual(path, ":memory:")
            connection = actual_connect(path)
            connections.append(connection)
            return connection

        with patch("agent_sql_validation.sqlite3.connect", side_effect=connect):
            validate_query_schema("SELECT id FROM products", [], SCHEMA)
        self.assertEqual(len(connections), 1)
        with self.assertRaisesRegex(sqlite3.ProgrammingError, "closed"):
            connections[0].execute("SELECT 1")

    def test_schema_bounds_and_non_select_input_are_rejected(self):
        too_many_tables = {"tables": [{"table": f"t{index}", "columns": [{"name": "x"}]} for index in range(31)]}
        with self.assertRaisesRegex(ValueError, "30 tables"):
            validate_query_schema("SELECT 1", [], too_many_tables)
        too_many_columns = copy.deepcopy(SCHEMA)
        too_many_columns["tables"][0]["columns"] = [{"name": f"c{index}"} for index in range(33)]
        with self.assertRaisesRegex(ValueError, "32 columns"):
            validate_query_schema("SELECT 1", [], too_many_columns)
        with self.assertRaisesRegex(ValueError, "SELECT or WITH"):
            validate_query_schema("DROP TABLE products", [], SCHEMA)


if __name__ == "__main__":
    unittest.main()
