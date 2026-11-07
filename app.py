"""Space — a private, local document research workspace."""
from __future__ import annotations

import html
import json
import os
import shutil
import sqlite3
from pathlib import Path

import streamlit as st

st.set_page_config(page_title="Space · Your private knowledge universe", page_icon="✦", layout="wide")

from app_styles import CSS
from source_viewer import document_url, show_source
from chat_uploads import index_attachments
from library_files import save_upload, rename_file
from storage_tools import workspace_storage, compact_databases, cached_models, remove_download
from chat_history import HISTORY_DB
from chat_jobs import ChatJob
from cancellable_chat import CancellableChatClient
from agent_roles import AGENT_REQUEST_LOCK
from chat_history import (
    add_message, create_session, delete_session, get_all_sessions, get_messages,
    get_setting, init_history_db, rename_session, session_exists, set_setting,
)
from ingest import (
    DOCUMENTS_DIR, SUPPORTED_EXTENSIONS, DB_FILE, get_library_status,
    read_document, run_ingestion,
)
from rag_core import answer_query, preflight_query, EMBEDDING_MODEL
from source_connections import SourceStore
from research_workflow import research_answer, _named_web_scope
from connections_ui import show_databases, show_web_pages, show_mcp_setup, show_research_trace
from sdk_utils import (
    MemoryMonitor, get_runtime_status, init_sdk, load_model, UNIFIED_APP_NAME,
)

st.markdown(CSS, unsafe_allow_html=True)
if st.query_params.get('source'):
    show_source(DOCUMENTS_DIR, st.query_params['source'])
    st.stop()
init_history_db()
DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
MemoryMonitor.start()

MODEL_OPTIONS = {
    "Qwen 2.5 · Compact": "qwen2.5-0.5b",
    "Qwen 2.5 · Research": "qwen2.5-1.5b",
    "Phi 3.5 · Balanced": "phi-3.5-mini",
    "Phi 4 · Quality": "phi-4-mini",
}
DEFAULT_CHAT_MODEL = "qwen2.5-1.5b"
TIMEOUTS = {"After 2 minutes": 120, "After 5 minutes": 300, "After 30 minutes": 1800, "Keep ready": 0}


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def ui(markup: str):
    st.html(markup)


def size_label(value: int) -> str:
    if value >= 1024 * 1024:
        return f"{value / 1024 / 1024:.1f} MB"
    return f"{max(1, round(value / 1024))} KB"


def quantity(value: int, noun: str) -> str:
    return f"{value} {noun}{'' if value == 1 else 's'}"


def clean_title(filename: str) -> str:
    return Path(filename).stem.replace("_", " ").replace("-", " ").capitalize()


def close_dialog():
    st.session_state.pop('active_dialog', None)


def open_dialog(kind, payload):
    st.session_state.active_dialog = (kind, payload)
    st.rerun()


def reset_chat():
    close_dialog()
    job = st.session_state.pop("chat_job", None)
    if job:
        job.cancel()
    st.session_state.busy = False
    st.session_state.active_session_id = None
    st.session_state.page = "Ask"
    st.session_state.pending_prompt = None
    st.session_state.pop("pending_chat_files", None)
    st.session_state.evidence_index = None
    st.session_state.last_error = None


def go(page: str):
    close_dialog()
    st.session_state.page = page
    st.session_state.last_error = None


def clear_history_search():
    st.session_state.history_search = ""


def queue_question(question: str):
    st.session_state.pending_prompt = question
    st.session_state.page = "Ask"


def queue_chat_submission():
    """Capture input before rendering so research starts in the thread layout."""
    submission = st.session_state.get("chat_prompt")
    text = (submission if isinstance(submission, str) else getattr(submission, "text", "")) or ""
    files = list(getattr(submission, "files", []) or [])
    if text.strip() or files:
        st.session_state.pending_prompt = text.strip()
        st.session_state.pending_chat_files = files
        st.session_state.busy = True


def summarize_document(filename: str):
    st.session_state.source_scope = filename
    st.session_state.selected_document_scope = filename
    st.session_state.pending_prompt = f"Summarize {filename}"
    st.session_state.page = "Ask"
    st.session_state.evidence_index = None


def save_chat_style():
    mode = "extractive" if st.session_state.chat_answer_style == "Exact quotes" else "grounded"
    st.session_state.answer_mode = mode
    set_setting("answer_mode", mode)


def save_research_mode():
    st.session_state.research_preference = st.session_state.connected_research
    set_setting("connected_research", "on" if st.session_state.connected_research else "off")


def save_source_scope():
    st.session_state.selected_document_scope = st.session_state.source_scope


