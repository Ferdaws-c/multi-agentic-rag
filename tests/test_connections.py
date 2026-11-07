"""Real SQLite, bounded web extraction and provenance; no live network calls."""
from pathlib import Path
import sqlite3
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import source_connections
from source_connections import SourceStore, example_database
import web_sources


def snapshot(text="SmartHome Hub stock is available from the online store. Shipping takes 4 days."):
    return {"url": "https://example.com/guide", "resolved_url": "https://example.com/guide", "name": "Hub guide",
            "text": text, "truncated": False, "fetched_at": "2026-10-22T12:00:00+00:00"}


class ConnectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.store = SourceStore(Path(self.temp.name) / "sources")
        self.sid = self.store.add_database("inventory.sqlite", example_database())

    def test_rows_schema_counts_and_parameters_keep_provenance(self):
        schema = self.store.database_schema(self.sid)
        self.assertEqual(schema["tables"][0]["table"], "products")
        count = self.store.search_databases("How many products are there?")["sources"]
        self.assertEqual(len(count), 1)
        self.assertIn("products_count = 3", count[0]["content"])
        self.assertIn("COUNT(*)", count[0]["sql"])
        result = self.store.search_databases("What is the stock of SmartHome Hub?")["sources"]
        self.assertIn("stock = 24", result[0]["content"])
        self.assertIn("?", result[0]["sql"])
        self.assertTrue(result[0]["parameters"])
        self.assertEqual(result[0]["source_type"], "database")
        self.assertTrue(result[0]["queried_at"])

    def test_read_only_guards_preserve_database_even_with_sql_tricks(self):
        for sql in ("DELETE FROM products", "DROP TABLE products", "ATTACH DATABASE '/tmp/x' AS x", "PRAGMA writable_schema=ON",
                    "SELECT load_extension('x')", "SELECT * FROM products; DELETE FROM products", "WITH x AS (SELECT 1) DELETE FROM products"):
            with self.subTest(sql=sql), self.assertRaises(ValueError):
                self.store.database_query(self.sid, sql)
        result = self.store.database_query(self.sid, "WITH x AS (SELECT * FROM products) SELECT COUNT(*) FROM x")
        self.assertEqual(result["rows"], [[3]])

    def test_result_limit_and_query_budget(self):
        result = self.store.database_query(self.sid, "SELECT * FROM products", limit=1)
        self.assertEqual(len(result["rows"]), 1)
        self.assertTrue(result["truncated"])
        started = time.monotonic()
        with self.assertRaisesRegex(ValueError, "interrupted"):
            self.store.database_query(self.sid, "WITH RECURSIVE x(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM x) SELECT count(*) FROM x")
        self.assertLess(time.monotonic() - started, 4)

    def test_disabled_sources_cannot_be_queried_and_removal_removes_only_copy(self):
        original = example_database()
        self.store.set_enabled(self.sid, False)
        self.assertEqual(self.store.search_databases("SmartHome Hub")["sources"], [])
        with self.assertRaisesRegex(ValueError, "enabled"):
            self.store.database_query(self.sid, "SELECT * FROM products")
        copy = self.store.root / f"{self.sid}.sqlite"
        self.assertTrue(copy.exists())
        self.store.remove(self.sid)
        self.assertFalse(copy.exists())
        self.assertTrue(original.startswith(b"SQLite format 3"))

    def test_invalid_database_addition_does_not_leave_files_or_catalog_entries(self):
        before = self.store.list()
        for data in (b"plain text", b"SQLite format 3\x00not a database"):
            with self.assertRaises((ValueError, sqlite3.Error)):
                self.store.add_database("bad.sqlite", data)
        self.assertEqual(self.store.list(), before)
        self.assertEqual(len(list(self.store.root.glob("*.sqlite"))), 1)

    def test_identifier_quoting_and_parameterization(self):
        result = self.store.database_query(self.sid, 'SELECT name FROM products WHERE name = ?', ["SmartHome Hub' OR 1=1 --"])
        self.assertEqual(result["rows"], [])
        self.assertEqual(self.store.search_databases("x' OR '1'='1")["sources"], [])

    def test_saved_web_search_has_link_and_date_and_never_fetches_while_answering(self):
        with patch.object(source_connections, "fetch_page", return_value=snapshot()) as fetch:
            wid = self.store.add_web("https://example.com/guide")
        result = self.store.search_web("How long does shipping take?")["sources"]
        self.assertIn("4 days", result[0]["content"])
        self.assertEqual(result[0]["url"], "https://example.com/guide")
        self.assertEqual(result[0]["fetched_at"], "2026-10-22T12:00:00+00:00")
        fetch.assert_called_once()
        self.store.set_enabled(wid, False)
        self.assertEqual(self.store.search_web("shipping")["sources"], [])

    def test_failed_refresh_preserves_snapshot_and_duplicate_url_updates_in_place(self):
        with patch.object(source_connections, "fetch_page", return_value=snapshot()):
            wid = self.store.add_web("https://example.com/guide")
        before = self.store.get(wid)
        with patch.object(source_connections, "fetch_page", side_effect=ValueError("Website unavailable")):
            with self.assertRaises(ValueError):
                self.store.refresh_web(wid)
        self.assertEqual(self.store.get(wid), before)
        self.store.set_enabled(wid, False)
        with patch.object(source_connections, "fetch_page", return_value=snapshot("New shipping policy: delivery takes 2 days.")):
            self.assertEqual(self.store.add_web("https://example.com/guide"), wid)
        self.assertEqual(len(self.store.list("web")), 1)
        self.assertFalse(self.store.get(wid)["enabled"])
        self.assertIn("2 days", self.store.get(wid)["content"])


