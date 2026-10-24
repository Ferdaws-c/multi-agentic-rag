"""Behavior and boundary checks for the limited retrieval spike, not full RAG acceptance."""
from pathlib import Path
import tempfile
import unittest
from backend.retrieval_poc import CHUNK_CHARS, MAX_BYTES, passages, retrieve


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / "guide.txt").write_text("Heading\n\nFinal delivery is November 22, 2026.\n\nInternet is disabled.", encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_evidence_is_exact_passage_with_locator(self):
        evidence = retrieve(self.root, "final delivery")
        self.assertEqual(len(evidence), 1)
        self.assertEqual(evidence[0].snippet, "Final delivery is November 22, 2026.")
        self.assertTrue(evidence[0].locator.startswith("paragraph 2,"))
        self.assertEqual(evidence[0].title, "guide.txt")
        self.assertEqual(evidence[0].overlap_score, 1)

    def test_no_evidence_does_not_invent_answer(self):
        self.assertEqual(retrieve(self.root, "astronomy galaxies"), [])

    def test_ids_are_stable_and_content_versioned(self):
        first = retrieve(self.root, "final delivery")[0]
        self.assertEqual(first, retrieve(self.root, "final delivery")[0])
        (self.root / "guide.txt").write_text("Final delivery is changed.", encoding="utf-8")
        changed = retrieve(self.root, "final delivery")[0]
        self.assertEqual(first.source_id, changed.source_id)
        self.assertNotEqual(first.content_hash, changed.content_hash)
        self.assertNotEqual(first.evidence_id, changed.evidence_id)

    def test_empty_and_unbounded_questions_rejected(self):
        for query in (" ", "x" * 2001):
            with self.assertRaises(ValueError):
                retrieve(self.root, query)

    def test_result_limit_enforced(self):
        (self.root / "second.txt").write_text("Final delivery date.", encoding="utf-8")
        self.assertEqual(len(retrieve(self.root, "delivery", 1)), 1)
        with self.assertRaises(ValueError):
            retrieve(self.root, "delivery", 11)

    def test_non_txt_sources_not_read(self):
        (self.root / "private.pdf").write_bytes(b"\xff")
        self.assertEqual(len(retrieve(self.root, "delivery")), 1)

    def test_oversized_and_invalid_encoding_rejected(self):
        (self.root / "bad.txt").write_bytes(b"x" * (MAX_BYTES + 1))
        with self.assertRaises(ValueError):
            retrieve(self.root, "delivery")
        (self.root / "bad.txt").write_bytes(b"\xff")
        with self.assertRaises(ValueError):
            retrieve(self.root, "delivery")

    def test_long_paragraph_locator_preserves_offsets(self):
        chunks = list(passages("A" * (CHUNK_CHARS + 2)))
        self.assertEqual(len(chunks), 2)
        self.assertIn(f"characters {CHUNK_CHARS + 1}-{CHUNK_CHARS + 2}", chunks[1][0])
        self.assertEqual("".join(x[1] for x in chunks), "A" * (CHUNK_CHARS + 2))

    def test_symlink_outside_root_denied(self):
        with tempfile.TemporaryDirectory() as outside:
            target = Path(outside) / "secret.txt"
            target.write_text("Secret delivery.", encoding="utf-8")
            try:
                (self.root / "escape.txt").symlink_to(target)
            except OSError:
                self.skipTest("OS does not permit unprivileged symbolic links.")
            with self.assertRaises(ValueError):
                retrieve(self.root, "delivery")


if __name__ == "__main__":
    unittest.main()
