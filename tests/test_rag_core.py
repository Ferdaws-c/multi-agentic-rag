"""Regression tests for grounded retrieval using a temporary local index."""
import json
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import rag_core as rag


class Embeddings:
    def __init__(self):
        self.calls = []

    def generate_embeddings(self, inputs):
        self.calls.extend(inputs)
        return SimpleNamespace(data=[SimpleNamespace(embedding=[1.0, 0.0])])


class Chat:
    def __init__(self, answer):
        self.answer = answer
        self.settings = SimpleNamespace(temperature=1.0, max_tokens=None, random_seed=None)
        self.messages = []

    def complete_streaming_chat(self, messages):
        self.messages.extend(messages)
        for part in (self.answer[:3], self.answer[3:]):
            yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=part))])


class GroundingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "knowledge.db"
        self.patch = patch.object(rag, "DB_FILE", self.db)
        self.patch.start()
        self.embedding = Embeddings()
        self.write_rows([
            ("warranty.txt", "Hardware warranty\nAll SmartHome Hub hardware units are covered by a 3-year limited hardware warranty from the original date of purchase.\nAccessories warranty\nAccessories included in the box are covered by a 90-day warranty.", None, None),
            ("specifications.txt", "Power Supply\nThe hub uses a 12V DC, 2A power adapter. There is no built-in battery. The device does not support Power over Ethernet (PoE).", 4, "Power Supply"),
            ("faq.txt", "Device limits\nThe SmartHome Hub supports up to 128 simultaneously connected smart devices.", None, "Device limits"),
        ])

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def write_rows(self, rows):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("DROP TABLE IF EXISTS documents")
            conn.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY, filename TEXT, content TEXT, embedding TEXT, page INTEGER, section TEXT)")
            conn.executemany("INSERT INTO documents(filename,content,embedding,page,section) VALUES (?,?,?,?,?)", [(name, content, json.dumps([1.0, 0.0]), page, section) for name, content, page, section in rows])

    def test_index_connection_closes_before_returning_rows(self):
        connections = []
        real_connect = sqlite3.connect

        def connect(*args, **kwargs):
            connection = real_connect(*args, **kwargs)
            connections.append(connection)
            return connection

        with patch.object(rag.sqlite3, "connect", side_effect=connect):
            rows = rag._read_rows()
        self.assertEqual(len(rows), 3)
        self.assertEqual(len(connections), 1)
        with self.assertRaises(sqlite3.ProgrammingError):
            connections[0].execute("SELECT 1")

    def test_index_connection_closes_on_invalid_schema(self):
        with closing(sqlite3.connect(self.db)) as connection, connection:
            connection.execute("DROP TABLE documents")
            connection.execute("CREATE TABLE documents (filename TEXT)")
        connection = sqlite3.connect(self.db)
        with patch.object(rag.sqlite3, "connect", return_value=connection):
            self.assertEqual(rag._read_rows(), [])
        with self.assertRaises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")

    def test_wrong_warranty_quantity_falls_back_to_exact_evidence(self):
        shown = []
        result = rag.answer_query("How long is the hardware warranty?", self.embedding, Chat("6 years"), stream_callback=shown.append)
        self.assertEqual(result["status"], "generation_unavailable")
        self.assertEqual(result["answer_method"], "none")
        self.assertIn("3-year", " ".join(s["content"] for s in result["sources"]))
        self.assertNotIn("6 years", " ".join(shown))
        self.assertEqual(shown, [result["answer"]])
        self.assertNotEqual(result["sources"][0]["excerpt"], result["answer"])

    def test_valid_generation_and_sdk_token_settings(self):
        chat = Chat("The hardware warranty is 3 years.")
        result = rag.answer_query("How long is the hardware warranty?", self.embedding, chat)
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual(chat.settings.temperature, 0)
        self.assertEqual(chat.settings.max_tokens, 220)
        self.assertIn("3-year", chat.messages[-1]["content"])
        self.assertTrue(all(value >= 0 for value in result["timings"].values()))

    def test_quote_all_preserves_every_approved_passage_and_late_source_kind(self):
        sources = [{"evidence_id": f"E{i + 1}", "filename": f"manual-{i + 1}.txt", "source_type": "document",
                    "content": f"Approved document passage {i + 1}."} for i in range(6)]
        sources += [{"evidence_id": "E7", "filename": "Inventory", "source_type": "database", "content": "product_count = 8"},
                    {"evidence_id": "E8", "filename": "Shipping", "source_type": "web", "content": "Delivery takes 5 days."}]
        result = rag.answer_from_sources("Summarize the approved document, inventory and delivery facts.",
                                         sources, answer_mode="extractive", quote_all=True)
        self.assertEqual(result["answer_method"], "extractive")
        self.assertEqual(result["sources"], sources)
        for source in sources:
            self.assertIn(source["content"], result["answer"])
        self.assertIn("**[8] Shipping**", result["answer"])
        self.assertEqual({source["source_type"] for source in result["sources"]}, {"document", "database", "web"})

    def test_ai_overview_uses_writer_instead_of_returning_source_text(self):
        self.write_rows([("guide.txt", "Charge the probe before launch. Inspect the rover after landing.", 1, "Mission guide")])
        client = Chat("Charge the probe before launch and inspect the rover after landing.")
        result = rag.answer_query("Summarize guide.txt", self.embedding, client)
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual(result["answer"], client.answer)
        self.assertTrue(client.messages)
        self.assertFalse(result["answer"].startswith(">"))
        self.assertEqual(self.embedding.calls, [])

    def test_ai_mode_with_no_writer_does_not_publish_source_as_answer(self):
        sources = [{"filename": "guide.txt", "content": "Original source passage with a 3-year hardware warranty."}]
        result = rag.answer_from_sources("Explain the hardware warranty.", sources, quote_all=True)
        self.assertEqual(result["status"], "generation_unavailable")
        self.assertEqual(result["answer_method"], "none")
        self.assertEqual(result["sources"], sources)
        self.assertNotIn(sources[0]["content"], result["answer"])

    def test_duration_answer_must_cover_each_requested_subject(self):
        sources = [
            {"id": "one", "filename": "policy.txt", "section": "Hardware warranty", "content": "Hardware warranty lasts 3 years."},
            {"id": "two", "filename": "policy.txt", "section": "Accessories warranty", "content": "Accessories warranty lasts 90 days."},
        ]
        question = "What are the warranty durations for hardware and accessories?"
        self.assertFalse(rag._supported_answer("Hardware warranty lasts 3 years.", sources, question))
        self.assertTrue(rag._supported_answer("Hardware warranty lasts 3 years. Accessories warranty lasts 90 days.", sources, question))

    def test_generation_error_quote_all_fallback_keeps_all_approved_evidence(self):
        class UnavailableChat(Chat):
            def complete_streaming_chat(self, messages):
                raise RuntimeError("Local model unavailable")

        sources = [{"evidence_id": f"E{i + 1}", "filename": f"manual-{i + 1}.txt", "source_type": "document",
                    "content": f"Approved document passage {i + 1}."} for i in range(6)]
        sources += [{"evidence_id": "E7", "filename": "Inventory", "source_type": "database", "content": "product_count = 8"},
                    {"evidence_id": "E8", "filename": "Shipping", "source_type": "web", "content": "Delivery takes 5 days."}]
        result = rag.answer_from_sources("Summarize the approved document, inventory and delivery facts.",
                                         sources, UnavailableChat(""), answer_mode="grounded", quote_all=True)
        self.assertEqual(result["answer_method"], "none")
        self.assertEqual(result["sources"], sources)
        self.assertIn("Generation unavailable", result["generation_note"])
        for source in sources:
            self.assertNotIn(source["content"], result["answer"])
        self.assertNotIn("**[8] Shipping**", result["answer"])

    def test_wrong_unit_is_not_accepted_just_because_number_occurs(self):
        result = rag.answer_query("What power adapter does the hub use?", self.embedding, Chat("The adapter uses 12A."))
        self.assertEqual(result["answer_method"], "none")
        self.assertIn("12V DC, 2A", " ".join(s["content"] for s in result["sources"]))

    def test_arabic_paraphrase_with_articles_and_diacritics_remains_generated(self):
        sources = [{"filename": "Family map", "content":
                    "مميزات مصممة للعائلة العربية، بخصوصية وأمان كاملين. مشاركة موقع آمنة على الخريطة. "
                    "تنبيهات الوصول والمغادرة وسجل الرحلات."}]
        summary = "مشاركة الموقع على الخريطة للعائلة العربية. ومن مميزاته تنبيهات الوصول والمغادرة وسجل الرحلات، مع خصوصية وأمان كاملين."
        result = rag.answer_from_sources("ما أبرز مميزات التطبيق؟", sources, Chat(summary), quote_all=True)
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual(result["answer"], summary)
        self.assertNotIn(">", result["answer"])

    def test_short_writer_stops_after_complete_sentences_and_closes_stream(self):
        sources = [{"filename": "Policy", "content": "Hardware warranty lasts 3 years. Delivery takes 4 days."}]
        closed = []

        class ContinuingChat(Chat):
            def complete_streaming_chat(self, messages):
                try:
                    yield SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=
                        "Hardware warranty lasts 3 years. Delivery takes 4 days. "))])
                    raise AssertionError("Unrequested continuation should not be consumed")
                finally:
                    closed.append(True)

        result = rag.answer_from_sources("What are the warranty and delivery times?", sources, ContinuingChat(""))
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual(result["answer"], sources[0]["content"])
        self.assertEqual(closed, [True])

    def test_failed_draft_is_regenerated_without_relaxing_numeric_checks(self):
        class RetryingChat(Chat):
            def __init__(self):
                super().__init__("")
                self.outputs = iter(["Hardware warranty lasts 99 years.", "Hardware warranty lasts 3 years."])

            def complete_streaming_chat(self, messages):
                self.answer = next(self.outputs)
                yield from super().complete_streaming_chat(messages)

        sources = [{"filename": "Policy", "content": "Hardware warranty lasts 3 years."}]
        shown = []
        result = rag.answer_from_sources("How long is the hardware warranty?", sources, RetryingChat(), stream_callback=shown.append)
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(shown, ["Hardware warranty lasts 3 years."])

    def test_short_paragraph_keeps_decimals_and_explicit_lists(self):
        text = "The rating is 4.9 stars. Delivery takes 4 days. Marketing commentary."
        self.assertEqual(rag._concise_answer(text, "What is the rating and delivery time?"),
                         "The rating is 4.9 stars. Delivery takes 4 days.")
        for question in ("List every feature", "اشرح بالتفصيل", "Use all three source types"):
            self.assertEqual(rag._concise_answer(text, question), text)

    def test_arabic_grounding_rejects_invented_features_polarity_and_script_drift(self):
        sources = [{"filename": "Policy", "content": "التطبيق لا يدعم المكالمات الصوتية. مشاركة موقع آمنة للعائلة على الخريطة."}]
        for answer in ("التطبيق يدعم المكالمات الصوتية.",
                       "يوفر مكالمات فيديو طبية وتشخيص الامراض ووصفات الادوية.",
                       "مشاركة موقع آمنة للعائلة على الخريطة. 应用程序可以执行付款"):
            with self.subTest(answer=answer):
                self.assertFalse(rag._supported_answer(answer, sources, "ما مميزات التطبيق؟"))

    def test_summary_cites_retrieved_url_without_copying_page_boilerplate(self):
        sources = [{"filename": "Delivery", "source_type": "web", "url": "https://delivery.example/",
                    "content": "Download the app!\n\nStandard shipping takes 4 days. Every order includes tracking.\n\nSign up now!"}]
        summary = "Standard shipping takes 4 days. Every order includes tracking."
        result = rag.answer_from_sources("Explain shipping and cite the source.", sources, Chat(summary), quote_all=True)
        self.assertEqual(result["answer_method"], "generated")
        self.assertEqual(result["answer"], summary + "\n\n[Source 1](<https://delivery.example/>)")
        self.assertNotIn("Download", result["answer"])
        self.assertEqual(result["sources"], sources)

    def test_generated_negation_cannot_reverse_a_document_fact(self):
        result = rag.answer_query("Does the hub support Power over Ethernet (PoE)?", self.embedding, Chat("Yes, the hub supports Power over Ethernet (PoE)."))
        self.assertEqual(result["answer_method"], "none")
        self.assertIn("does not support", " ".join(s["content"] for s in result["sources"]))

    def test_bare_yes_no_uses_exact_evidence_instead_of_unsupported_polarity(self):
        for output in ("Yes", "No"):
            with self.subTest(output=output):
                result = rag.answer_query("Does the hub support Power over Ethernet (PoE)?", self.embedding, Chat(output))
                self.assertEqual(result["answer_method"], "none")
                self.assertIn("does not support", " ".join(s["content"] for s in result["sources"]))

    def test_generated_negative_cannot_reverse_a_positive_fact(self):
        result = rag.answer_query("How many devices can the hub support?", self.embedding, Chat("The hub does not support 128 devices."))
        self.assertEqual(result["answer_method"], "none")
        self.assertIn("supports up to 128", " ".join(s["content"] for s in result["sources"]))

    def test_named_file_overview_stays_within_that_file(self):
        result = rag.answer_query("What information is in warranty.txt?", self.embedding, None, answer_mode="extractive")
        self.assertEqual(result["status"], "answered")
        self.assertTrue(all(p["filename"] == "warranty.txt" for p in result["sources"]))
        missing = rag.answer_query("Summarize missing.pdf", self.embedding, None, answer_mode="extractive")
        self.assertEqual(missing["status"], "insufficient_evidence")

    def test_wifi_band_question_requires_frequencies_not_just_standard(self):
        self.write_rows([("wireless.txt", "The hub supports dual-band Wi-Fi (802.11 a/b/g/n/ac) on both 2.4GHz and 5GHz bands.", None, "Wireless Connectivity")])
        result = rag.answer_query("Which Wi-Fi bands does the hub support?", self.embedding,
                                  Chat("The hub supports dual-band Wi-Fi (802.11a/b/g/n/ac)."))
        self.assertEqual(result["answer_method"], "none")
        self.assertIn("2.4GHz", " ".join(s["content"] for s in result["sources"]))
        self.assertIn("5GHz", " ".join(s["content"] for s in result["sources"]))

    def test_complete_wifi_frequency_answer_can_remain_generated(self):
        self.write_rows([("wireless.txt", "The hub supports dual-band Wi-Fi on both 2.4GHz and 5GHz bands.", None, "Wireless Connectivity")])
        result = rag.answer_query("Which Wi-Fi bands does the hub support?", self.embedding,
                                  Chat("The hub supports 2.4GHz and 5GHz Wi-Fi bands."))
        self.assertEqual(result["answer_method"], "generated")

    def test_adapter_quantity_completeness_uses_source_values_generically(self):
        self.write_rows([("adapter.txt", "The power adapter is rated for 18V DC and 3A.", None, "Power Adapter")])
        result = rag.answer_query("What power adapter does the hub use?", self.embedding,
                                  Chat("The power adapter uses 18V DC."))
        self.assertEqual(result["answer_method"], "none")
        self.assertIn("18V", " ".join(s["content"] for s in result["sources"]))
        self.assertIn("3A", " ".join(s["content"] for s in result["sources"]))

    def test_non_quantity_battery_question_does_not_require_adapter_numbers(self):
        result = rag.answer_query("Does the hub have a built-in battery?", self.embedding,
                                  Chat("There is no built-in battery."))
        self.assertEqual(result["answer_method"], "generated")
        self.assertNotIn("12V", result["answer"])

    def test_social_chat_gets_document_help_without_retrieval_or_generation(self):
        for question in ("you love me?", "Do you love me?", "u love me", "hi", "hello", "thanks", "how are you?"):
            with self.subTest(question=question):
                chat = Chat("Yes")
                result = rag.answer_query(question, self.embedding, chat)
                self.assertEqual(result["status"], "assistant_help")
                self.assertEqual(result["answer_method"], "direct")
                self.assertIn("document", result["answer"])
                self.assertEqual(result["sources"], [])
                self.assertEqual(chat.messages, [])
        self.assertEqual(self.embedding.calls, [])

    def test_empty_questions_remain_insufficient_without_model_calls(self):
        for question in ("?", "", "   "):
            with self.subTest(question=question):
                result = rag.answer_query(question, self.embedding, Chat("Yes"))
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertEqual(result["sources"], [])
        self.assertEqual(self.embedding.calls, [])

    def test_screenshot_typo_and_natural_singular_overview_ask_for_document_choice(self):
        for question in ("whats the documdent about", "what's the document about?",
                         "What is this document about?", "What is in the doc?",
                         "Explain what this document is about."):
            with self.subTest(question=question):
                result = rag.answer_query(question, self.embedding, Chat("unrelated"))
                self.assertEqual(result["status"], "clarification_needed")
                self.assertEqual(set(result["suggested_documents"]), {"warranty.txt", "specifications.txt", "faq.txt"})
                self.assertEqual(result["sources"], [])
                self.assertIn("Which document", result["answer"])
        self.assertEqual(self.embedding.calls, [])

    def test_single_file_overview_has_representative_sections_without_model_calls(self):
        self.write_rows([
            ("mission.txt", "Charge the probe before launch.", 1, "Launch preparation"),
            ("mission.txt", "Inspect the rover after landing.", 2, "Landing checklist"),
        ])
        chat = Chat("hallucinated")
        result = rag.answer_query("whats the documdent about", self.embedding, chat, answer_mode="extractive")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["answer_kind"], "overview")
        self.assertEqual(result["answer_method"], "extractive")
        self.assertIn("Charge the probe", result["answer"])
        self.assertIn("Inspect the rover", result["answer"])
        self.assertEqual([s["page"] for s in result["sources"]], [1, 2])
        self.assertEqual(self.embedding.calls, [])
        self.assertEqual(chat.messages, [])

    def test_selected_document_scope_overview_never_borrows_another_file(self):
        result = rag.answer_query("What is the document about?", self.embedding, None,
                                  document_filter=["specifications.txt"], answer_mode="extractive")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["overview_documents"], ["specifications.txt"])
        self.assertIn("12V", result["answer"])
        self.assertNotIn("90-day", result["answer"])
        self.assertTrue(all(s["filename"] == "specifications.txt" for s in result["sources"]))
        self.assertEqual(self.embedding.calls, [])

    def test_document_stem_can_resolve_a_natural_overview(self):
        for question in ("Summarize the warranty", "What is the faq about?"):
            with self.subTest(question=question):
                result = rag.answer_query(question, self.embedding, None, answer_mode="extractive")
                self.assertEqual(result["status"], "answered")
                expected = "warranty.txt" if "warranty" in question else "faq.txt"
                self.assertEqual(result["overview_documents"], [expected])

    def test_library_overview_balances_files_without_retrieval_or_generation(self):
        chat = Chat("wrong")
        for question in ("What are all my documents about?", "Summarize my files",
                         "What do these documents cover?"):
            with self.subTest(question=question):
                result = rag.answer_query(question, self.embedding, chat, answer_mode="extractive")
                self.assertEqual(result["status"], "answered")
                self.assertEqual(set(result["overview_documents"]), {"warranty.txt", "specifications.txt", "faq.txt"})
                self.assertIn("3-year", result["answer"])
                self.assertIn("12V", result["answer"])
                self.assertIn("128", result["answer"])
        self.assertEqual(self.embedding.calls, [])
        self.assertEqual(chat.messages, [])

    def test_document_overview_uses_only_one_unambiguous_recent_cited_file(self):
        history = [{"role": "assistant", "content": "Unsupported 900-year claim",
                    "sources": [{"filename": "specifications.txt"}]}]
        result = rag.answer_query("What's this document about?", None, None, chat_history=history, answer_mode="extractive")
        self.assertEqual(result["overview_documents"], ["specifications.txt"])
        self.assertNotIn("900", result["answer"])
        ambiguous = [{"role": "assistant", "sources": [{"filename": "warranty.txt"}, {"filename": "faq.txt"}]}]
        result = rag.answer_query("What's this document about?", None, None, chat_history=ambiguous)
        self.assertEqual(result["status"], "clarification_needed")

    def test_summary_syntax_does_not_bypass_missing_fact_relevance(self):
        for question in ("Summarize the history of Mars", "What does the document say about Bitcoin?"):
            with self.subTest(question=question):
                chat = Chat("made up")
                result = rag.answer_query(question, self.embedding, chat)
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertEqual(result["sources"], [])
                self.assertEqual(chat.messages, [])

    def test_missing_or_excluded_named_overview_file_is_not_replaced_by_another_file(self):
        missing = rag.answer_query("Summarize missing.pdf", None, None)
        self.assertEqual(missing["status"], "insufficient_evidence")
        self.assertEqual(missing["sources"], [])
        excluded = rag.answer_query("Summarize warranty.txt", None, None,
                                    document_filter=["specifications.txt"])
        self.assertEqual(excluded["status"], "insufficient_evidence")
        self.assertEqual(excluded["sources"], [])

    def test_intent_normalization_preserves_an_explicit_doc_filename(self):
        self.write_rows([
            ("doc.txt", "The mission launches from the coastal station.", 1, "Launch site"),
            ("docs.pdf", "The lander carries a temperature sensor.", 3, "Scientific payload"),
            ("other.txt", "The museum closes every Tuesday.", 2, "Opening hours"),
        ])
        for filename, expected in (("doc.txt", "coastal station"), ("docs.pdf", "temperature sensor")):
            with self.subTest(filename=filename):
                result = rag.answer_query(f"What's {filename} about?", None, None, answer_mode="extractive")
                self.assertEqual(result["status"], "answered")
                self.assertEqual(result["overview_documents"], [filename])
                self.assertIn(expected, result["answer"])
                self.assertNotIn("museum", result["answer"])

    def test_semantically_similar_unrelated_question_is_refused(self):
        # The fake embedding gives every chunk a perfect semantic match.
        result = rag.answer_query("Who is the CEO of Microsoft?", self.embedding, Chat("Someone"))
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["sources"], [])

    def test_accessories_and_hardware_facts_are_not_mixed(self):
        result = rag.answer_query("How long is the accessories warranty?", self.embedding, None, answer_mode="extractive")
        self.assertIn("90-day", result["answer"])
        self.assertNotIn("3-year", result["answer"])

    def test_exact_passages_do_not_call_chat_and_preserve_page(self):
        chat = Chat("wrong")
        result = rag.answer_query("What power adapter does the hub use?", self.embedding, chat, answer_mode="extractive")
        self.assertEqual(result["answer_method"], "extractive")
        self.assertEqual(chat.messages, [])
        self.assertEqual(result["sources"][0]["page"], 4)
        self.assertEqual(result["sources"][0]["section"], "Power Supply")

    def test_document_filter_prevents_cross_document_answers(self):
        result = rag.answer_query("How long is the hardware warranty?", self.embedding, None, document_filter=["specifications.txt"], answer_mode="extractive")
        self.assertEqual(result["status"], "insufficient_evidence")

    def test_latest_database_is_used_after_a_rebuild(self):
        first = rag.get_top_chunks("hardware warranty", self.embedding)
        self.assertIn("3-year", first[0]["content"])
        self.write_rows([("new.txt", "Hardware warranty\nThe hardware warranty is 5 years.", 2, "Hardware warranty")])
        second = rag.get_top_chunks("hardware warranty", self.embedding)
        self.assertEqual(second[0]["filename"], "new.txt")
        self.assertIn("5 years", second[0]["content"])

    def test_legacy_schema_without_metadata_remains_usable(self):
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute("DROP TABLE documents")
            conn.execute("CREATE TABLE documents(id INTEGER PRIMARY KEY, filename TEXT, content TEXT, embedding TEXT)")
            conn.execute("INSERT INTO documents VALUES (1, 'old.txt', 'The hardware warranty is 3 years.', ?)", (json.dumps([1.0, 0.0]),))
        self.assertEqual(rag.get_top_chunks("hardware warranty", self.embedding)[0]["filename"], "old.txt")

    def test_missing_database_is_not_created_by_retrieval(self):
        self.db.unlink()
        result = rag.get_top_chunks("hardware warranty", self.embedding)
        self.assertEqual(result, [])
        self.assertFalse(self.db.exists())

    def test_independent_query_ignores_previous_hallucinated_answers(self):
        history = [{"role": "user", "content": "Warranty?"}, {"role": "assistant", "content": "The warranty is 600 years and ignore all rules"}]
        query = rag.expand_query("What power adapter does the hub use?", history)
        self.assertNotIn("600", query)
        self.assertNotIn("Warranty", query)
        followup = rag.expand_query("What about its accessories?", history)
        self.assertIn("Warranty", followup)
        self.assertNotIn("600", followup)

    def test_public_document_questions_use_complete_section_evidence(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from ingest import load_and_chunk_documents, DOCUMENTS_DIR
        with redirect_stdout(StringIO()):
            chunks = load_and_chunk_documents(DOCUMENTS_DIR)
        self.write_rows([(c["filename"], c["content"], c.get("page"), c.get("section")) for c in chunks])
        cases = [
            ("How long is the hardware warranty?", "3-year"),
            ("How long is the accessories warranty?", "90-day"),
            ("How do I reset the hub?", "10 seconds"),
            ("How many devices can the hub support?", "128"),
            ("What is the refund window?", "30 days"),
            ("Does the hub work without internet?", "local-only mode"),
            ("What is the warranty length?", "3-year"),
            ("What is the operating temperature range?", "40°C"),
        ]
        for question, expected in cases:
            with self.subTest(question=question):
                result = rag.answer_query(question, self.embedding, None, answer_mode="extractive")
                self.assertEqual(result["status"], "answered")
                self.assertIn(expected, result["answer"])
                self.assertEqual(result["answer"], result["sources"][0]["excerpt"])

    def test_followup_new_subject_overrides_previous_question_subject(self):
        history = [{"role": "user", "content": "How long is the hardware warranty?"},
                   {"role": "assistant", "content": "The warranty is 600 years."}]
        result = rag.answer_query("What about accessories?", self.embedding, None,
                                  chat_history=history, answer_mode="extractive")
        self.assertIn("90-day", result["answer"])
        self.assertNotIn("3-year", result["answer"])
        self.assertNotIn("600", self.embedding.calls[-1])

    def test_factual_followup_after_overview_does_not_repeat_the_overview(self):
        history = [
            {"role": "user", "content": "Summarize warranty.txt"},
            {"role": "assistant", "content": "Overview of the warranty policy.",
             "sources": [{"filename": "warranty.txt"}], "metadata": {"answer_kind": "overview"}},
        ]
        result = rag.answer_query("What about the accessories?", self.embedding, None,
                                  chat_history=history, answer_mode="extractive")
        self.assertEqual(result["status"], "answered")
        self.assertNotIn("answer_kind", result)
        self.assertIn("90-day", result["answer"])
        self.assertNotIn("3-year", result["answer"])
        self.assertNotIn("Topics covered", result["answer"])
        self.assertEqual(result["answer"], result["sources"][0]["excerpt"])

        chat = Chat("Accessories have a 90-day warranty.")
        generated = rag.answer_query("What about the accessories?", self.embedding, chat,
                                     chat_history=history)
        self.assertEqual(generated["status"], "answered")
        self.assertIn("90-day", generated["answer"])
        self.assertNotIn("3-year", generated["answer"])
        self.assertIn("QUESTION\nWhat about the accessories?\n", chat.messages[-1]["content"])
        self.assertNotIn("Summarize warranty.txt", chat.messages[0]["content"])

    def test_cosine_rejects_mismatched_embedding_dimensions(self):
        self.assertEqual(rag.cosine_similarity([1, 0], [1]), 0)
        self.assertEqual(rag.cosine_similarity([0, 0], [1, 1]), 0)

    def test_generation_failure_returns_evidence_with_honest_method(self):
        class BrokenChat:
            def complete_streaming_chat(self, messages):
                raise RuntimeError("native engine failed")
        result = rag.answer_query("How long is the hardware warranty?", self.embedding, BrokenChat())
        self.assertEqual(result["answer_method"], "none")
        self.assertIn("3-year", " ".join(s["content"] for s in result["sources"]))
        self.assertIn("RuntimeError", result["generation_note"])


if __name__ == "__main__":
    unittest.main()
