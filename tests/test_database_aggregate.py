"""Typed aggregates execute real, read-only SQLite queries over MCP."""
from contextlib import ExitStack
import hashlib
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

import rag_core
from source_connections import SourceStore, example_database, identifier
from space_mcp import build_server


class AggregateMCPTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.stack.enter_context(patch.object(rag_core, "DB_FILE", self.root / "unused-index.db"))
        self.store = SourceStore(self.root / "sources")
        self.source_id = self.store.add_database("products.sqlite", example_database())
        self.database = self.store.root / f"{self.source_id}.sqlite"
        self.original_hash = hashlib.sha256(self.database.read_bytes()).hexdigest()

    def assert_database_preserved(self):
        self.assertEqual(hashlib.sha256(self.database.read_bytes()).hexdigest(), self.original_hash)
        self.assertEqual(self.store.database_query(self.source_id, "SELECT COUNT(*) FROM products")["rows"], [[3]])

    async def test_mcp_discovery_and_filtered_count_return_actual_sql_receipt(self):
        async with Client(build_server(self.store)) as client:
            tools = (await client.list_tools()).tools
            tool = next(tool for tool in tools if tool.name == "database_aggregate")
            self.assertTrue(tool.annotations.read_only_hint)
            self.assertFalse(tool.annotations.destructive_hint)
            result = await client.call_tool("database_aggregate", {
                "source_id": self.source_id, "table": "products",
                "filters": [{"column": "stock", "operator": ">", "value": 30}],
            })
        self.assertFalse(result.is_error)
        receipt = result.structured_content
        self.assertEqual(receipt["rows"], [[2]])
        self.assertEqual(receipt["columns"], ["count"])
        self.assertEqual(receipt["sql"], 'SELECT COUNT(*) AS "count" FROM "products" WHERE "stock" > ?')
        self.assertEqual(receipt["parameters"], [30])
        self.assertEqual(receipt["source_id"], self.source_id)
        self.assertEqual(receipt["name"], "products.sqlite")
        self.assertTrue(receipt["queried_at"])
        self.assertFalse(receipt["truncated"])
        self.assertNotIn("sources", receipt)  # Workflow builds evidence from the actual row receipt.
        self.assert_database_preserved()

    async def test_count_sum_average_min_max_and_column_count(self):
        async with Client(build_server(self.store)) as client:
            for aggregate, column, expected in (("count", "", 3), ("count", "id", 3), ("sum", "stock", 119),
                                                 ("avg", "stock", 119 / 3), ("min", "stock", 24), ("max", "stock", 58)):
                with self.subTest(aggregate=aggregate, column=column):
                    result = await client.call_tool("database_aggregate", {
                        "source_id": self.source_id, "table": "products", "aggregate": aggregate, "column": column,
                    })
                    self.assertFalse(result.is_error)
                    self.assertEqual(result.structured_content["columns"], [aggregate])
                    self.assertEqual(result.structured_content["rows"], [[expected]])
        self.assert_database_preserved()

    async def test_filters_are_bound_and_combined_with_and(self):
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("database_aggregate", {
                "source_id": self.source_id, "table": "products", "aggregate": "sum", "column": "stock",
                "filters": [{"column": "stock", "operator": ">", "value": 30},
                            {"column": "category", "operator": "=", "value": "Accessories"}],
            })
            self.assertFalse(result.is_error)
            self.assertEqual(result.structured_content["rows"], [[95]])
            self.assertEqual(result.structured_content["parameters"], [30, "Accessories"])
            self.assertIn('WHERE "stock" > ? AND "category" = ?', result.structured_content["sql"])
            for operator, value, expected in (("!=", 24, 2), (">=", 37, 2), ("<", 37, 1), ("<=", 37, 2),
                                               ("IS", None, 0), ("IS NOT", None, 3)):
                with self.subTest(operator=operator):
                    result = await client.call_tool("database_aggregate", {
                        "source_id": self.source_id, "table": "products",
                        "filters": [{"column": "stock", "operator": operator, "value": value}],
                    })
                    self.assertFalse(result.is_error)
                    self.assertEqual(result.structured_content["rows"], [[expected]])
            like = await client.call_tool("database_aggregate", {
                "source_id": self.source_id, "table": "products",
                "filters": [{"column": "name", "operator": "LIKE", "value": "Smart%"}],
            })
            self.assertEqual(like.structured_content["rows"], [[2]])

    async def test_injection_in_filter_value_is_only_a_parameter(self):
        injection = "SmartHome Hub' OR 1=1; DROP TABLE products; --"
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("database_aggregate", {
                "source_id": self.source_id, "table": "products",
                "filters": [{"column": "name", "operator": "=", "value": injection}],
            })
        self.assertFalse(result.is_error)
        self.assertEqual(result.structured_content["rows"], [[0]])
        self.assertEqual(result.structured_content["parameters"], [injection])
        self.assertNotIn(injection, result.structured_content["sql"])
        self.assert_database_preserved()

    async def test_unknown_identifiers_unsupported_aggregates_and_disabled_sources_fail(self):
        invalid_arguments = [
            {"table": "products; DROP TABLE products"}, {"table": "sqlite_schema"},
            {"column": "stock) FROM products; DROP TABLE products; --"}, {"aggregate": "count(*) FROM products; --"},
            {"aggregate": "sum"}, {"aggregate": "avg", "column": "unknown"},
            {"filters": [{"column": "stock", "operator": "> OR 1=1", "value": 30}]},
            {"filters": [{"column": "missing", "operator": "=", "value": 1}]},
        ]
        async with Client(build_server(self.store)) as client:
            for invalid in invalid_arguments:
                with self.subTest(arguments=invalid):
                    result = await client.call_tool("database_aggregate", {
                        **{"source_id": self.source_id, "table": "products"}, **invalid,
                    })
                    self.assertTrue(result.is_error)
            self.store.set_enabled(self.source_id, False)
            disabled = await client.call_tool("database_aggregate", {"source_id": self.source_id, "table": "products"})
            self.assertTrue(disabled.is_error)
        self.assertEqual(hashlib.sha256(self.database.read_bytes()).hexdigest(), self.original_hash)

    async def test_typed_filter_shape_values_and_count_limits_are_enforced(self):
        invalid_filters = [
            [{"column": "stock", "operator": ">"}],
            [{"column": "stock", "operator": ">", "value": 30, "extra": "ignored?"}],
            [{"column": "stock", "operator": ">", "value": {"sql": "DROP TABLE products"}}],
            [{"column": "stock", "operator": ">", "value": [30]}],
            [{"column": "name", "operator": "=", "value": "x" * 1001}],
            [{"column": "stock", "operator": ">", "value": 2 ** 80}],
            [{"column": "stock", "operator": ">", "value": 0}] * 9,
        ]
        async with Client(build_server(self.store)) as client:
            for filters in invalid_filters:
                with self.subTest(filters=filters):
                    result = await client.call_tool("database_aggregate", {
                        "source_id": self.source_id, "table": "products", "filters": filters,
                    })
                    self.assertTrue(result.is_error)
        self.assert_database_preserved()

    async def test_nonfinite_python_values_are_rejected_before_sql_execution(self):
        # JSON has no NaN/Infinity values. The client serializes them to null,
        # so exercise the SDK's typed tool boundary before that transport step.
        server = build_server(self.store)
        for value in (float("nan"), float("inf"), float("-inf")):
            with self.subTest(value=value), self.assertRaises(ToolError):
                await server.call_tool("database_aggregate", {
                    "source_id": self.source_id, "table": "products",
                    "filters": [{"column": "stock", "operator": ">", "value": value}],
                })
        self.assert_database_preserved()

    async def test_schema_known_quote_characters_are_safely_escaped_as_identifiers(self):
        table = 'records"; DROP TABLE products; --'
        column = 'measure") FROM products; --'
        with closing(sqlite3.connect(":memory:")) as connection, connection:
            connection.execute("CREATE TABLE products (id INTEGER)")
            connection.execute("INSERT INTO products VALUES (1)")
            connection.execute(f"CREATE TABLE {identifier(table)} ({identifier(column)} INTEGER)")
            connection.execute(f"INSERT INTO {identifier(table)} VALUES (42)")
            connection.commit()
            source_id = self.store.add_database("odd-names.sqlite", connection.serialize())
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("database_aggregate", {
                "source_id": source_id, "table": table, "aggregate": "sum", "column": column,
            })
        self.assertFalse(result.is_error)
        self.assertEqual(result.structured_content["rows"], [[42]])
        self.assertEqual(self.store.database_query(source_id, "SELECT COUNT(*) FROM products")["rows"], [[1]])

    async def test_views_are_not_accepted_as_ordinary_aggregate_tables(self):
        with closing(sqlite3.connect(":memory:")) as connection, connection:
            connection.execute("CREATE TABLE products (id INTEGER)")
            connection.execute("CREATE VIEW product_view AS SELECT * FROM products")
            connection.commit()
            source_id = self.store.add_database("view.sqlite", connection.serialize())
        async with Client(build_server(self.store)) as client:
            result = await client.call_tool("database_aggregate", {"source_id": source_id, "table": "product_view"})
        self.assertTrue(result.is_error)

    def test_direct_store_api_validates_conditions_without_relying_on_mcp(self):
        for filters in ({}, ({} ,), [{"column": "stock", "operator": ">", "value": float("nan")}],
                        [{"column": "stock", "operator": ">", "value": 2 ** 80}],
                        [{"column": "stock", "operator": ">", "value": object()}],
                        [{"column": "stock", "operator": ">", "value": 0}] * 9):
            with self.subTest(filters=filters), self.assertRaises(ValueError):
                self.store.database_aggregate(self.source_id, "products", filters=filters)
        self.assert_database_preserved()


if __name__ == "__main__":
    unittest.main()
