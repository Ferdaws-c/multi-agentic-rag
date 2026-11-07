"""Persistence regressions against isolated SQLite history databases."""
import json
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import chat_history as history


class ChatHistoryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.db = Path(temporary.name) / "history.db"
        patcher = patch.object(history, "HISTORY_DB", self.db)
        patcher.start()
        self.addCleanup(patcher.stop)

    def raw_message(self, session, sources, metadata, content="Saved answer"):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("""INSERT INTO chat_messages
                (session_id, role, content, sources, created_at, metadata)
                VALUES (?, 'assistant', ?, ?, '2026-01-01T10:00:00', ?)""",
                         (session, content, sources, metadata))

    def test_legacy_migration_preserves_chats_messages_settings_and_timestamps(self):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.executescript("""
                CREATE TABLE chat_sessions (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, model TEXT NOT NULL,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                    role TEXT NOT NULL, content TEXT NOT NULL, sources TEXT,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE);
                CREATE TABLE app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                INSERT INTO chat_sessions VALUES
                    ('old-chat', 'My saved research', 'old-model', '2025-01-01', '2025-01-02');
                INSERT INTO chat_messages (session_id, role, content, sources, created_at)
                    VALUES ('old-chat', 'user', 'My original question', NULL, '2025-01-01');
                INSERT INTO app_settings VALUES ('answer_mode', 'extractive');
            """)
        history.init_history_db()
        history.init_history_db()  # Startup reruns must remain idempotent.
        session = history.get_all_sessions()[0]
        self.assertEqual(session, {"id": "old-chat", "name": "My saved research", "model": "old-model",
                                   "created_at": "2025-01-01", "updated_at": "2025-01-02"})
        self.assertEqual(history.get_messages("old-chat")[0]["content"], "My original question")
        self.assertEqual(history.get_setting("answer_mode"), "extractive")
        with closing(sqlite3.connect(self.db)) as conn, conn:
            columns = [column[1] for column in conn.execute("PRAGMA table_info(chat_messages)")]
        self.assertEqual(columns.count("metadata"), 1)
        history.add_message("old-chat", "assistant", "New answer", metadata={"answer_method": "extractive"})
        self.assertEqual(history.get_messages("old-chat")[-1]["metadata"]["answer_method"], "extractive")

    def test_evidence_metadata_and_unicode_round_trip_in_message_order(self):
        history.init_history_db()
        session = history.create_session("qwen2.5-0.5b")
        question = "What does the warranty cover? — ضمان"
        sources = [{"filename": "policy.txt", "page": 3, "section": "Warranty", "excerpt": "Three years — repair or replace.", "score": 0.78}]
        metadata = {"status": "answered", "answer_method": "extractive", "model": "qwen2.5-0.5b",
                    "timings": {"retrieval": 0.12, "generation": 0.0, "total": 0.12}}
        history.add_message(session, "user", question)
        history.add_message(session, "assistant", "Three years — repair or replace.", sources=sources, metadata=metadata)
        messages = history.get_messages(session)
        self.assertEqual([item["role"] for item in messages], ["user", "assistant"])
        self.assertEqual(messages[0]["content"], question)
        self.assertEqual(messages[1]["sources"], sources)
        self.assertEqual(messages[1]["metadata"], metadata)
        history.rename_session(session, "  Warranty research  ")
        self.assertEqual(history.get_all_sessions()[0]["name"], "Warranty research")
        self.assertEqual(history.get_messages(session), messages)

    def test_malformed_saved_json_does_not_break_conversation_loading(self):
        history.init_history_db()
        session = history.create_session("model")
        self.raw_message(session, '{"filename":', '{"status":', content="A recoverable saved answer")
        message = history.get_messages(session)[0]
        self.assertEqual(message["content"], "A recoverable saved answer")
        self.assertEqual(message["sources"], [])
        self.assertEqual(message["metadata"], {})

    def test_wrong_json_types_and_invalid_source_entries_are_safely_filtered(self):
        history.init_history_db()
        session = history.create_session("model")
        for sources, metadata in (({"filename": "wrong-top-level.txt"}, []), (42, "string"), (None, None)):
            self.raw_message(session, json.dumps(sources), json.dumps(metadata))
        valid = {"filename": "kept.txt", "excerpt": "Original text"}
        self.raw_message(session, json.dumps([None, "bad", 7, {}, {"filename": 4}, valid]), '{}')
        messages = history.get_messages(session)
        for message in messages[:3]:
            self.assertEqual(message["sources"], [])
            self.assertEqual(message["metadata"], {})
        self.assertEqual(messages[-1]["sources"], [valid])

    def test_deleting_one_chat_cascades_only_its_messages_and_preserves_settings(self):
        history.init_history_db()
        removed = history.create_session("model-a")
        kept = history.create_session("model-b")
        history.add_message(removed, "user", "Remove this conversation")
        history.add_message(removed, "assistant", "An answer to remove")
        history.add_message(kept, "user", "Keep this conversation")
        history.set_setting("answer_mode", "extractive")
        history.delete_session(removed)
        self.assertFalse(history.session_exists(removed))
        self.assertEqual(history.get_messages(removed), [])
        self.assertTrue(history.session_exists(kept))
        self.assertEqual(history.get_messages(kept)[0]["content"], "Keep this conversation")
        self.assertEqual(history.get_setting("answer_mode"), "extractive")
        with closing(sqlite3.connect(self.db)) as conn, conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM chat_messages WHERE session_id=?", (removed,)).fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