class WebSafetyTests(unittest.TestCase):
    def test_reader_prefers_main_article_over_surrounding_page_furniture(self):
        parser = web_sources.PageText()
        parser.feed('<title>Guide</title><div>Unrelated promotional copy</div><main><article><h1>Shipping</h1><p>Shipping takes 4 days and includes tracking for every order.</p></article></main><div>More unrelated navigation</div>')
        title, body = parser.result()
        self.assertEqual(title, "Guide")
        self.assertIn("Shipping takes 4 days", body)
        self.assertNotIn("Unrelated", body)
        self.assertNotIn("unrelated navigation", body)

    def test_private_or_credential_urls_are_rejected(self):
        for url in ("http://example.com", "file:///etc/passwd", "https://localhost/", "https://127.0.0.1/", "https://[::1]/",
                    "https://10.0.0.2/", "https://169.254.169.254/", "https://user:secret@example.com/", "https://example.com:8000/"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                web_sources.public_url(url)
        self.assertEqual(web_sources.public_url("https://example.com/test#part"), "https://example.com/test")

    def test_private_dns_and_redirects_are_rejected(self):
        with patch.object(web_sources.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 443))]):
            with self.assertRaisesRegex(ValueError, "private"):
                web_sources.fetch_page("https://example.com/")
        response = Mock(status=302)
        response.getheader.side_effect = lambda name, default=None: "https://127.0.0.1/" if name == "Location" else default
        connection = Mock()
        connection.getresponse.return_value = response
        with patch.object(web_sources, "_public_addresses", return_value=["93.184.216.34"]), patch.object(web_sources, "_PinnedHTTPS", return_value=connection):
            with self.assertRaisesRegex(ValueError, "private"):
                web_sources.fetch_page("https://example.com/")
        connection.close.assert_called_once()

    def test_html_extraction_and_fetch_size_limits(self):
        body = b"<title>Hub help</title><nav>Ignore menu</nav><article><h1>Shipping</h1><p>Shipping takes 4 days and includes tracking.</p><script>do_evil()</script></article>"
        connection = Mock()
        response = Mock(status=200)
        response.getheader.side_effect = lambda name, default=None: "text/html; charset=utf-8" if name == "Content-Type" else default
        response.read.return_value = body
        connection.getresponse.return_value = response
        with patch.object(web_sources, "_public_addresses", return_value=["93.184.216.34"]), patch.object(web_sources, "_PinnedHTTPS", return_value=connection) as factory:
            result = web_sources.fetch_page("https://example.com/help")
            self.assertEqual(result["name"], "Hub help")
            self.assertIn("Shipping takes 4 days", result["text"])
            self.assertNotIn("do_evil", result["text"])
            self.assertNotIn("Ignore menu", result["text"])
            factory.assert_called_with("example.com", "93.184.216.34")
            response.read.return_value = b"x" * (web_sources.MAX_PAGE_BYTES + 1)
            with self.assertRaisesRegex(ValueError, "too large"):
                web_sources.fetch_page("https://example.com/help")


if __name__ == "__main__":
    unittest.main()
