"""Ingestion tests run entirely against temporary files and fake embeddings."""
from contextlib import ExitStack
import json
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import ingest


class FakeEmbeddingClient:
    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def generate_embeddings(self, texts):
        self.calls.append(texts)
        if self.fail:
            raise RuntimeError("The model is unavailable")
        return SimpleNamespace(data=[SimpleNamespace(index=i, embedding=[1.0, float(i + 1), 0.5]) for i in range(len(texts))])


class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.docs = self.root / "source_documents"
        self.docs.mkdir()
        self.db = self.root / "knowledge_base.db"
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(ingest, "DOCUMENTS_DIR", self.docs))
        self.stack.enter_context(patch.object(ingest, "DB_FILE", self.db))
        self.stack.enter_context(patch.object(ingest, "_clear_retrieval_cache"))

    def tearDown(self):
        self.stack.close()
        self.temp.cleanup()

    def seed(self, name="previous.txt", content="Previously indexed and still usable."):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            ingest.init_database(conn)
            ingest.insert_chunks(conn, [{"filename": name, "content": content, "embedding": [1.0, 0.5, 0.2]}])

    def rows(self):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            return conn.execute("SELECT filename, content, embedding FROM documents ORDER BY filename").fetchall()

    def test_failed_full_rebuild_preserves_existing_index(self):
        self.seed()
        original = self.rows()
        (self.docs / "new.txt").write_text("New document\n\nFacts\n\nA new fact to index.")
        result = ingest.run_ingestion(FakeEmbeddingClient(fail=True))
        self.assertEqual(result["status"], "error")
        self.assertEqual(self.rows(), original)

    def test_sql_write_failure_rolls_back_the_replacement(self):
        self.seed()
        before = self.rows()
        (self.docs / "new.txt").write_text("New manual\n\nA new fact.")
        def fail_after_first_insert(conn, chunks):
            conn.execute("INSERT INTO documents(filename,content,embedding) VALUES('partial.txt','Partial write','[1.0, 0.5]')")
            raise sqlite3.OperationalError("Simulated disk write failure")
        with patch.object(ingest, "_insert_chunks", side_effect=fail_after_first_insert):
            result = ingest.run_ingestion(FakeEmbeddingClient())
        self.assertEqual(result["status"], "error")
        self.assertIn("write failure", result["message"])
        self.assertEqual(self.rows(), before)

    def test_unreadable_document_prevents_partial_rebuild(self):
        self.seed()
        original = self.rows()
        (self.docs / "good.txt").write_text("Good document\n\nThis is readable text.")
        (self.docs / "empty.txt").write_text("   \n  ")
        client = FakeEmbeddingClient()
        result = ingest.run_ingestion(client)
        self.assertEqual(result["status"], "error")
        self.assertIn("no readable text", result["message"])
        self.assertEqual(client.calls, [])
        self.assertEqual(self.rows(), original)

    def test_successful_incremental_update_preserves_other_documents(self):
        self.seed("other.txt", "An unrelated document stays indexed.")
        self.seed("warranty.txt", "Old warranty text.")
        (self.docs / "warranty.txt").write_text("Product warranty\n\nHardware coverage\n\nThe warranty is three years.")
        result = ingest.run_ingestion(FakeEmbeddingClient(), target_file="warranty.txt")
        self.assertEqual(result["status"], "ok")
        rows = self.rows()
        self.assertTrue(any(name == "other.txt" and "unrelated" in body for name, body, _ in rows))
        self.assertFalse(any("Old warranty" in body for _, body, _ in rows))
        self.assertTrue(any("three years" in body for _, body, _ in rows))
        self.assertEqual(result["files"][0]["filename"], "warranty.txt")

    def test_legacy_schema_migration_keeps_existing_rows(self):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY AUTOINCREMENT, filename TEXT NOT NULL, content TEXT NOT NULL, embedding TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
            conn.execute("INSERT INTO documents(filename,content,embedding) VALUES('legacy.txt','Old content','[1, 0.5]')")
            conn.commit()
            ingest.init_database(conn)
            self.assertEqual(conn.execute("SELECT id, content FROM documents").fetchone(), (1, "Old content"))
            columns = {r[1] for r in conn.execute("PRAGMA table_info(documents)")}
            self.assertTrue({"page", "section", "chunk_index", "file_hash"} <= columns)

    def test_chunking_preserves_sections_and_bounds_long_paragraphs(self):
        long_body = " ".join(f"Sentence {i} contains important evidence about warranty conditions." for i in range(100))
        path = self.docs / "manual.txt"
        path.write_text("Device manual\n\nHardware Warranty\n\n" + long_body + "\n\nPower Supply\n\nThe adapter supplies 12V DC.")
        chunks = ingest.load_and_chunk_documents(self.docs)
        self.assertTrue(all(len(c["content"]) <= ingest.CHUNK_CHARS for c in chunks))
        self.assertTrue(any(c["section"] == "Hardware Warranty" for c in chunks))
        self.assertTrue(any(c["section"] == "Power Supply" and "12V DC" in c["content"] for c in chunks))
        joined = " ".join(c["content"] for c in chunks)
        for i in range(100):
            self.assertIn(f"Sentence {i} contains important evidence", joined)
        power_chunk = next(c for c in chunks if c["section"] == "Power Supply")
        self.assertNotIn("Hardware Warranty", power_chunk["content"])

    def test_headings_directly_above_paragraphs_become_section_metadata(self):
        (self.docs / "manual.txt").write_text(
            "Device manual\n\nHardware Warranty\nThe hardware warranty is three years.\n\n"
            "Power Supply\nThe adapter supplies 12V DC.")
        chunks = ingest.load_and_chunk_documents(self.docs)
        self.assertEqual([c["section"] for c in chunks], ["Hardware Warranty", "Power Supply"])
        self.assertIn("three years", chunks[0]["content"])
        self.assertNotIn("Power Supply", chunks[0]["content"])

    def test_pdf_retains_original_page_numbers_and_reports_empty_pages(self):
        (self.docs / "manual.pdf").write_bytes(b"mock PDF")
        reader = SimpleNamespace(is_encrypted=False, pages=[
            SimpleNamespace(extract_text=lambda: "Manual\n\nPage one describes setup."),
            SimpleNamespace(extract_text=lambda: ""),
            SimpleNamespace(extract_text=lambda: "Power\n\nPage three describes power.")])
        with patch("pypdf.PdfReader", return_value=reader):
            chunks, files, warnings = ingest._load_documents(self.docs)
        self.assertEqual({c["page"] for c in chunks}, {1, 3})
        self.assertIn("pages 2", warnings[0])
        self.assertEqual(files[0]["pages"], 3)

    def test_scanned_pdf_reports_ocr_requirement(self):
        path = self.docs / "scan.pdf"
        path.write_bytes(b"mock PDF")
        reader = SimpleNamespace(is_encrypted=False, pages=[SimpleNamespace(extract_text=lambda: "")])
        with patch("pypdf.PdfReader", return_value=reader):
            with self.assertRaisesRegex(ingest.DocumentReadError, "OCR"):
                ingest.read_pdf(path)

    def test_docx_preserves_paragraphs_and_table_values(self):
        from docx import Document
        document = Document()
        document.add_heading("Reference manual", 0)
        document.add_paragraph("Warranty coverage lasts three years.")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text = "Input"
        table.cell(0, 1).text = "12V DC"
        path = self.docs / "manual.docx"
        document.save(path)
        text = ingest.read_docx(path)
        self.assertIn("Reference manual", text)
        self.assertIn("Warranty coverage lasts three years.", text)
        self.assertIn("Input | 12V DC", text)

    def test_markdown_csv_and_json_keep_first_and_last_record_in_chunks(self):
        (self.docs / "guide.md").write_text("# Setup\n\nHold the green button to start the probe.")
        (self.docs / "inventory.csv").write_text('name,stock\n"Hub, Large",24\nSensor,58\n')
        (self.docs / "records.json").write_text('[{"name":"Rover","speed":7},{"name":"Probe","speed":12}]')
        chunks = ingest.load_and_chunk_documents(self.docs)
        csv_text = " ".join(chunk["content"] for chunk in chunks if chunk["filename"] == "inventory.csv")
        self.assertIn("name = Hub, Large; stock = 24", csv_text)
        self.assertIn("name = Sensor; stock = 58", csv_text)
        json_text = " ".join(chunk["content"] for chunk in chunks if chunk["filename"] == "records.json")
        self.assertIn('"Rover"', json_text)
        self.assertIn('"Probe"', json_text)
        self.assertTrue(any("green button" in chunk["content"] for chunk in chunks))

    def test_invalid_structured_documents_report_actionable_errors(self):
        bad_csv = self.docs / "bad.csv"
        bad_csv.write_text("name,stock\nHub,24,extra")
        with self.assertRaisesRegex(ingest.DocumentReadError, "number of columns"):
            ingest.read_document(bad_csv)
        bad_json = self.docs / "bad.json"
        bad_json.write_text("{broken json")
        with self.assertRaisesRegex(ingest.DocumentReadError, "formatting"):
            ingest.read_document(bad_json)

    def test_embedding_indices_are_respected(self):
        client = SimpleNamespace(generate_embeddings=lambda texts: SimpleNamespace(data=[
            SimpleNamespace(index=1, embedding=[2.0, 0.5]),
            SimpleNamespace(index=0, embedding=[1.0, 0.5])]))
        chunks = [{"content": "first"}, {"content": "second"}]
        ingest.generate_embeddings(chunks, client)
        self.assertEqual(chunks[0]["embedding"], [1.0, 0.5])
        self.assertEqual(chunks[1]["embedding"], [2.0, 0.5])

    def test_invalid_embeddings_do_not_replace_existing_index(self):
        self.seed()
        before = self.rows()
        (self.docs / "new.txt").write_text("Title\n\nA useful paragraph.")
        client = SimpleNamespace(generate_embeddings=lambda texts: SimpleNamespace(data=[SimpleNamespace(index=0, embedding=[float("nan"), 1])]))
        result = ingest.run_ingestion(client)
        self.assertEqual(result["status"], "error")
        self.assertEqual(self.rows(), before)

    def test_library_detects_changed_and_missing_sources(self):
        path = self.docs / "manual.txt"
        path.write_text("Manual\n\nThis is the original content.")
        result = ingest.run_ingestion(FakeEmbeddingClient())
        self.assertEqual(result["status"], "ok")
        self.assertEqual(ingest.get_library_status()[0]["status"], "indexed")
        path.write_text("Manual\n\nThis is changed content.")
        self.assertEqual(ingest.get_library_status()[0]["status"], "changed")
        path.unlink()
        self.assertEqual(ingest.get_library_status()[0]["status"], "missing")

    def test_invalid_target_cannot_read_outside_source_directory(self):
        result = ingest.run_ingestion(FakeEmbeddingClient(), target_file="../private.txt")
        self.assertEqual(result["status"], "error")
        self.assertIn("without folders", result["message"])

    def test_nested_runtime_activity_is_balanced_after_success_and_failure(self):
        from sdk_utils import MemoryMonitor
        (self.docs / "manual.txt").write_text("Manual\n\nUseful source content.")
        with patch.object(MemoryMonitor, "_busy_count", 0), patch.object(MemoryMonitor, "is_busy", False):
            MemoryMonitor.set_busy(True)  # The UI owns this outer activity reference.
            try:
                for client in (FakeEmbeddingClient(), FakeEmbeddingClient(fail=True)):
                    ingest.run_ingestion(client)
                    self.assertEqual(MemoryMonitor._busy_count, 1)
                    self.assertTrue(MemoryMonitor.is_busy)
            finally:
                MemoryMonitor.set_busy(False)
            self.assertEqual(MemoryMonitor._busy_count, 0)
            self.assertFalse(MemoryMonitor.is_busy)

    def test_symlink_source_is_rejected_without_reading_the_target(self):
        outside = self.root / "outside.txt"
        outside.write_text("Private text outside the library.")
        (self.docs / "linked.txt").symlink_to(outside)
        client = FakeEmbeddingClient()
        with patch.object(ingest, "document_hash", wraps=ingest.document_hash) as hasher:
            result = ingest.run_ingestion(client)
        self.assertEqual(result["status"], "error")
        self.assertIn("symbolic links", result["message"])
        self.assertEqual(client.calls, [])
        hasher.assert_not_called()

    def test_library_does_not_hash_symlink_targets(self):
        outside = self.root / "outside.txt"
        outside.write_text("Private text outside the library.")
        (self.docs / "linked.txt").symlink_to(outside)
        self.seed("linked.txt", "An earlier local source that was replaced by a link.")
        with patch.object(ingest, "document_hash", wraps=ingest.document_hash) as hasher:
            status = ingest.get_library_status()
        self.assertEqual(status[0]["status"], "missing")
        self.assertEqual(status[0]["size_bytes"], 0)
        hasher.assert_not_called()

    def test_file_change_during_embedding_preserves_old_index(self):
        self.seed()
        before = self.rows()
        path = self.docs / "manual.txt"
        path.write_text("Manual\n\nOriginal source text.")
        def modify_during_embedding(texts):
            path.write_text("Manual\n\nA different source text.")
            return SimpleNamespace(data=[SimpleNamespace(index=i, embedding=[1.0, 0.5]) for i in range(len(texts))])
        client = SimpleNamespace(generate_embeddings=modify_during_embedding)
        result = ingest.run_ingestion(client)
        self.assertEqual(result["status"], "error")
        self.assertIn("changed while indexing", result["message"])
        self.assertEqual(self.rows(), before)


if __name__ == "__main__":
    unittest.main()