defaults = {
    "page": "Ask", "active_session_id": None, "pending_prompt": None,
    "evidence_index": None, "last_error": None, "busy": False,
    "show_upload": False, "library_notice": None, "selected_document_scope": "All documents",
    "selected_model": get_setting("chat_model", os.environ.get("RAG_CHAT_MODEL", DEFAULT_CHAT_MODEL)),
    "answer_mode": get_setting("answer_mode", "grounded"),
    "idle_timeout": get_setting("space_idle_timeout", "After 2 minutes"),
    "research_preference": get_setting("connected_research", "on") == "on",
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value
if st.session_state.selected_model not in MODEL_OPTIONS.values():
    st.session_state.selected_model = DEFAULT_CHAT_MODEL
if st.session_state.idle_timeout not in TIMEOUTS:
    st.session_state.idle_timeout = "After 2 minutes"
MemoryMonitor.set_timeout(TIMEOUTS[st.session_state.idle_timeout])
if st.session_state.active_session_id and not session_exists(st.session_state.active_session_id):
    st.session_state.active_session_id = None


@st.cache_resource(show_spinner=False)
def embedding_resource():
    manager = init_sdk(UNIFIED_APP_NAME)
    model = load_model(manager, EMBEDDING_MODEL, "embedding model")
    return model, model.get_embedding_client()


@st.cache_resource(show_spinner=False)
def chat_resource(name: str):
    manager = init_sdk(UNIFIED_APP_NAME)
    model = load_model(manager, name, "chat model")
    return model, model.get_chat_client()


def get_embedding():
    resource = embedding_resource()
    if not resource[0].is_loaded:
        embedding_resource.clear()
        resource = embedding_resource()
    return resource


def get_chat():
    return get_chat_for_model(st.session_state.selected_model)


def get_chat_for_model(name):
    """The worker uses an immutable model name, never session_state."""
    resource = chat_resource(name)
    if not resource[0].is_loaded:
        chat_resource.clear(name)
        resource = chat_resource(name)
    return resource


def topbar(page: str):
    ui(f'<div class="topbar"><div class="topbar-brand">{esc(page)}</div><div class="topbar-status"><span class="status-dot"></span>Local workspace</div></div>')
    with st.container(key="mobile_navigation"):
        with st.popover("Menu", icon=":material/menu:"):
            st.button("New chat", key="mobile_new_chat", width="stretch", on_click=reset_chat)
            for label, destination in [("Chat", "Ask"), ("Library", "Library"), ("Settings", "Settings")]:
                st.button(label, key=f"mobile_go_{destination}", width="stretch", on_click=go, args=(destination,))


def library_items():
    try:
        return get_library_status()
    except (sqlite3.Error, OSError):
        return []


library = library_items()
indexed = [item for item in library if item.get("status") == "indexed"]
chunk_count = sum(item.get("chunks", 0) for item in library)
runtime = get_runtime_status()
connection_store = SourceStore(DOCUMENTS_DIR.parent / "connected_sources")
connections = connection_store.list(enabled_only=True)
has_sources = bool(chunk_count or connections)


def export_chat(messages: list[dict], title: str) -> str:
    lines = [f"# {title}", "", "Exported from Space · Local document workspace", ""]
    for message in messages:
        lines.extend(["## You" if message["role"] == "user" else "## Space", "", message["content"], ""])
        if message.get("sources"):
            lines.extend(["Sources:", ""])
            for source in message["sources"]:
                page = f" · page {source['page']}" if source.get("page") else ""
                lines.append(f"- {source['filename']}{page}")
                if source.get("url"):
                    lines.append(f"  {source['url']} · saved {source.get('fetched_at', '')}")
                if source.get("sql"):
                    lines.append(f"  Query: {source['sql']} · parameters: {json.dumps(source.get('parameters', []))}")
            lines.append("")
        trace = message.get("metadata", {}).get("research_trace", [])
        if trace:
            metadata = message.get("metadata", {})
            lines.extend([f"Research mode: {metadata.get('research_mode', 'classic')}",
                          f"Rounds: {metadata.get('research_rounds', 1)} · Stop reason: {metadata.get('stop_reason', 'completed')}",
                          "", "Research steps:", ""])
            for step in trace:
                lines.append(f"- Round {step.get('round', 1)} · {step['agent']} ({step['status']}, {step.get('decision_source', 'rule')}): {step.get('detail', '')}")
                if step.get("tool"):
                    lines.append(f"  Tool: {step['tool']} · arguments: {json.dumps(step.get('arguments', {}), ensure_ascii=False)}")
            lines.append("")
    return "\n".join(lines)


@st.dialog("Conversation settings", on_dismiss=close_dialog)
def conversation_dialog(session: dict):
    with st.form(f"rename_conversation_{session['id']}"):
        new_name = st.text_input("Conversation name", value=session["name"], max_chars=100,
                                 key=f"conversation_name_{session['id']}")
        save = st.form_submit_button("Save name", type="primary", width="stretch", disabled=st.session_state.busy)
    if save:
        if new_name.strip():
            rename_session(session["id"], new_name.strip())
            close_dialog()
            st.rerun()
        st.error("Enter a name for this conversation.")
    st.divider()
    st.caption("Deleting a conversation removes its messages. Your source documents stay in the library.")
    confirm = st.checkbox("Delete this conversation and its messages", key=f"confirm_delete_chat_{session['id']}")
    if st.button("Delete conversation", key=f"delete_chat_{session['id']}", disabled=not confirm or st.session_state.busy,
                 width="stretch", icon=":material/delete:"):
        delete_session(session["id"])
        close_dialog()
        if st.session_state.active_session_id == session['id']:
            reset_chat()
        st.rerun()


def safe_document(filename: str) -> Path:
    if not filename or filename != Path(filename).name or filename in {".", ".."}:
        raise ValueError("Use a filename without folders.")
    result = DOCUMENTS_DIR / filename
    if result.is_symlink() or result.resolve().parent != DOCUMENTS_DIR.resolve():
        raise ValueError("The document must be inside your library.")
    return result


@st.dialog("Document preview", width="large", on_dismiss=close_dialog)
def preview_document(filename: str):
    path = safe_document(filename)
    st.markdown(f"**{filename}**")
    try:
        text = read_document(path)
        st.text_area("Extracted text", value=text[:30000], height=430, disabled=True)
        if len(text) > 30000:
            st.caption("Showing the first 30,000 characters. Download the file to read it in full.")
        st.link_button("Open document separately", document_url(filename), icon=":material/open_in_new:")
        st.download_button("Download original", data=lambda: safe_document(filename).read_bytes(), file_name=path.name,
                           on_click="ignore", icon=":material/download:")
    except Exception as exc:
        st.error(str(exc))


@st.dialog("Manage document", on_dismiss=close_dialog)
def manage_document(filename: str):
    path = safe_document(filename)
    st.caption(filename)
    with st.form(f"rename_document_{filename}"):
        stem = st.text_input("Document name", value=path.stem, max_chars=100, key=f"document_name_{filename}")
        rename = st.form_submit_button("Rename document", type="primary", width="stretch", icon=":material/edit:")
    if rename:
        try:
            new_path = safe_document(rename_file(filename, stem))
            if st.session_state.selected_document_scope == filename:
                st.session_state.selected_document_scope = new_path.name
            st.session_state.library_notice = ("success", f"Renamed to {new_path.name}.")
            close_dialog()
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
    st.divider()
    st.caption("Remove this file and its searchable passages from your library.")
    confirm = st.checkbox("Remove this document", key=f"confirm_remove_{filename}")
    if st.button("Remove document", key=f"remove_document_{filename}", disabled=not confirm, width="stretch", icon=":material/delete:"):
        quarantine = path.with_name(f".{path.name}.removing")
        try:
            if quarantine.exists():
                raise ValueError("A previous removal is unfinished. Restore the hidden .removing file first.")
            if path.exists():
                path.rename(quarantine)
            result = run_ingestion(None, target_file=filename, is_delete=True)
            if result["status"] != "ok":
                if quarantine.exists():
                    quarantine.rename(path)
                raise RuntimeError(result.get("message", "Could not remove the document index."))
            quarantine.unlink(missing_ok=True)
            st.session_state.library_notice = ("success", f"Removed {filename}.")
            close_dialog()
            st.rerun()
        except Exception as exc:
            if quarantine.exists() and not path.exists():
                quarantine.rename(path)
            st.error(str(exc))


with st.sidebar:
    with st.container(key="sidebar_shell"):
        with st.container(key="sidebar_header", horizontal=True, vertical_alignment="center"):
            ui('<div class="sidebar-brand">Space</div>')
            with st.container(key="sidebar_search"):
                with st.popover("Search chats", icon=":material/search:", width="content", type="tertiary"):
                    search = st.text_input("Search conversations", label_visibility="collapsed", placeholder="Search chats",
                                           icon=":material/search:", key="history_search", live=True)
        st.button("New chat", icon=":material/edit_square:", width="stretch", type="tertiary", on_click=reset_chat, key="new_chat", disabled=st.session_state.busy)
        with st.container(key="sidebar_primary"):
            if st.session_state.page != "Ask":
                st.button("Back to chat", icon=":material/chat_bubble_outline:", key="nav_ask", width="stretch",
                          type="tertiary", on_click=go, args=("Ask",), disabled=st.session_state.busy)
            st.button("Library", icon=":material/folder_open:", key="nav_library", width="stretch",
                      type="secondary" if st.session_state.page == "Library" else "tertiary", on_click=go, args=("Library",), disabled=st.session_state.busy)
        sessions = get_all_sessions()
        filtered = [session for session in sessions if search.strip().casefold() in session["name"].casefold()]
        heading = "Search results" if search.strip() else "Recents"
        ui(f'<div class="sidebar-section-heading">{heading}</div>')
        if search.strip():
            st.button("Clear search", icon=":material/close:", key="clear_history_search", type="tertiary", on_click=clear_history_search)
        with st.container(key="sidebar_history"):
            if not filtered:
                if search.strip():
                    ui('<div class="sidebar-empty">No matching chats.<small>Try a different name or clear your search.</small></div>')
                else:
                    ui('<div class="sidebar-empty">A fresh start.<small>Your conversations will appear here.</small></div>')
            for session in filtered:
                selected = session["id"] == st.session_state.active_session_id and st.session_state.page == "Ask"
                with st.container(horizontal=True, vertical_alignment='center', key=f"chatrow_{session['id']}"):
                    if st.button(session["name"], key=f"session_{session['id']}", width="stretch",
                                 type="secondary" if selected else "tertiary", disabled=st.session_state.busy):
                        st.session_state.active_session_id = session["id"]
                        st.session_state.evidence_index = None
                        st.session_state.last_error = None
                        st.session_state.page = "Ask"
                        close_dialog()
                        st.rerun()
                    with st.popover('⋯', key=f"actions_{session['id']}", help='Rename or delete this conversation', width='content'):
                        if st.button('Rename or delete', key=f"manage_chat_{session['id']}", disabled=st.session_state.busy):
                            open_dialog('conversation', session['id'])
        with st.container(key="sidebar_account"):
            st.button("Settings", icon=":material/settings:", key="nav_settings", width="stretch",
                      type="secondary" if st.session_state.page == "Settings" else "tertiary", on_click=go, args=("Settings",), disabled=st.session_state.busy)


def evidence_panel(sources: list[dict], question: str = "", show_passage: bool = False, response_status: str = ""):
    with st.container(key="evidence_rail"):
        ui('<div class="rail-eyebrow">SOURCES FOR THIS ANSWER</div><div class="rail-title">Read the sources.</div><div class="rail-caption">Read the original passages behind the selected answer.</div>')
        if question:
            st.caption(f"For: {question[:140]}")
        if not sources:
            guidance = {
                "clarification_needed": "Choose a document in the conversation to see its overview and sources.",
                "assistant_help": "Ask about a document to see the original source passages here.",
            }.get(response_status, "Your sources will appear here when an answer uses your library.")
            ui(f'<div class="rail-empty">{esc(guidance)}</div>')
            return
        downloadable_files = set()
        ordered = sorted(enumerate(sources, 1), key=lambda item: item[1].get('source_type') == 'web')
        for i, source in ordered:
            with st.expander(f"{i:02d}  {source['filename']}", expanded=show_passage and i == 1):
                bits = []
                if source.get("page"):
                    bits.append(f"Page {source['page']}")
                if source.get("section"):
                    bits.append(str(source["section"]))
                if source.get("source_type") == "database":
                    bits.append("Read-only database result")
                if source.get("fetched_at"):
                    bits.append("Saved " + source["fetched_at"])
                ui(f'<div class="source-meta">{esc(" · ".join(bits) or "Original document passage")}</div>')
                excerpt = source.get("excerpt") or source.get("content", "")
                ui(f'<div class="evidence-quote">{esc(excerpt)}</div>')
                if source.get("truncated"):
                    st.caption("This source was limited in size or row count. Open the original or use a focused query for more context.")
                if source.get("source_type") == "web":
                    st.link_button("Open original page", source["url"], icon=":material/open_in_new:")
                    continue
                if source.get("source_type") == "database":
                    if source.get("sql"):
                        st.code(source["sql"], language="sql")
                        if source.get("parameters"):
                            st.caption("Query parameters: " + json.dumps(source["parameters"], ensure_ascii=False))
                    if source.get("queried_at"):
                        st.caption("Queried " + source["queried_at"])
                    continue
                path = DOCUMENTS_DIR / source["filename"]
                if source["filename"] not in downloadable_files and path.is_file() and not path.is_symlink() and path.resolve().parent == DOCUMENTS_DIR.resolve():
                    downloadable_files.add(source["filename"])
                    st.link_button("Open document separately", document_url(path.name),
                                   icon=":material/open_in_new:", width="stretch")
        st.caption("Sources are retrieved evidence. A search match is not an accuracy guarantee.")


@st.dialog("Sources", width="large", on_dismiss=close_dialog)
def sources_dialog(sources: list[dict], question: str):
    evidence_panel(sources, question, show_passage=True)


def show_home():
    ui('<div class="home-intro"><h1>What would you like to explore?</h1></div>')


def starter_actions():
    with st.container(key="starter_grid", horizontal=True, horizontal_alignment="center"):
        st.button("Summarize a file", key="starter_summary", icon=":material/description:", type="tertiary", disabled=not chunk_count,
                  on_click=queue_question, args=("What's the document about?",))
        st.button("Explore my library", key="starter_library", icon=":material/search:", type="tertiary", disabled=not chunk_count,
                  on_click=queue_question, args=("What are all my documents about?",))
        st.button("Connect sources", key="starter_connect", icon=":material/add_link:", type="tertiary", on_click=go, args=("Library",))
    if not has_sources:
        ui('<div class="home-footnote">Attach your first file with +, or connect a source in Library.</div>')
    else:
        ui('<div class="home-footnote">Ask about your sources. Get answers you can check.</div>')


def show_library():
    topbar("Library")
    ui('<div class="page-heading">Your library</div><div class="page-subtitle">Documents, databases and web pages. All in one place.</div>')
    documents, databases, web_pages, mcp_setup = st.tabs(["Documents", "Databases", "Web pages", "MCP connection"])
    with documents:
        show_documents()
    with databases:
        show_databases(connection_store)
    with web_pages:
        show_web_pages(connection_store)
    with mcp_setup:
        show_mcp_setup(Path(__file__).resolve().parent)


def show_documents():
    total_size = sum(int(item.get("size_bytes", 0) or 0) for item in library)
    st.caption(quantity(len(library), "document") + " · " + size_label(total_size) + " on your device")
    notice = st.session_state.pop("library_notice", None)
    if notice:
        getattr(st, notice[0])(notice[1])
    with st.container(key="upload_panel"):
        with st.expander("Add documents to your library", expanded=st.session_state.show_upload or not library, icon=":material/upload_file:"):
            st.caption("PDF, Word, text, Markdown, CSV or JSON · Up to 25 MB per file · Text-based PDFs supported")
            uploads = st.file_uploader("Choose documents", type=sorted(extension[1:] for extension in SUPPORTED_EXTENSIONS), accept_multiple_files=True,
                                       key=f"document_uploads_{st.session_state.get('document_upload_revision', 0)}", label_visibility="collapsed")
            overwrite = False
            if uploads and any((DOCUMENTS_DIR / Path(file.name).name).exists() for file in uploads):
                overwrite = st.checkbox("Replace existing documents with the same filename", key="overwrite_uploads")
            if st.button("Index documents", type="primary", icon=":material/auto_awesome:", disabled=not uploads):
                progress = st.progress(0, text="Preparing your documents…")
                failures, successes = [], []
                MemoryMonitor.set_busy(True)
                st.session_state.busy = True
                try:
                    clients = []
                    def embedding_client():
                        if not clients:
                            clients.append(get_embedding()[1])
                        return clients[0]
                    for upload in uploads:
                        filename = Path(upload.name).name
                        try:
                            save_upload(upload, embedding_client, overwrite=overwrite,
                                        progress_callback=lambda pct, label: progress.progress(min(1.0, max(0.0, float(pct))), text=label))
                            successes.append(filename)
                        except Exception as exc:
                            failures.append(f"{filename}: {exc}")
                except Exception as exc:
                    failures.append(str(exc))
                finally:
                    MemoryMonitor.set_busy(False)
                    st.session_state.busy = False
                    progress.empty()
                if failures:
                    for failure in failures:
                        st.error(failure)
                    if successes:
                        st.success(f"Indexed {len(successes)} documents. Refresh the library to see them.")
                else:
                    st.session_state.library_notice = ("success", f"Ready to explore. Indexed {len(successes)} document(s).")
                    st.session_state.show_upload = False
                    st.session_state.document_upload_revision = st.session_state.get('document_upload_revision', 0) + 1
                    st.rerun()
    left, right = st.columns([3, 1], vertical_alignment="center")
    with left:
        query = st.text_input("Find a document", placeholder="Search your documents…", label_visibility="collapsed", key="library_search")
    with right:
        if st.button("Refresh index", icon=":material/sync:", width="stretch", disabled=not library):
            progress = st.progress(0, text="Reading your library…")
            MemoryMonitor.set_busy(True)
            try:
                _, client = get_embedding()
                result = run_ingestion(client, progress_callback=lambda pct, label: progress.progress(min(1.0, max(0.0, float(pct))), text=label))
                if result["status"] == "ok":
                    st.session_state.library_notice = ("success", f"Library is up to date. {result['total']} searchable passages.")
                    st.rerun()
                st.error(result.get("message", "Could not update the index."))
            except Exception as exc:
                st.error(str(exc))
            finally:
                MemoryMonitor.set_busy(False)
                progress.empty()
    filtered = [item for item in library if query.casefold() in item["filename"].casefold()]
    if not filtered:
        st.caption("No matching documents." if library else "Your library is ready for its first document.")
    for i, item in enumerate(filtered):
        filename = item["filename"]
        state = item.get("status", "not_indexed")
        state_label = {"indexed": "Ready to explore", "changed": "Changed · refresh index", "not_indexed": "Waiting to be indexed", "missing": "Source file missing"}.get(state, state)
        with st.container(key=f"filecard_{i}"):
            details, actions = st.columns([3.7, 1.5], vertical_alignment="center")
            with details:
                ui(f"""<div class="file-row"><div class="file-tile">{esc(Path(filename).suffix[1:].upper())}</div><div><div class="file-name">{esc(filename)}</div>
                <div class="file-info">{size_label(int(item.get('size_bytes') or 0))} · {item.get('chunks', 0)} passages</div>
                <div class="file-state {'pending' if state != 'indexed' else ''}">{'●' if state == 'indexed' else '○'} {esc(state_label)}</div></div></div>""")
            with actions:
                a, b = st.columns([1.2, 1])
                with a:
                    if st.button("Preview", key=f"preview_{i}", width="stretch", disabled=state == "missing"):
                        open_dialog('preview', filename)
                with b:
                    if st.button("Manage", key=f"manage_{i}", width="stretch"):
                        open_dialog('document', filename)


def show_settings():
    topbar("Settings")
    ui('<div class="eyebrow">WORKSPACE PREFERENCES</div><div class="page-heading">Make yourself at home.</div><div class="page-subtitle">Choose how Space answers and how your local engine uses your resources.</div>')
    with st.container(border=True):
        ui('<div class="settings-label">How should answers work?</div><div class="settings-copy">AI answers explain relevant passages in plain language. Exact quotes preserve the original wording. With Agentic research on, AI agents still plan searches and review evidence in either style.</div>')
        mode = st.radio("Answer style", ["AI answer", "Exact quotes"], index=1 if st.session_state.answer_mode == "extractive" else 0, horizontal=True)
        selected_mode = "extractive" if mode == "Exact quotes" else "grounded"
        if selected_mode != st.session_state.answer_mode:
            st.session_state.answer_mode = selected_mode
            st.session_state.chat_answer_style = mode
            set_setting("answer_mode", selected_mode)
    st.write("")
    with st.container(border=True):
        ui('<div class="settings-label">The engine behind your answers</div><div class="settings-copy">Compact models use less space. Larger models need more memory and a one-time download. Your documents are processed locally.</div>')
        values = list(MODEL_OPTIONS.values())
        selected_label = st.selectbox("Chat model", list(MODEL_OPTIONS), index=values.index(st.session_state.selected_model))
        name = MODEL_OPTIONS[selected_label]
        if name != st.session_state.selected_model:
            st.session_state.selected_model = name
            set_setting("chat_model", name)
        if name == "qwen2.5-0.5b":
            st.caption("The compact 0.5B model can struggle with multi-step planning and valid tool decisions. Qwen 2.5 · Research offers more planning capacity; larger models need more memory and may need a download. Selecting Agentic research does not change your model.")
        elif name == "qwen2.5-1.5b":
            st.caption("Research 1.5B offers more capacity for agent planning than Compact 0.5B. Check its live evaluation and source trace on your questions; model size does not guarantee correct decisions.")
        st.caption("Models can make mistakes. Use exact passages when you want the original wording.")
        idle = st.selectbox("Release model memory", list(TIMEOUTS), index=list(TIMEOUTS).index(st.session_state.idle_timeout))
        if idle != st.session_state.idle_timeout:
            st.session_state.idle_timeout = idle
            set_setting("space_idle_timeout", idle)
            MemoryMonitor.set_timeout(TIMEOUTS[idle])
        if st.button("Release memory now", icon=":material/memory:"):
            stats = MemoryMonitor.unload_now()
            if stats.get("skipped_busy"):
                st.info("The engine is answering a question. Try again when it finishes.")
            elif stats.get("errors"):
                st.warning("Some models could not be released: " + "; ".join(str(x) for x in stats["errors"]))
            else:
                embedding_resource.clear()
                chat_resource.clear()
                st.success(f"Released {stats.get('models_unloaded', 0)} model(s). They will reload when needed.")
    st.write("")
    status = get_runtime_status()
    free_mb = status.get("free_disk_mb")
    with st.container(border=True):
        ui('<div class="settings-label">On this device</div><div class="settings-copy">Downloads stay on disk so your models can be used again. Releasing memory unloads models from RAM.</div>')
        a, b, c = st.columns(3)
        a.metric("App memory", f"{float(status.get('memory_mb') or 0):.0f} MB")
        b.metric("Models loaded", status.get("loaded_count", 0))
        c.metric("Disk available", f"{free_mb / 1024:.1f} GB" if free_mb is not None else "Unavailable")
        if free_mb is not None and free_mb < 2048:
            st.info("Disk space is limited. Use cached models; larger model downloads may need more space.")
        for model in status.get("loaded_models", []):
            st.caption(f"{model.get('name', model.get('id', 'Model'))} · {model.get('device', 'Local')} · {model.get('execution_provider', '')}")
    with st.expander('Storage and downloads'):
        st.caption('Originals are kept in your library. Models are large one-time downloads; releasing RAM does not remove their files.')
        for label, size in workspace_storage(DOCUMENTS_DIR.parent, HISTORY_DB).items():
            st.write(f'{label}: {size_label(size)}')
        if st.button('Compact local databases', key='compact_storage', disabled=st.session_state.busy):
            try:
                reclaimed = compact_databases(DOCUMENTS_DIR.parent, HISTORY_DB)
                st.success(f'Reclaimed {size_label(reclaimed)}. Documents and conversation records were preserved.')
            except Exception:
                st.error('Storage maintenance could not finish. Stop active work and try again.')
        if st.checkbox('Manage downloaded models', key='manage_downloads'):
            try:
                manager = init_sdk(UNIFIED_APP_NAME, register_providers=False)
                available = cached_models(manager)
                if not available:
                    st.info('No model downloads are cached.')
                else:
                    selected = st.selectbox('Downloaded model variant', [str(model.id) for model in available])
                    st.caption('Removing a variant frees its cached weights. It may be shared with other local apps and will need downloading again.')
                    confirm = st.checkbox('Remove only this selected model download', key=f'confirm_model_remove_{selected}')
                    if st.button('Remove model download', disabled=not confirm or st.session_state.busy):
                        remove_download(manager, selected)
                        embedding_resource.clear()
                        chat_resource.clear()
                        st.rerun()
            except Exception as exc:
                st.error(str(exc) if isinstance(exc, ValueError) else 'Model downloads could not be inspected. Restart Space and try again.')


def save_reply(session_id, result, model_name):
    metadata = {key: result[key] for key in ("status", "answer_method", "timings", "answer_kind", "suggested_documents", "research_trace", "source_types", "warnings", "generation_note", "research_mode", "research_rounds", "stop_reason", "agentic_status", "tool_calls") if key in result}
    metadata["model"] = model_name
    add_message(session_id, "assistant", result["answer"], sources=result.get("sources", []), metadata=metadata)


def stop_reply():
    job = st.session_state.get("chat_job")
    if job:
        job.cancel()


def collect_reply():
    """Publish on the UI thread once, and never publish a stopped result."""
    job = st.session_state.get("chat_job")
    if job is None:
        return
    snapshot = job.snapshot()
    if snapshot.state == "running":
        return
    st.session_state.chat_job = None
    st.session_state.busy = False
    if not session_exists(job.session_id):
        return True
    if snapshot.state == "cancelled":
        save_reply(job.session_id, {"answer": "Stopped.", "status": "cancelled", "answer_method": "none",
                                   "stop_reason": "user_cancelled", "sources": []}, job.model_name)
    elif snapshot.state == "complete":
        save_reply(job.session_id, snapshot.result, job.model_name)
        st.session_state.evidence_index = None
    else:
        st.session_state.last_error = f"Couldn't finish this answer. {snapshot.error}"
        st.session_state.failed_prompt = job.prompt
    return True


@st.fragment(run_every=.5)
def reply_progress():
    job = st.session_state.get("chat_job")
    if job is None or job.snapshot().state != "running":
        st.rerun()
    with st.chat_message("assistant"):
        st.status(job.snapshot().progress, expanded=False, state="running")


def show_chat():
    if collect_reply():
        st.rerun()
    session_id = st.session_state.active_session_id
    messages = get_messages(session_id) if session_id else []
    if "pending_attachment_scope" in st.session_state:
        st.session_state.source_scope = st.session_state.pop("pending_attachment_scope")
        st.session_state.selected_document_scope = st.session_state.source_scope
    active_session = next((session for session in sessions if session["id"] == session_id), None)
    topbar("Space")
    with st.container(key="chat_options", horizontal=True, horizontal_alignment="right"):
        with st.popover("Chat settings", icon=":material/tune:", key="chat_settings"):
            st.markdown("**Answer preferences**")
            style = st.selectbox("Answer style", ["AI answer", "Exact quotes"],
                                 index=1 if st.session_state.answer_mode == "extractive" else 0,
                                 key="chat_answer_style", on_change=save_chat_style)
            st.caption("AI answer explains the evidence. Exact quotes keeps the original wording; research agents still use AI when Agentic research is on.")
            source_options = ["All documents"] + [item["filename"] for item in library if item["status"] != "missing"]
            if st.session_state.selected_document_scope not in source_options:
                st.session_state.selected_document_scope = "All documents"
            if st.session_state.get("source_scope") not in source_options:
                st.session_state.source_scope = st.session_state.selected_document_scope
            scope = st.selectbox("Search scope", source_options, key="source_scope", on_change=save_source_scope,
                                 help="Limit which documents Space searches.")
            st.session_state.connected_research = st.session_state.research_preference
            connected_research = st.toggle("Agentic research", key="connected_research",
                                           on_change=save_research_mode,
                                           help="AI agents plan searches, use MCP tools, and review evidence. They can revise the search up to three rounds.")
            ui(f'<div class="research-mode-state"><span class="mode-indicator {"enabled" if connected_research else "disabled"}">'
               f'{"On" if connected_research else "Off"}</span>'
               f'<span>{"Agents research and check your sources" if connected_research else "Quick source search"}</span></div>')
            if connected_research:
                st.caption("AI planner → source specialists → evidence evaluator. Searches documents and any enabled databases or saved web pages.")
                if st.session_state.selected_model == "qwen2.5-0.5b":
                    st.caption("Compact 0.5B may struggle with complex research. Try Qwen 2.5 · Research in Settings for more planning capacity, and check the trace.")
            else:
                st.caption("Quick search: search documents or an explicitly named saved website once, without research agents. AI answer still writes a summary; Exact quotes needs no chat model.")
        if active_session:
            with st.popover("Options", icon=":material/more_horiz:", key="conversation_options"):
                if st.button("Rename or delete chat", key="conversation_manage", icon=":material/edit:", width="stretch"):
                    open_dialog('conversation', active_session['id'])
                st.download_button("Export chat", data=export_chat(messages, active_session["name"]), file_name="space-conversation.md",
                                   mime="text/markdown", icon=":material/download:", width="stretch")
    mode = "extractive" if style == "Exact quotes" else "grounded"
    document_filter = None if scope == "All documents" else [scope]
    has_pending_submission = bool(st.session_state.get("pending_prompt") or st.session_state.get("pending_chat_files"))
    active_job = st.session_state.get("chat_job")
    composer_disabled = st.session_state.busy or has_pending_submission
    is_home = not messages and not has_pending_submission and not active_job
    if is_home:
        with st.container(key="chat_home"):
            show_home()
            with st.container(key="home_composer"):
                submission = st.chat_input("Ask Space about your sources", key="chat_prompt", accept_file="multiple",
                                           file_type=sorted(extension[1:] for extension in SUPPORTED_EXTENSIONS),
                                           max_upload_size=25, max_chars=5000, disabled=composer_disabled,
                                           on_submit=queue_chat_submission)
            starter_actions()
        answer_slot = st.container()
    else:
        with st.container(key="chat_thread"):
            for i, message in enumerate(messages):
                with st.chat_message(message["role"]):
                    if message["role"] == "assistant":
                        metadata = message.get("metadata", {})
                        label = {"overview": "Document overview", "research": "Agentic research" if metadata.get("research_mode") == "agentic" else "Connected search"}.get(metadata.get("answer_kind"), "")
                        if metadata.get("agentic_status") in {"degraded", "unavailable"}:
                            label = ("Research with limitations" if metadata.get("status") == "answered" else "Research incomplete") if metadata["agentic_status"] == "degraded" else "Research unavailable"
                        if metadata.get("status") == "clarification_needed":
                            label = "Choose a document"
                        elif metadata.get("status") == "generation_unavailable":
                            label = "AI answer unavailable"
                        elif metadata.get("answer_method") == "generated":
                            label = "AI answer" + (" · " + label if label else "")
                        elif metadata.get("status") == "assistant_help":
                            label = "Space assistant"
                        elif metadata.get("answer_method") == "extractive" and not label:
                            label = "Original passage"
                        if label:
                            ui(f'<div class="answer-tag">{esc(label)}</div>')
                    st.markdown(message["content"])
                    if message["role"] != "assistant":
                        continue
                    for choice, filename in enumerate(message.get("metadata", {}).get("suggested_documents", [])):
                        if filename in {item["filename"] for item in library if item["status"] != "missing"}:
                            st.button(f"Summarize {filename}", icon=":material/description:",
                                      key=f"summary_choice_{i}_{choice}", on_click=summarize_document, args=(filename,))
                    sources = message.get("sources", [])
                    with st.container(key=f"chat_controls_{i}", horizontal=True):
                        if sources and st.button(quantity(len(sources), "source"), icon=":material/description:", key=f"evidence_{i}", type="tertiary"):
                            open_dialog('sources', {'sources':sources, 'question':messages[i - 1]["content"] if i else ""})
                        if i > 0 and st.button("Ask again", icon=":material/refresh:", key=f"retry_{i}", type="tertiary"):
                            st.session_state.pending_prompt = messages[i - 1]["content"]
                            st.rerun()
                        with st.popover("Details", icon=":material/more_horiz:", key=f"answer_details_{i}", type="tertiary"):
                            if metadata.get("research_trace"):
                                show_research_trace(metadata["research_trace"], metadata)
                            if metadata.get("generation_note"):
                                st.caption(metadata["generation_note"])
                            for warning in metadata.get("warnings", []):
                                st.warning(str(warning))
                            st.download_button("Save answer", message["content"], file_name="space-answer.md", mime="text/markdown", key=f"save_answer_{i}", icon=":material/download:")
                    if metadata.get("warnings") and metadata.get("status") != "generation_unavailable":
                        st.caption("Some sources were unavailable. Open Details to learn more.")
            if st.session_state.last_error:
                st.error(st.session_state.last_error)
                if st.session_state.get("failed_prompt") and st.button("Try again", icon=":material/refresh:", key="retry_error"):
                    st.session_state.pending_prompt = st.session_state.failed_prompt
                    st.session_state.last_error = None
                    st.rerun()
            answer_slot = st.container()
            if active_job:
                reply_progress()
        with st.bottom:
            with st.container(key="thread_composer", horizontal=True, vertical_alignment="center"):
                submission = st.chat_input("Ask a follow-up", key="chat_prompt", accept_file="multiple",
                                           file_type=sorted(extension[1:] for extension in SUPPORTED_EXTENSIONS),
                                           max_upload_size=25, max_chars=5000, disabled=composer_disabled,
                                           on_submit=queue_chat_submission)
                if active_job:
                    st.button("Stop", key="stop_reply", icon=":material/stop:", on_click=stop_reply,
                              help="Stop this reply and cancel active model generation.")
            with st.container(key="composer_hint"):
                st.caption("Space can make mistakes. Check the sources.")
    if is_home and st.session_state.last_error:
        st.error(st.session_state.last_error)
    attached = st.session_state.pop("pending_chat_files", []) or (getattr(submission, "files", []) if submission else [])
    typed = (submission if isinstance(submission, str) else getattr(submission, "text", "")) or st.session_state.get("pending_prompt") or ""
    if attached:
        st.session_state.busy = True
        MemoryMonitor.set_busy(True)
        try:
            with st.status("Adding your files…", expanded=False) as progress:
                names = index_attachments(attached, lambda: get_embedding()[1],
                                          progress_callback=lambda pct, label: progress.update(label=label))
                progress.update(label="Files ready", state="complete")
            st.session_state.pending_prompt = typed.strip() or "Summarize " + ", ".join(names)
            st.session_state.pending_attachment_scope = names[0] if len(names) == 1 else "All documents"
            st.session_state.last_error = None
        except Exception as exc:
            st.session_state.last_error = f"Couldn't add these files. {exc}"
            st.session_state.failed_prompt = None
        finally:
            st.session_state.busy = False
            MemoryMonitor.set_busy(False)
        st.rerun()
    prompt = st.session_state.pop("pending_prompt", None) or typed.strip()
    if not prompt:
        return
    st.session_state.busy = True
    st.session_state.last_error = None
    if not session_id:
        session_id = create_session(st.session_state.selected_model)
        st.session_state.active_session_id = session_id
    if not messages or messages[-1]["role"] != "user" or messages[-1]["content"] != prompt:
        add_message(session_id, "user", prompt)
    model_name = st.session_state.selected_model
    named_website = _named_web_scope(prompt, connection_store) is not None
    use_connected_sources = connected_research or named_website
    direct = None if named_website else preflight_query(prompt, document_filter=document_filter, chat_history=messages)
    if mode == "grounded" and direct and direct.get("sources") and direct.get("answer_method") == "extractive":
        direct = None  # Source-backed summaries must pass through the AI writer.
    if direct is None and (not has_sources or (not chunk_count and not use_connected_sources)):
        direct = {"answer": "Add a file with the + button, or connect a source in Library. Then I can help you find answers in it.",
                  "status": "assistant_help", "answer_method": "direct", "sources": []}
    if direct is not None:
        save_reply(session_id, direct, model_name)
        st.session_state.busy = False
        st.rerun()

    # Capture request data now. Background work never reads Streamlit session
    # state, renders widgets, or writes conversation history.
    store, history = connection_store, list(messages)

    def work(job):
        def chat_client():
            job.check_cancelled()
            model, client = get_chat_for_model(model_name)
            job.check_cancelled()
            return CancellableChatClient(model, client, job)

        def embedding_client():
            job.check_cancelled()
            client = get_embedding()[1]
            job.check_cancelled()
            return client

        if use_connected_sources:
            return research_answer(prompt, store, answer_mode=mode, document_filter=document_filter,
                                   chat_history=history, research_mode="agentic" if connected_research else "classic", agent_client_factory=chat_client if connected_research else None,
                                   embedding_client_factory=embedding_client, max_rounds=3,
                                   chat_client_factory=chat_client if mode == "grounded" else None,
                                   progress_callback=job.progress, cancel_check=job.check_cancelled)
        job.progress("Reading your documents…")
        embedding = embedding_client() if mode == "grounded" else None
        chat = chat_client() if mode == "grounded" else None
        with AGENT_REQUEST_LOCK:
            job.check_cancelled()
            return answer_query(prompt, embedding, chat, top_k=5, chat_history=history,
                                document_filter=document_filter, answer_mode=mode,
                                stream_callback=lambda text: job.check_cancelled())

    try:
        st.session_state.chat_job = ChatJob(session_id, model_name, prompt, work, MemoryMonitor.set_busy).start()
    except Exception as exc:
        st.session_state.busy = False
        st.session_state.last_error = f"Couldn't start this answer. {exc}"
        st.session_state.failed_prompt = prompt
    st.rerun()


if st.session_state.page == "Library":
    show_library()
elif st.session_state.page == "Settings":
    show_settings()
else:
    show_chat()

pending_dialog = st.session_state.get('active_dialog')
if pending_dialog:
    kind, payload = pending_dialog
    if kind == 'conversation':
        target = next((item for item in get_all_sessions() if item['id'] == payload), None)
        if target:
            conversation_dialog(target)
        else:
            close_dialog()
    elif kind == 'document':
        manage_document(payload)
    elif kind == 'preview':
        preview_document(payload)
    elif kind == 'sources':
        sources_dialog(payload['sources'], payload['question'])
