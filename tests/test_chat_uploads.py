"""Attachment indexing preserves existing files and rolls back failed uploads."""
from contextlib import ExitStack
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import ingest
from chat_uploads import index_attachments


def upload(name, data):
    return SimpleNamespace(name=name, getvalue=lambda: data)


class ChatUploadTests(unittest.TestCase):
    def setUp(self):
        self.context = ExitStack()
        self.addCleanup(self.context.close)
        self.root = Path(self.context.enter_context(tempfile.TemporaryDirectory()))
        self.context.enter_context(patch.object(ingest, "DOCUMENTS_DIR", self.root))
        self.index = self.context.enter_context(patch.object(ingest, "run_ingestion", return_value={"status": "ok"}))
        self.client = Mock(return_value=object())

    def test_collision_keeps_original_and_indexes_new_filename(self):
        original = self.root / "report.txt"
        original.write_bytes(b"Existing user document")
        names = index_attachments([upload("report.txt", b"New attachment")], self.client)
        self.assertEqual(names, ["report_2.txt"])
        self.assertEqual(original.read_bytes(), b"Existing user document")
        self.assertEqual((self.root / names[0]).read_bytes(), b"New attachment")
        self.assertEqual(self.index.call_args.kwargs["target_file"], "report_2.txt")

    def test_failed_indexing_removes_new_file(self):
        self.index.return_value = {"status": "error", "message": "This scanned PDF needs OCR"}
        with self.assertRaisesRegex(ValueError, "OCR"):
            index_attachments([upload("scan.pdf", b"example")], self.client)
        self.assertFalse((self.root / "scan.pdf").exists())

    def test_identical_attachment_reuses_original_and_failure_preserves_it(self):
        original = self.root / "report.txt"
        original.write_bytes(b"Same data")
        self.index.return_value = {"status": "error", "message": "Model unavailable"}
        with self.assertRaises(ValueError):
            index_attachments([upload("report.txt", b"Same data")], self.client)
        self.assertEqual(original.read_bytes(), b"Same data")
        self.assertFalse((self.root / "report_2.txt").exists())

    def test_invalid_attachments_do_not_load_models_or_create_files(self):
        for item in [upload("run.exe", b"content"), upload("empty.txt", b"")]:
            with self.assertRaises(ValueError):
                index_attachments([item], self.client)
        self.client.assert_not_called()
        self.index.assert_not_called()

    def test_symlink_destination_is_rejected_without_following_it(self):
        target = self.root / "original.txt"
        target.write_bytes(b"Preserve this")
        (self.root / "link.txt").symlink_to(target)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            index_attachments([upload("link.txt", b"Replace")], self.client)
        self.assertEqual(target.read_bytes(), b"Preserve this")


if __name__ == "__main__":
    unittest.main()
