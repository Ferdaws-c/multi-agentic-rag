"""UI integration checks with temporary documents and no native model loading.

AppTest runs the actual page, callbacks, retrieval and chat persistence. Every
path is redirected before the page imports it, and restored after each test.
"""
from contextlib import ExitStack
import json
import os
from pathlib import Path
from contextlib import closing
import sqlite3
import tempfile
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import streamlit as st
from streamlit.testing.v1 import AppTest

import chat_history
import ingest
import rag_core
import research_workflow
import sdk_utils
import chat_jobs
from source_connections import SourceStore

ROOT = Path(__file__).resolve().parents[1]
REAL_THREAD = chat_jobs.Thread


class ImmediateReplyThread:
    """Keep ordinary UI integration fixtures deterministic; cancellation tests
    below and in test_chat_jobs exercise actual background threads."""
    def __init__(self, *, target, name, daemon):
        self.target = target

    def start(self):
        self.target()


class AppTests(unittest.TestCase):
    def setUp(self):
        self.context = ExitStack()
        temporary = self.context.enter_context(tempfile.TemporaryDirectory())
        self.root = Path(temporary)
        self.documents = self.root / "documents"
        self.documents.mkdir()
        self.knowledge_db = self.root / "knowledge.db"
        self.history_db = self.root / "chats.db"
        for target, attribute, value in (
            (chat_history, "HISTORY_DB", self.history_db),
            (ingest, "DOCUMENTS_DIR", self.documents),
            (ingest, "DB_FILE", self.knowledge_db),
            (rag_core, "DB_FILE", self.knowledge_db),
        ):
            self.context.enter_context(patch.object(target, attribute, value))
        self.monitor = SimpleNamespace(start=Mock(), set_timeout=Mock(), set_busy=Mock(),
                                       unload_now=Mock(return_value={"models_unloaded": 0, "errors": [], "skipped_busy": False}))
        self.context.enter_context(patch.object(sdk_utils, "MemoryMonitor", self.monitor))
        self.context.enter_context(patch.object(sdk_utils, "get_runtime_status", return_value={
            "memory_mb": 128, "free_disk_mb": 600, "loaded_models": [], "loaded_count": 0,
            "busy": False, "idle_timeout_seconds": 120, "last_unload": {},
        }))
        self.initialize = self.context.enter_context(patch.object(sdk_utils, "init_sdk", return_value=object()))
        self.reply_threads = self.context.enter_context(patch.object(chat_jobs, "Thread", side_effect=lambda **kwargs:
            ImmediateReplyThread(**kwargs) if kwargs["name"] == "space-reply" else REAL_THREAD(**kwargs)))
        self.loader = self.context.enter_context(patch.object(sdk_utils, "load_model", side_effect=AssertionError("Unexpected model load during UI navigation")))
        st.cache_resource.clear()
        chat_history.init_history_db()

    def tearDown(self):
        st.cache_resource.clear()
        self.context.close()

    def app(self):
        path = ROOT / "app_next.py"
        if not path.exists():
            path = ROOT / "app.py"
        return AppTest.from_file(str(path), default_timeout=20).run()

    def assert_clean(self, app):
        self.assertEqual([item.message for item in app.exception], [])
        self.assertEqual([item.value for item in app.error], [])

    def ui_values(self, tree):
        return [element.value for element in tree.markdown] + [element.proto.body for element in tree.get('html')]

    def document(self, filename="warranty.txt", text=None, section="Hardware warranty"):
        text = text or "Hardware warranty\nAll hardware units are covered by a 3-year limited hardware warranty from the original date of purchase."
        source = self.documents / filename
        source.write_text(text, encoding="utf-8")
        with closing(sqlite3.connect(self.knowledge_db)) as conn, conn:
            ingest.init_database(conn)
            conn.execute("INSERT INTO documents(filename,content,embedding,page,section,chunk_index,file_hash) VALUES(?,?,?,?,?,?,?)",
                         (filename, text, json.dumps([1.0, 0.0]), None, section, 0, ingest.document_hash(source)))
        return source

    def chat_style(self, app):
        return self.chat_settings(app).selectbox(key="chat_answer_style")

    def chat_settings(self, app):
        return next(popover for popover in app.get("popover") if popover.proto.popover.label == "Chat settings")

    def open_sources(self, app, message_index=1):
        app.button(key=f"evidence_{message_index}").click().run()
        self.assert_clean(app)
        dialogs = app.get("dialog")
        self.assertEqual(len(dialogs), 1)
        self.assertEqual(dialogs[0].proto.dialog.title, "Sources")
        return dialogs[0]

    def style_option(self, widget, exact):
        return next(value for value in widget.options if str(value).startswith("Exact") == exact)

    def use_classic_connector_research(self):
        """Exercise real MCP connectors offline; do not pretend rules are AI agents."""
        chat_history.set_setting("connected_research", "on")
        original = research_workflow.research_answer

        def classic_answer(*args, **kwargs):
            kwargs.update(research_mode="classic", agent_client_factory=None, embedding_client_factory=None)
            return original(*args, **kwargs)

        self.context.enter_context(patch.object(research_workflow, "research_answer", side_effect=classic_answer))

    def test_empty_home_and_library_navigation_need_no_models(self):
        app = self.app()
        self.assert_clean(app)
        self.assertFalse(app.chat_input[0].disabled)
        self.assertTrue(app.chat_input[0].proto.accept_file)
        self.assertTrue(any("What would you like to explore?" in value for value in self.ui_values(app)))
        self.assertFalse(app.get("dialog"))
        app.button(key="nav_library").click().run()
        self.assert_clean(app)
        self.assertTrue(any("first document" in element.value for element in app.caption))
        self.assertTrue(next(button for button in app.button if button.label == "Index documents").disabled)
        self.loader.assert_not_called()
        self.initialize.assert_not_called()
        self.assertFalse(self.knowledge_db.exists())

    def test_library_rename_form_updates_index_and_selected_scope(self):
        source=self.document()
        app=self.app()
        self.chat_settings(app).selectbox(key='source_scope').set_value(source.name).run()
        app.button(key='nav_library').click().run()
        app.button(key='manage_0').click().run()
        app.text_input(key=f'document_name_{source.name}').set_value('Renamed.txt')
        next(button for button in app.button if button.label=='Rename document').click().run()
        self.assert_clean(app)
        self.assertTrue((self.documents/'Renamed.txt').is_file())
        self.assertEqual(app.session_state['selected_document_scope'],'Renamed.txt')
        with closing(sqlite3.connect(self.knowledge_db)) as connection:
            self.assertEqual(connection.execute('SELECT DISTINCT filename FROM documents').fetchall(),[('Renamed.txt',)])
        self.loader.assert_not_called()


    def test_conversation_rename_and_confirmed_delete_preserve_other_data(self):
        source=self.document()
        selected=chat_history.create_session('fixture')
        other=chat_history.create_session('fixture')
        chat_history.add_message(selected,'user','Synthetic conversation')
        app=self.app()
        app.button(key=f'manage_chat_{selected}').click().run()
        app.text_input(key=f'conversation_name_{selected}').set_value('Renamed conversation')
        next(button for button in app.button if button.label=='Save name').click().run()
        self.assert_clean(app)
        self.assertEqual(next(s for s in chat_history.get_all_sessions() if s['id']==selected)['name'],'Renamed conversation')
        app.button(key=f'manage_chat_{selected}').click().run()
        self.assertTrue(app.button(key=f'delete_chat_{selected}').disabled)
        app.checkbox(key=f'confirm_delete_chat_{selected}').set_value(True).run()
        app.button(key=f'delete_chat_{selected}').click().run()
        self.assert_clean(app)
        self.assertFalse(chat_history.session_exists(selected))
        self.assertTrue(chat_history.session_exists(other))
        self.assertTrue(source.exists())

    def test_source_reader_route_needs_no_model_or_automatic_file_download(self):
        source=self.document()
        app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=20)
        app.query_params['source']=source.name
        app.run()
        self.assert_clean(app)
        self.assertIn('3-year',app.text_area[0].value)
        self.assertEqual(len(app.get('download_button')),1)
        self.initialize.assert_not_called()
        self.loader.assert_not_called()
        self.monitor.start.assert_not_called()

    def test_sources_open_separately_and_web_evidence_is_last_without_changing_saved_order(self):
        self.document()
        sources=[{'id':'web','filename':'Saved web page','source_type':'web','url':'https://example.com/','content':'Web fact.'},
                 {'id':1,'filename':'warranty.txt','source_type':'document','content':'The warranty is 3 years.'}]
        session=chat_history.create_session('fixture')
        chat_history.add_message(session,'user','Synthetic question')
        chat_history.add_message(session,'assistant','Synthetic answer',sources=sources)
        app=self.app()
        app.button(key=f'session_{session}').click().run()
        dialog=self.open_sources(app)
        self.assertIn('Saved web page',dialog.expander[-1].label)
        self.assertFalse(dialog.get('download_button'))
        self.assertTrue(any(item.proto.label=='Open document separately' for item in dialog.get('link_button')))
        self.assertEqual([item['id'] for item in chat_history.get_messages(session)[-1]['sources']],['web',1])

    def test_library_ui_is_native_html_rather_than_literal_markup_code(self):
        self.document(filename='notes&plans.txt')
        app=self.app()
        app.button(key='nav_library').click().run()
        self.assert_clean(app)
        self.assertTrue(any('notes&amp;plans.txt' in item.proto.body for item in app.get('html')))
        self.assertFalse(any('<div class=' in code.value for code in app.code))
        self.initialize.assert_not_called()

    def test_settings_can_be_opened_and_memory_released_without_models(self):
        app = self.app()
        app.button(key="nav_settings").click().run()
        self.assert_clean(app)
        self.assertTrue(any(item.label == "Disk available" for item in app.metric))
        next(button for button in app.button if button.label == "Release memory now").click().run()
        self.assert_clean(app)
        self.monitor.unload_now.assert_called_once()
        self.assertTrue(any("Released 0 model" in item.value for item in app.success))
        self.loader.assert_not_called()

    def test_research_is_new_workspace_default_and_saved_model_choice_is_preserved(self):
        with patch.dict(os.environ):
            os.environ.pop("RAG_CHAT_MODEL", None)
            app = self.app()
        self.assertEqual(app.session_state["selected_model"], "qwen2.5-1.5b")
        app.button(key="nav_settings").click().run()
        model = next(item for item in app.selectbox if item.label == "Chat model")
        self.assertEqual(model.value, "Qwen 2.5 · Research")
        self.assertIn("Qwen 2.5 · Research", model.options)
        self.assertTrue(any("does not guarantee" in item.value for item in app.caption))
        model.set_value("Qwen 2.5 · Compact").run()
        self.assert_clean(app)
        self.assertEqual(app.session_state["selected_model"], "qwen2.5-0.5b")
        self.assertEqual(chat_history.get_setting("chat_model"), "qwen2.5-0.5b")
        app.button(key="nav_ask").click().run()
        app.chat_input[0].set_value("hello").run()
        self.assert_clean(app)
        self.assertEqual(app.session_state["selected_model"], "qwen2.5-0.5b")
        with patch.dict(os.environ, {"RAG_CHAT_MODEL": "qwen2.5-1.5b"}):
            self.assertEqual(self.app().session_state["selected_model"], "qwen2.5-0.5b")
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_explicit_environment_model_is_used_for_a_fresh_workspace_without_loading_it(self):
        with patch.dict(os.environ, {"RAG_CHAT_MODEL": "qwen2.5-0.5b"}):
            app = self.app()
        self.assert_clean(app)
        self.assertEqual(app.session_state["selected_model"], "qwen2.5-0.5b")
        self.assertIsNone(chat_history.get_setting("chat_model", None))
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_settings_answer_style_is_used_when_returning_to_chat(self):
        app = self.app()
        app.button(key="nav_settings").click().run()
        radio = app.radio[0]
        radio.set_value(self.style_option(radio, exact=True)).run()
        app.button(key="nav_ask").click().run()
        self.assert_clean(app)
        widget = self.chat_style(app)
        self.assertEqual(widget.value, self.style_option(widget, exact=True))
        self.assertEqual(chat_history.get_setting("answer_mode"), "extractive")
        # Navigate in both directions so widget state cannot silently override
        # the persisted selection when a control is recreated on another page.
        widget.set_value(self.style_option(widget, exact=False)).run()
        app.button(key="nav_settings").click().run()
        self.assertEqual(app.radio[0].value, self.style_option(app.radio[0], exact=False))
        app.button(key="nav_ask").click().run()
        widget = self.chat_style(app)
        widget.set_value(self.style_option(widget, exact=True)).run()
        app.button(key="nav_settings").click().run()
        self.assertEqual(app.radio[0].value, self.style_option(app.radio[0], exact=True))
        self.assertEqual(chat_history.get_setting("answer_mode"), "extractive")
        self.assert_clean(app)
        self.loader.assert_not_called()

    def test_chat_preferences_are_grouped_in_chat_settings(self):
        self.document()
        app = self.app()
        settings = self.chat_settings(app)
        self.assertEqual(settings.selectbox(key="source_scope").options, ["All documents", "warranty.txt"])
        self.assertEqual(settings.selectbox(key="chat_answer_style").label, "Answer style")
        self.assertEqual(settings.toggle(key="connected_research").label, "Agentic research")
        self.assertTrue(settings.toggle(key="connected_research").value)
        self.assertFalse(settings.toggle(key="connected_research").disabled)
        self.assertEqual(len(app.selectbox), 2)
        self.assertFalse(app.get("dialog"))
        self.assert_clean(app)
        self.loader.assert_not_called()

    def test_empty_workspace_accepts_messages_and_explains_how_to_add_sources(self):
        app = self.app()
        app.chat_input[0].set_value("hello").run()
        self.assert_clean(app)
        first_session = chat_history.get_all_sessions()[0]
        first_messages = chat_history.get_messages(first_session["id"])
        self.assertEqual([message["role"] for message in first_messages], ["user", "assistant"])
        self.assertEqual(first_messages[-1]["metadata"]["status"], "assistant_help")
        app.button(key="new_chat").click().run()
        app.chat_input[0].set_value("How much does the rover cost?").run()
        self.assert_clean(app)
        second_session = next(session for session in chat_history.get_all_sessions() if session["id"] != first_session["id"])
        answer = chat_history.get_messages(second_session["id"])[-1]
        self.assertEqual(answer["metadata"]["status"], "assistant_help")
        self.assertEqual(answer["metadata"]["answer_method"], "direct")
        self.assertEqual(answer.get("sources", []), [])
        self.assertIn("Library", answer["content"])
        self.assertEqual(chat_history.get_messages(first_session["id"]), first_messages)
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_first_message_uses_bottom_composer_before_research_starts(self):
        self.document()
        rendered_inputs = []
        rendered_markdown = []
        native_input, native_markdown, native_html = st.chat_input, st.markdown, st.html

        def record_input(label, **kwargs):
            rendered_inputs.append((label, kwargs.get("disabled")))
            return native_input(label, **kwargs)

        def record_markdown(body, *args, **kwargs):
            rendered_markdown.append(str(body))
            return native_markdown(body, *args, **kwargs)

        def record_html(body, *args, **kwargs):
            rendered_markdown.append(str(body))
            return native_html(body, *args, **kwargs)

        def research(*args, **kwargs):
            # Inspect the layout at the slow-operation boundary, not merely
            # after the final rerun has hidden the original regression.
            self.assertEqual(rendered_inputs[-1], ("Ask a follow-up", True))
            self.assertFalse(any('class="home-intro"' in body for body in rendered_markdown))
            self.assertTrue(st.session_state.busy)
            return {"answer": "The hardware warranty lasts 3 years.", "status": "answered",
                    "answer_method": "extractive", "sources": []}

        self.context.enter_context(patch.object(st, "chat_input", side_effect=record_input))
        self.context.enter_context(patch.object(st, "markdown", side_effect=record_markdown))
        self.context.enter_context(patch.object(st, "html", side_effect=record_html))
        run_research = self.context.enter_context(patch.object(research_workflow, "research_answer", side_effect=research))
        app = self.app()
        rendered_markdown.clear()
        app.chat_input[0].set_value("How long is the hardware warranty?").run()
        self.assert_clean(app)
        run_research.assert_called_once()
        self.assertFalse(app.chat_input[0].disabled)
        self.assertEqual(len(app.chat_message), 2)
        self.assertFalse(any("What would you like to explore?" in value for value in self.ui_values(app)))
        saved = chat_history.get_messages(chat_history.get_all_sessions()[0]["id"])
        self.assertEqual([item["role"] for item in saved], ["user", "assistant"])
        self.loader.assert_not_called()

    def test_agentic_switch_shows_explicit_on_and_off_states(self):
        app = self.app()
        self.assertTrue(any('mode-indicator enabled">On</span>' in value for value in self.ui_values(app)))
        app.toggle(key="connected_research").set_value(False).run()
        self.assert_clean(app)
        self.assertTrue(any('mode-indicator disabled">Off</span>' in value for value in self.ui_values(app)))
        self.assertEqual(chat_history.get_setting("connected_research"), "off")
        app.toggle(key="connected_research").set_value(True).run()
        self.assert_clean(app)
        self.assertEqual(chat_history.get_setting("connected_research"), "on")
        self.loader.assert_not_called()

    def test_slow_reply_finishes_page_render_and_stop_discards_late_result(self):
        self.document()
        self.context.enter_context(patch.object(chat_jobs, "Thread", REAL_THREAD))
        entered, release = Event(), Event()

        def slow_research(*args, **kwargs):
            entered.set()
            release.wait(5)
            return {"answer": "LATE RESULT MUST NOT APPEAR", "status": "answered",
                    "answer_method": "extractive", "sources": []}

        self.context.enter_context(patch.object(research_workflow, "research_answer", side_effect=slow_research))
        app = self.app()
        app.chat_input[0].set_value("How long is the hardware warranty?").run()
        self.assertTrue(entered.wait(1))
        job = app.session_state["chat_job"]
        try:
            self.assertFalse(job.done.is_set())  # The main run ended with work still pending.
            self.assert_clean(app)
            self.assertFalse(any("What would you like to explore?" in value for value in self.ui_values(app)))
            self.assertEqual(len(app.chat_input), 1)
            self.assertEqual(app.chat_input[0].placeholder, "Ask a follow-up")
            self.assertTrue(app.chat_input[0].disabled)
            self.assertFalse(app.button(key="stop_reply").disabled)
            app.button(key="stop_reply").click().run()
            self.assert_clean(app)
            self.assertFalse(app.chat_input[0].disabled)
            self.assertIsNone(app.session_state["chat_job"])
            self.assertFalse(any(button.key == "stop_reply" for button in app.button))
            session_id = chat_history.get_all_sessions()[0]["id"]
            messages = chat_history.get_messages(session_id)
            self.assertEqual([item["role"] for item in messages], ["user", "assistant"])
            self.assertEqual(messages[-1]["metadata"]["stop_reason"], "user_cancelled")
            release.set()
            self.assertTrue(job.done.wait(1))
            app.run()
            self.assertEqual(chat_history.get_messages(session_id), messages)
            self.assertFalse(any("LATE RESULT" in value for value in self.ui_values(app)))
            app.chat_input[0].set_value("hello").run()
            self.assert_clean(app)
            self.assertEqual(len(chat_history.get_messages(session_id)), 4)
        finally:
            release.set()
            job.done.wait(2)

    def test_background_completion_is_saved_once_on_ui_poll(self):
        self.document()
        self.context.enter_context(patch.object(chat_jobs, "Thread", REAL_THREAD))
        release = Event()
        def delayed_research(*args, **kwargs):
            release.wait(5)
            return {"answer": "A 3-year hardware warranty.", "status": "answered",
                    "answer_method": "extractive", "sources": []}
        self.context.enter_context(patch.object(research_workflow, "research_answer", side_effect=delayed_research))
        app = self.app()
        app.chat_input[0].set_value("How long is the hardware warranty?").run()
        job = app.session_state["chat_job"]
        try:
            self.assertFalse(job.done.is_set())
            release.set()
            self.assertTrue(job.done.wait(1))
            app.run()
            self.assert_clean(app)
            session_id = chat_history.get_all_sessions()[0]["id"]
            saved = chat_history.get_messages(session_id)
            self.assertEqual(len(saved), 2)
            self.assertIn("3-year", saved[-1]["content"])
            app.run()
            self.assertEqual(chat_history.get_messages(session_id), saved)
        finally:
            release.set()
            job.done.wait(2)

    def test_new_chat_returns_to_home_without_removing_saved_conversation(self):
        self.document()
        chat_history.set_setting("answer_mode", "extractive")
        chat_history.set_setting("connected_research", "off")
        app = self.app()
        app.chat_input[0].set_value("How long is the hardware warranty?").run()
        session = chat_history.get_all_sessions()[0]
        saved = chat_history.get_messages(session["id"])
        app.button(key="new_chat").click().run()
        self.assert_clean(app)
        self.assertFalse(app.chat_message)
        self.assertTrue(any("What would you like to explore?" in value for value in self.ui_values(app)))
        self.assertTrue(any(button.key == f"session_{session['id']}" for button in app.button))
        self.assertEqual(chat_history.get_messages(session["id"]), saved)
        app.button(key=f"session_{session['id']}").click().run()
        self.assert_clean(app)
        self.assertEqual(len(app.chat_message), 2)
        self.assertTrue(any("3-year" in element.value for element in app.chat_message[-1].markdown))
        self.loader.assert_not_called()

    def test_sidebar_search_filters_and_reopens_saved_chats_without_models(self):
        launch = chat_history.create_session("qwen2.5-0.5b")
        chat_history.add_message(launch, "user", "When is the rover ready?")
        chat_history.add_message(launch, "assistant", "The rover is ready after the launch checks.",
                                 metadata={"status": "answered", "answer_method": "extractive"})
        chat_history.rename_session(launch, "Rover launch checklist")
        warranty = chat_history.create_session("qwen2.5-0.5b")
        chat_history.add_message(warranty, "user", "What is the warranty?")
        chat_history.rename_session(warranty, "Hardware warranty")
        saved = chat_history.get_messages(launch)

        app = self.app()
        self.assert_clean(app)
        app.text_input(key="history_search").set_value("rOvEr").run()
        self.assert_clean(app)
        history_keys = {button.key for button in app.button if str(button.key).startswith("session_")}
        self.assertEqual(history_keys, {f"session_{launch}"})
        app.button(key=f"session_{launch}").click().run()
        self.assert_clean(app)
        self.assertEqual(app.session_state["active_session_id"], launch)
        self.assertEqual(len(app.chat_message), 2)
        self.assertTrue(any("ready after the launch checks" in item.value for item in app.chat_message[-1].markdown))

        app.text_input(key="history_search").set_value("No matching conversation").run()
        self.assert_clean(app)
        self.assertFalse(any(str(button.key).startswith("session_") for button in app.button))
        self.assertEqual(app.session_state["active_session_id"], launch)
        app.text_input(key="history_search").set_value("").run()
        self.assert_clean(app)
        history_keys = {button.key for button in app.button if str(button.key).startswith("session_")}
        self.assertEqual(history_keys, {f"session_{launch}", f"session_{warranty}"})
        self.assertEqual(chat_history.get_messages(launch), saved)
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_multiple_generic_documents_have_unique_starter_controls(self):
        self.document("handbook.txt")
        self.document("manual.txt")
        app = self.app()
        self.assert_clean(app)
        starters = [button for button in app.button if str(button.key).startswith("starter_")]
        self.assertGreaterEqual(len(starters), 2)
        self.assertEqual(len({button.key for button in starters}), len(starters))
        self.loader.assert_not_called()

    def test_exact_passage_answer_persists_evidence_and_metadata(self):
        self.document()
        chat_history.set_setting("answer_mode", "extractive")
        chat_history.set_setting("connected_research", "off")
        app = self.app()
        self.assert_clean(app)
        app.chat_input[0].set_value("How long is the hardware warranty?").run()
        self.assert_clean(app)
        sessions = chat_history.get_all_sessions()
        self.assertEqual(len(sessions), 1)
        messages = chat_history.get_messages(sessions[0]["id"])
        self.assertEqual([message["role"] for message in messages], ["user", "assistant"])
        answer = messages[-1]
        self.assertIn("3-year", answer["content"])
        self.assertEqual(answer["metadata"]["answer_method"], "extractive")
        self.assertEqual(answer["metadata"]["status"], "answered")
        self.assertIn("timings", answer["metadata"])
        self.assertEqual(answer["sources"][0]["filename"], "warranty.txt")
        self.assertIn("3-year", answer["sources"][0]["excerpt"])
        self.assertFalse(any("warranty.txt" in element.label for element in app.expander))
        self.assertFalse(app.get("dialog"))
        sources = self.open_sources(app)
        self.assertTrue(any("warranty.txt" in element.label for element in sources.expander))
        self.assertTrue(any("3-year" in value for value in self.ui_values(sources)))
        self.assertEqual(self.monitor.set_busy.call_args_list[-2].args, (True,))
        self.assertEqual(self.monitor.set_busy.call_args_list[-1].args, (False,))
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_social_question_gets_assistant_guidance_without_loading_ai_models(self):
        self.document()
        app = self.app()
        self.assertNotEqual(self.chat_style(app).value, self.style_option(self.chat_style(app), exact=True))
        app.chat_input[0].set_value("u love me").run()
        self.assert_clean(app)
        session = chat_history.get_all_sessions()[0]
        answer = chat_history.get_messages(session["id"])[-1]
        self.assertEqual(answer["metadata"]["status"], "assistant_help")
        self.assertEqual(answer["metadata"]["answer_method"], "direct")
        self.assertEqual(answer.get("sources", []), [])
        self.assertNotIn("3-year", answer["content"])
        self.assertTrue(any("Space assistant" in value for value in self.ui_values(app)))
        self.assertFalse(any("No supporting evidence" in value for value in self.ui_values(app)))
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_unavailable_factual_question_keeps_missing_evidence_response(self):
        self.document()
        chat_history.set_setting("answer_mode", "extractive")
        chat_history.set_setting("connected_research", "off")
        app = self.app()
        app.chat_input[0].set_value("Who is the CEO of Microsoft?").run()
        self.assert_clean(app)
        session = chat_history.get_all_sessions()[0]
        answer = chat_history.get_messages(session["id"])[-1]
        self.assertEqual(answer["metadata"]["status"], "insufficient_evidence")
        self.assertEqual(answer.get("sources", []), [])
        self.loader.assert_not_called()

    def test_typo_overview_asks_which_document_and_choice_remains_actionable(self):
        chat_history.set_setting("answer_mode", "extractive")
        self.document()
        self.document("manual.txt", "Setup steps\nPress the green button to start the machine.", section="Setup steps")
        app = self.app()
        app.chat_input[0].set_value("whats the documdent about").run()
        self.assert_clean(app)
        session = chat_history.get_all_sessions()[0]
        clarification = chat_history.get_messages(session["id"])[-1]
        self.assertEqual(clarification["metadata"]["status"], "clarification_needed")
        self.assertEqual(set(clarification["metadata"]["suggested_documents"]), {"warranty.txt", "manual.txt"})
        self.assertTrue(any("Choose a document" in value for value in self.ui_values(app)))
        button = next(button for button in app.button if button.label == "Summarize warranty.txt")
        button.click().run()
        self.assert_clean(app)
        answer = chat_history.get_messages(session["id"])[-1]
        self.assertEqual(answer["metadata"]["status"], "answered")
        self.assertIn("3-year", answer["content"])
        self.assertEqual({source["filename"] for source in answer["sources"]}, {"warranty.txt"})
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_selected_document_overview_covers_sections_without_loading_models(self):
        chat_history.set_setting("answer_mode", "extractive")
        source = self.document("guide.txt", "Launch guide\nPreparation\nCharge the probe before launch.", section="Preparation")
        with closing(sqlite3.connect(self.knowledge_db)) as conn, conn:
            conn.execute("INSERT INTO documents(filename,content,embedding,page,section,chunk_index,file_hash) VALUES(?,?,?,?,?,?,?)",
                         ("guide.txt", "Launch guide\nAfter landing\nInspect the rover after landing.", json.dumps([1.0, 0.0]), None, "After landing", 1, ingest.document_hash(source)))
        self.document()
        app = self.app()
        app.selectbox(key="source_scope").set_value("guide.txt").run()
        app.chat_input[0].set_value("What's the document about?").run()
        self.assert_clean(app)
        session = chat_history.get_all_sessions()[0]
        answer = chat_history.get_messages(session["id"])[-1]
        self.assertEqual(answer["metadata"]["status"], "answered")
        self.assertEqual(answer["metadata"]["answer_method"], "extractive")
        self.assertIn("Charge the probe", answer["content"])
        self.assertIn("Inspect the rover", answer["content"])
        self.assertNotIn("3-year", answer["content"])
        self.assertEqual({source["filename"] for source in answer["sources"]}, {"guide.txt"})
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_library_preview_displays_original_text_without_model_load(self):
        self.document()
        app = self.app()
        app.button(key="nav_library").click().run()
        app.button(key="preview_0").click().run()
        self.assert_clean(app)
        preview = next(item for item in app.text_area if item.label == "Extracted text")
        self.assertIn("3-year limited hardware warranty", preview.value)
        self.loader.assert_not_called()

    def test_example_database_enables_research_without_documents_or_models(self):
        chat_history.set_setting("answer_mode", "extractive")
        self.use_classic_connector_research()
        app = self.app()
        app.button(key="nav_library").click().run()
        self.assert_clean(app)
        self.assertEqual([tab.label for tab in app.tabs], ["Documents", "Databases", "Web pages", "MCP connection"])
        self.assertTrue(any(button.label == "Download MCP configuration" for button in app.get("download_button")))
        app.button(key="example_database").click().run()
        self.assert_clean(app)
        app.button(key="nav_ask").click().run()
        self.assert_clean(app)
        self.assertFalse(app.chat_input[0].disabled)
        app.chat_input[0].set_value("How many products are there?").run()
        self.assert_clean(app)
        session = chat_history.get_all_sessions()[0]
        answer = chat_history.get_messages(session["id"])[-1]
        self.assertIn("products_count = 3", answer["content"])
        self.assertEqual(answer["metadata"]["answer_kind"], "research")
        self.assertEqual(answer["metadata"]["source_types"], ["database"])
        self.assertTrue(answer["metadata"]["research_trace"])
        details = next(popover for popover in app.get("popover") if popover.key == "answer_details_1")
        self.assertTrue(any(expander.label == "How Space researched this" for expander in details.expander))
        self.assertFalse(any("Space_example.sqlite" in expander.label for expander in app.expander))
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_database_sql_query_and_source_exclusion_are_actionable(self):
        app = self.app()
        app.button(key="nav_library").click().run()
        app.button(key="example_database").click().run()
        self.assert_clean(app)
        store = SourceStore(self.root / "connected_sources")
        source = store.list("database")[0]
        app.text_area(key=f"sql_{source['id']}").set_value('SELECT name, stock FROM products WHERE name = \'SmartHome Hub\'')
        next(button for button in app.button if button.label == "Run query").click().run()
        self.assert_clean(app)
        self.assertEqual(len(app.dataframe), 1)
        self.assertIn("SmartHome Hub", str(app.dataframe[0].value))
        app.toggle(key=f"include_{source['id']}").set_value(False).run()
        self.assert_clean(app)
        self.assertFalse(store.get(source["id"])["enabled"])
        app.button(key="nav_ask").click().run()
        self.assertFalse(app.chat_input[0].disabled)
        self.assertFalse(app.toggle(key="connected_research").disabled)
        app.chat_input[0].set_value("How many products are there?").run()
        self.assert_clean(app)
        session = chat_history.get_all_sessions()[0]
        answer = chat_history.get_messages(session["id"])[-1]
        self.assertEqual(answer["metadata"]["status"], "assistant_help")
        self.assertNotIn("products_count = 3", answer["content"])
        self.assertEqual(answer.get("sources", []), [])
        self.loader.assert_not_called()

    def test_web_setup_and_saved_web_answer_preserve_original_link(self):
        import source_connections
        chat_history.set_setting("answer_mode", "extractive")
        self.use_classic_connector_research()
        app = self.app()
        app.button(key="nav_library").click().run()
        app.text_input(key="web_source_url").set_value("https://example.com/guide")
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://example.com/guide", "resolved_url": "https://example.com/guide", "name": "Shipping guide",
            "text": "Shipping for lunar rovers takes 4 days. Every order includes a tracking number.",
            "truncated": False, "fetched_at": "2026-10-22T12:00:00+00:00",
        }) as fetch:
            next(button for button in app.button if button.label == "Add web page").click().run()
        self.assert_clean(app)
        fetch.assert_called_once_with("https://example.com/guide")
        app.button(key="nav_ask").click().run()
        app.chat_input[0].set_value("How long does shipping take?").run()
        self.assert_clean(app)
        session = chat_history.get_all_sessions()[0]
        answer = chat_history.get_messages(session["id"])[-1]
        self.assertIn("4 days", answer["content"])
        self.assertEqual(answer["sources"][0]["url"], "https://example.com/guide")
        self.assertTrue(answer["sources"][0]["fetched_at"])
        self.assertFalse(any(item.label == "Open original page" for item in app.get("link_button")))
        sources = self.open_sources(app)
        original = next(item for item in sources.get("link_button") if item.label == "Open original page")
        self.assertEqual(original.url, "https://example.com/guide")
        self.loader.assert_not_called()

    def test_research_preference_survives_navigation_and_new_app_session(self):
        from source_connections import example_database
        SourceStore(self.root / "connected_sources").add_database("example.sqlite", example_database())
        app = self.app()
        self.assertTrue(app.toggle(key="connected_research").value)
        app.toggle(key="connected_research").set_value(False).run()
        self.assertEqual(chat_history.get_setting("connected_research"), "off")
        app.button(key="nav_library").click().run()
        app.button(key="nav_ask").click().run()
        self.assert_clean(app)
        self.assertFalse(app.toggle(key="connected_research").value)
        self.assertFalse(self.app().toggle(key="connected_research").value)
        self.loader.assert_not_called()

    def test_named_saved_website_answers_in_ai_mode_with_research_off_and_no_documents(self):
        import source_connections
        from tests.test_rag_core import Chat

        chat_history.set_setting("connected_research", "off")
        summary = "زون يجمع العائلة على الخريطة. يوفر مشاركة موقع آمنة وتنبيهات الوصول والمغادرة وسجل الرحلات."
        client = Chat(summary)
        model = SimpleNamespace(is_loaded=True, get_chat_client=lambda: client)
        self.loader.side_effect = None
        self.loader.return_value = model
        self.context.enter_context(patch("cancellable_chat.CancellableChatClient", side_effect=lambda model, client, job: client))
        store = SourceStore(self.root / "connected_sources")
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://zoneapp.co/", "resolved_url": "https://zoneapp.co/",
            "name": "زون — تطمن على من تحب، في كل مكان", "text": summary,
            "fetched_at": "2026-10-24T12:00:00+00:00", "truncated": False,
        }):
            zone = store.add_web("https://zoneapp.co/")
        with patch.object(source_connections, "fetch_page", return_value={
            "url": "https://modelcontextprotocol.io/", "resolved_url": "https://modelcontextprotocol.io/",
            "name": "Model Context Protocol", "text": "Tools and app features for AI systems.",
            "fetched_at": "2026-10-24T12:00:00+00:00", "truncated": False,
        }):
            store.add_web("https://modelcontextprotocol.io/")

        app = self.app()
        for index, question in enumerate((
            "بناءً على موقع زون المحفوظ في المكتبة، ما هو تطبيق زون؟ ولمن هو مخصص؟ وما أبرز مميزاته؟ اذكر المصدر.",
            "بناءً على موقع زون المحفوظ في المكتبة، ما هو تطبيق زون؟ ولمن هو مخصص؟",
        )):
            if index:
                app.button(key="new_chat").click().run()
            app.chat_input[0].set_value(question).run()
            self.assert_clean(app)
            self.assertFalse(app.toggle(key="connected_research").value)
            saved = chat_history.get_messages(chat_history.get_all_sessions()[0]["id"])[-1]
            self.assertEqual(saved["metadata"]["answer_method"], "generated")
            self.assertEqual(saved["metadata"]["research_mode"], "classic")
            self.assertIn(summary, saved["content"])
            self.assertEqual({source["source_id"] for source in saved["sources"]}, {zone})
            self.assertFalse(saved["content"].startswith(">"))
            self.assertEqual(chat_history.get_setting("connected_research"), "off")
        self.assertTrue(all(call.args[1] == "qwen2.5-1.5b" for call in self.loader.call_args_list))

    def test_failed_answer_can_be_retried_without_duplicate_user_messages(self):
        self.document()
        chat_history.set_setting("connected_research", "off")
        self.loader.side_effect = OSError("Not enough disk space for this model")
        app = self.app()
        app.chat_input[0].set_value("How long is the hardware warranty?").run()
        self.assertEqual([item.message for item in app.exception], [])
        self.assertTrue(any("Not enough disk space" in item.value for item in app.error))
        session = chat_history.get_all_sessions()[0]
        self.assertEqual([m["role"] for m in chat_history.get_messages(session["id"])], ["user"])
        widget = self.chat_style(app)
        widget.set_value(self.style_option(widget, exact=True)).run()
        app.button(key="retry_error").click().run()
        self.assert_clean(app)
        messages = chat_history.get_messages(session["id"])
        self.assertEqual([message["role"] for message in messages], ["user", "assistant"])
        self.assertIn("3-year", messages[-1]["content"])

    def test_document_only_agentic_quotes_pass_ai_factories_and_persist_trace(self):
        self.document()
        chat_history.set_setting("answer_mode", "extractive")
        result = {
            "answer": "All hardware units have a 3-year limited hardware warranty.",
            "status": "answered", "answer_method": "extractive", "answer_kind": "research",
            "research_mode": "agentic", "research_rounds": 2, "stop_reason": "sufficient_evidence",
            "agentic_status": "complete", "source_types": ["document"], "tool_calls": 4,
            "sources": [{"filename": "warranty.txt", "content": "3-year limited hardware warranty", "excerpt": "3-year limited hardware warranty", "source_type": "document"}],
            "research_trace": [
                {"agent": "Research planner", "status": "complete", "round": 1,
                 "decision_source": "model", "detail": "Search the warranty document."},
                {"agent": "Document specialist", "status": "complete", "round": 2,
                 "decision_source": "tool", "tool": "document_search", "arguments": {"query": "hardware warranty duration"},
                 "evidence_count": 1, "elapsed_ms": 20, "detail": "Found the warranty term."},
                {"agent": "Evidence evaluator", "status": "complete", "round": 2,
                 "decision_source": "model", "detail": "The evidence states the requested duration."},
            ],
        }
        research = self.context.enter_context(patch.object(research_workflow, "research_answer", return_value=result))
        app = self.app()
        self.assertTrue(app.toggle(key="connected_research").value)
        self.assertFalse(app.toggle(key="connected_research").disabled)
        app.chat_input[0].set_value("How long is the hardware warranty?").run()
        self.assert_clean(app)
        research.assert_called_once()
        arguments = research.call_args.kwargs
        self.assertEqual(arguments["research_mode"], "agentic")
        self.assertEqual(arguments["answer_mode"], "extractive")
        self.assertEqual(arguments["max_rounds"], 3)
        self.assertTrue(callable(arguments["agent_client_factory"]))
        self.assertTrue(callable(arguments["embedding_client_factory"]))
        self.assertIsNone(arguments["chat_client_factory"])
        session_id = chat_history.get_all_sessions()[0]["id"]
        answer = chat_history.get_messages(session_id)[-1]
        for key in ("research_mode", "research_rounds", "stop_reason", "agentic_status", "research_trace", "tool_calls"):
            self.assertEqual(answer["metadata"][key], result[key])
        details = next(popover for popover in app.get("popover") if popover.key == "answer_details_1")
        self.assertTrue(any("AI-directed multi-agent research" in item.value for item in details.markdown))
        self.assertTrue(any("AI decision" in item.value for item in details.caption))
        self.assertTrue(any("2 research rounds" in item.value for item in details.caption))
        self.assertTrue(any("4 MCP tool call(s)" in item.value for item in details.caption))
        self.assertTrue(any("sufficient evidence" in item.value for item in details.caption))
        self.assertTrue(any("hardware warranty duration" in item.value for item in details.code))
        app.button(key="new_chat").click().run()
        app.button(key=f"session_{session_id}").click().run()
        self.assert_clean(app)
        self.assertTrue(any("Agentic research" in value for value in self.ui_values(app)))
        self.loader.assert_not_called()
        self.initialize.assert_not_called()

    def test_unavailable_ai_research_is_saved_as_unavailable_not_classic_success(self):
        self.document()
        result = {
            "answer": "AI research is unavailable. Check the local model and try again.",
            "status": "insufficient_evidence", "answer_method": "none", "answer_kind": "research",
            "research_mode": "agentic", "research_rounds": 0, "stop_reason": "planner_unavailable",
            "agentic_status": "unavailable", "sources": [],
            "research_trace": [{"agent": "Research planner", "round": 1, "status": "error",
                                "decision_source": "system", "detail": "The local model could not be loaded."}],
        }
        self.context.enter_context(patch.object(research_workflow, "research_answer", return_value=result))
        app = self.app()
        app.chat_input[0].set_value("How long is the hardware warranty?").run()
        self.assert_clean(app)
        answer = chat_history.get_messages(chat_history.get_all_sessions()[0]["id"])[-1]
        self.assertEqual(answer["metadata"]["agentic_status"], "unavailable")
        self.assertEqual(answer["metadata"]["research_mode"], "agentic")
        self.assertEqual(answer.get("sources", []), [])
        self.assertTrue(any("Research unavailable" in value for value in self.ui_values(app)))
        self.assertTrue(any("Research did not complete" in item.value for item in app.warning))
        self.assertFalse(any("Classic search" in item.value for item in app.caption))
        self.loader.assert_not_called()


if __name__ == "__main__":
    unittest.main()
