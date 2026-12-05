"""Loopback HTTP adapter for the existing Space workspace and desktop UI."""
from __future__ import annotations

import argparse
from contextlib import asynccontextmanager
from hashlib import sha256
from io import BytesIO
import logging
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import RLock, Thread
from time import perf_counter
from urllib.parse import unquote, urlsplit

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import FileResponse, HTMLResponse, JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
sys.path.insert(0, str(PROJECT))

import chat_history as history
import ingest
import rag_core
from agent_roles import AGENT_REQUEST_LOCK
from cancellable_chat import CancellableChatClient
from chat_intent import route_turn
from chat_jobs import ChatCancelled, ChatJob
from chat_uploads import index_attachments
from library_files import valid_filename
from research_workflow import _freshness_requested, _named_web_scope, _required_kinds, research_answer
from sdk_utils import MemoryMonitor, init_sdk, load_model
from source_connections import SourceStore, example_database

LOG = logging.getLogger(__name__)
MAX_FILE = 25 * 1024 * 1024
MAX_JSON = 64 * 1024
MODELS = {"qwen2.5-0.5b", "qwen2.5-1.5b", "phi-3.5-mini", "phi-4-mini"}
INTERNET_OUTAGE = re.compile(
    r"\b(?:without (?:an? |the )?internet(?: connection)?|(?:my |the )?internet (?:goes down|is down|"
    r"stops working|cuts out)|(?:an? |the )?internet outage)\b"
)
FAQ_FILLER = {"able", "continue", "function", "let", "run", "still", "work"}
REPLY_FIELDS = (
    "status", "answer_method", "timings", "answer_kind", "suggested_documents",
    "research_trace", "source_types", "warnings", "generation_note",
    "research_mode", "research_rounds", "stop_reason", "agentic_status", "tool_calls", "turn_action",
)


class LocalWorkspace:
    def __init__(self, folder: Path):
        self.folder = folder.resolve()
        history.HISTORY_DB = self.folder / "chat_history.db"
        ingest.DOCUMENTS_DIR = self.folder / "source_documents"
        ingest.DB_FILE = rag_core.DB_FILE = self.folder / "knowledge_base.db"
        ingest.DOCUMENTS_DIR.mkdir(parents=True, exist_ok=True)
        history.init_history_db()
        self.sources = SourceStore(self.folder / "connected_sources")
        self.jobs: dict[str, ChatJob] = {}
        self.errors: dict[str, str] = {}
        self.lock = RLock()
        self.source_lock = RLock()

    def settings(self):
        model = history.get_setting("chat_model", os.environ.get("RAG_CHAT_MODEL", "qwen2.5-1.5b"))
        return {
            "model": model if model in MODELS else "qwen2.5-1.5b",
            "answer_mode": history.get_setting("answer_mode", "grounded"),
            "agentic": history.get_setting("connected_research", "on") == "on",
        }

    def embedding(self):
        model = load_model(init_sdk(), rag_core.EMBEDDING_MODEL, "embedding model")
        return model.get_embedding_client()

    def documents(self):
        return ingest.get_library_status()

    def document_path(self, filename):
        if not filename or filename != Path(filename).name or "\\" in filename:
            raise HTTPException(400, "Choose a document from your library.")
        path = ingest.DOCUMENTS_DIR / valid_filename(filename)
        if path.is_symlink() or not path.is_file():
            raise HTTPException(404, "This document is unavailable.")
        return path

    def add_document(self, name, data):
        if name != Path(name).name or "\\" in name:
            raise ValueError("Choose a file with a valid filename.")
        file = BytesIO(data)
        file.name = name
        def embedding_for_upload():
            try:
                return self.embedding()
            except Exception as error:
                LOG.exception("Could not load the document indexing model")
                raise ValueError("The local indexing model could not start. Check the terminal, then try adding the file again.") from error

        with self.source_lock:
            return index_attachments([file], embedding_for_upload)[0]

    def remove_document(self, filename):
        with self.source_lock:
            path = self.document_path(filename)
            with TemporaryDirectory(prefix=".space-remove-", dir=ingest.DOCUMENTS_DIR) as staging:
                backup = Path(staging) / path.name
                path.rename(backup)
                try:
                    outcome = ingest.run_ingestion(None, target_file=filename, is_delete=True)
                    if outcome.get("status") != "ok":
                        raise ValueError(outcome.get("message", "Could not remove this document."))
                except Exception:
                    backup.rename(path)
                    raise

    def refresh_documents(self):
        with self.source_lock:
            result = ingest.run_ingestion(self.embedding())
            if result.get("status") != "ok":
                raise ValueError(result.get("message", "Could not refresh the document index."))
            return result.get("message", "Index updated.")

    def example(self):
        with self.source_lock:
            existing = next((row for row in self.sources.list("database") if row["name"] == "Space_example.sqlite"), None)
            return existing["id"] if existing else self.sources.add_database("Space_example.sqlite", example_database())

    def source_details(self, source_id):
        source = self.sources.get(source_id)
        if source["kind"] == "database":
            source["schema"] = self.sources.database_schema(source_id)
        else:
            content = source.get("content") or ""
            source["content"] = content[:30_000]
            source["truncated"] = bool(source["truncated"] or len(content) > 30_000)
        return source

    def mcp_config(self):
        return {"mcpServers": {"space": {"command": sys.executable, "args": [
            str(PROJECT / "space_mcp.py"), "--workspace", str(self.folder)
        ]}}}

    def require_chat(self, session_id):
        if not history.session_exists(session_id):
            raise HTTPException(404, "This chat no longer exists.")

    def reply(self, session_id, body):
        question = body.get("question")
        if not isinstance(question, str) or not 1 <= len(question.strip()) <= 5000:
            raise ValueError("Enter a question between 1 and 5,000 characters.")
        question = question.strip()
        settings = self.settings()
        mode = body.get("answer_mode", settings["answer_mode"])
        legacy_agentic = body.get("agentic")
        if "agentic" in body and type(legacy_agentic) is not bool:
            raise ValueError("Choose a valid research mode.")
        research_mode = body.get("research_mode", "auto" if legacy_agentic is None else
                                 "agentic" if legacy_agentic else "quick")
        scope = body.get("document")
        if mode not in ("grounded", "extractive") or research_mode not in ("auto", "agentic", "quick"):
            raise ValueError("Choose a valid answer style and research mode.")
        if scope is not None:
            if not isinstance(scope, str):
                raise ValueError("Choose one document from your library.")
            self.document_path(scope)
        document_filter = [scope] if scope else None

        with self.lock:
            self.require_chat(session_id)
            if session_id in self.jobs:
                raise HTTPException(409, "This chat already has a reply in progress.")
            old_messages = history.get_messages(session_id)
            if not old_messages or old_messages[-1]["role"] != "user" or old_messages[-1]["content"] != question:
                history.add_message(session_id, "user", question)
            self.errors.pop(session_id, None)
            model_name = settings["model"]
            work = lambda job: self.work(job, question, model_name, mode, research_mode, document_filter, old_messages)
            job = ChatJob(session_id, model_name, question, work, MemoryMonitor.set_busy)
            self.jobs[session_id] = job
            try:
                job.start()
            except Exception:
                del self.jobs[session_id]
                raise
            Thread(target=self.publish, args=(job,), name="space-save-reply", daemon=True).start()

    def work(self, job, question, model_name, mode, research_mode, document_filter, messages):
        client = None

        def chat_client():
            nonlocal client
            job.check_cancelled()
            if client is None:
                model = load_model(init_sdk(), model_name, "chat model")
                job.check_cancelled()
                client = CancellableChatClient(model, model.get_chat_client(), job)
            return client

        def embedding_client():
            job.check_cancelled()
            client = self.embedding()
            job.check_cancelled()
            return client

        def document_answer():
            with AGENT_REQUEST_LOCK:
                job.progress("Searching your documents…")
                embedding = embedding_client() if mode == "grounded" else None
                writer = chat_client() if mode == "grounded" else None
                return rag_core.answer_query(
                    question, embedding, writer, top_k=5, chat_history=messages,
                    document_filter=document_filter, answer_mode=mode,
                    stream_callback=lambda _text: job.check_cancelled(), include_chat=False,
                )

        def write_quick(evidence, source_type):
            retrieval = perf_counter() - started
            with AGENT_REQUEST_LOCK:
                job.progress("Writing and verifying your answer…")
                result = rag_core.answer_from_sources(
                    question, evidence, chat_client() if mode == "grounded" else None, mode,
                    max_attempts=1,
                )
            job.check_cancelled()
            result["timings"].update(retrieval=retrieval, total=perf_counter() - started)
            result.update(research_mode="quick", source_types=[source_type])
            return result

        started = perf_counter()
        job.progress("Understanding your message…")
        try:
            decision = route_turn(question, messages, chat_client())
        except ChatCancelled:
            raise
        except Exception:
            LOG.exception("The local model could not decide how to handle a chat turn")
            return rag_core._preflight_result(
                "I couldn’t interpret that message with the local model. Try sending it again.",
                "model_unavailable", method="none",
            )
        job.check_cancelled()
        if decision.action in ("reply", "clarify"):
            result = rag_core._preflight_result(
                decision.text, "clarification_needed" if decision.action == "clarify" else "assistant_help",
                method="direct", turn_action=decision.action,
            )
            result["timings"]["total"] = perf_counter() - started
            return result
        if decision.action == "follow_up":
            question = decision.text

        web_scope = _named_web_scope(question, self.sources)
        direct = None if web_scope else rag_core.preflight_query(
            question, document_filter, messages, include_chat=False,
        )
        needs_writer = mode == "grounded" and direct and direct.get("sources") and direct.get("answer_method") == "extractive"
        if direct is not None and not needs_writer:
            return direct

        connectors = self.sources.list(enabled_only=True)
        has_documents = any(doc["chunks"] for doc in self.documents())
        if not has_documents and not (connectors and (research_mode != "quick" or web_scope)):
            return {"answer": "Add a document, database, or web page in Library so I have a source to search.",
                    "status": "assistant_help", "answer_method": "direct", "sources": []}

        if research_mode == "auto" and not _freshness_requested(question):
            required = _required_kinds(question, {"document", "database", "web"})
            if not document_filter and web_scope and len(web_scope) == 1 and not required - {"web"}:
                job.progress("Searching the saved page…")
                lead = self.page_definition_evidence(question, web_scope)
                if lead:
                    result = write_quick([lead], "web")
                    if result["status"] == "answered":
                        return result
            if has_documents and not web_scope and not required - {"document"}:
                job.progress("Searching your documents…")
                faq = self.match_faq(question, document_filter)
                if faq:
                    answer = "\n\n".join(dict.fromkeys(passage["content"] for passage in faq))
                    result = rag_core._preflight_result(
                        answer, "answered", sources=faq, method="extractive",
                        answer_kind="faq", research_mode="quick", source_types=["document"],
                    )
                    result["timings"].update(retrieval=perf_counter() - started, total=perf_counter() - started)
                    return result
            if (mode == "extractive" and not web_scope and not required - {"document"}
                    and (document_filter or not connectors) and rag_core._short_answer_requested(question)):
                result = document_answer()
                if result["status"] == "answered":
                    result["research_mode"] = "quick"
                    return result

        if research_mode == "quick" and not web_scope:
            return document_answer()

        deep = research_mode != "quick"
        result = research_answer(
            question, self.sources, answer_mode=mode, document_filter=document_filter,
            chat_history=messages, research_mode="agentic" if deep else "classic",
            agent_client_factory=chat_client if deep else None,
            embedding_client_factory=embedding_client, max_rounds=3,
            chat_client_factory=chat_client if mode == "grounded" else None,
            progress_callback=job.progress, cancel_check=job.check_cancelled, include_chat=False,
        )
        result["timings"]["total"] = perf_counter() - started
        return result

    def match_faq(self, question, document_filter):
        normalized = rag_core._normalize_request(question).rstrip("؟")
        normalized = re.sub(r"^(?:hi|hey|hello)[,!.]\s*|^please\s+", "", normalized)
        questions = {}
        for row in rag_core._read_rows(document_filter):
            section = (row.get("section") or "").rstrip()
            if section.endswith(("?", "؟")):
                name = rag_core._normalize_request(section).rstrip("؟")
                questions.setdefault(name, []).append(row)

        matches = questions.get(normalized, [])
        if not matches:
            # For offline-use questions, require both the same topic in the
            # heading and full coverage of the requested features in the answer.
            # Unmatched conditions and other questions go to deeper research.
            topic = INTERNET_OUTAGE.sub("offline", re.sub(r"\bat home\b", "", normalized))
            requested = set(rag_core._tokens(topic)) - FAQ_FILLER
            if ("offline" in requested and len(requested) > 2
                    and rag_core._short_answer_requested(question)
                    and not re.search(r"\b(?:why|how|what if|not|never|versus|vs)\b|[؟?].+[؟?]", normalized)):
                candidates = []
                for name, rows in questions.items():
                    heading = set(rag_core._tokens(INTERNET_OUTAGE.sub("offline", name))) - FAQ_FILLER
                    if "offline" not in heading or not heading <= requested:
                        continue
                    answers = "\n".join(row["content"] for row in rows).casefold()
                    claims = re.split(r"(?<=[.!?])\s+|\n+", INTERNET_OUTAGE.sub("offline", answers))
                    offline_claims = " ".join(claim for claim in claims
                        if re.search(r"\boffline\b", claim)
                        and not re.search(r"\b(?:not|no|never|cannot|can't|requires?)\b", claim))
                    if offline_claims and requested <= heading | set(rag_core._tokens(offline_claims)):
                        candidates.append(rows)
                if len(candidates) == 1:
                    matches = candidates[0]
        if not matches or len({row["filename"] for row in matches}) != 1:
            return []
        passages = [passage for row in matches for passage in rag_core._passages(row)]
        if sum(len(passage["content"]) for passage in passages) > 3500:
            return []
        return passages

    def page_definition_evidence(self, question, web_scope):
        # Only short requests for a definition use the lead of a named page.
        # Questions about specific features, comparisons or fresh facts use research.
        normalized = rag_core._normalize_request(question).strip("؟")
        match = re.fullmatch(
            r"(?:(?:please |i need you to )?(?:tell me )?what is |(?:ما هو|ما هي|شو هو|شو هي|ايش هو|ايش هي) )"
            r"([^?؟!.,;:]+)", normalized)
        if not match or not 1 <= len(match[1].split()) <= 5 or re.search(
            r"\d|\b(?:and|or|vs|of|for|with|without|cost|price|features?|compare|سعر|مقارنة|مقابل)\b", match[1]
        ):
            return None
        search = self.sources.search_web(question, source_ids=web_scope, limit=1)
        if not search["sources"] or search.get("warnings"):
            return None
        source = search["sources"][0]
        title = re.split(r"\s+[—–|]\s+", source["filename"], maxsplit=1)[0]
        host = (urlsplit(source["url"]).hostname or "").removeprefix("www.").split(".")[0]
        brand = re.sub(r"(?:app|hq|online)$", "", host)
        subject = re.sub(r"^(?:the |app |website |تطبيق |موقع )+|(?: app| website| web page)$", "", match[1]).strip()
        if not subject or subject not in {title.casefold(), host, brand, source["filename"].casefold()}:
            return None
        lead = next((paragraph for paragraph in source["content"].split("\n\n")
                     if 70 <= len(paragraph) <= 800), None)
        if not lead:
            return None
        return {**source, "content": lead, "excerpt": lead}

    def publish(self, job):
        job.done.wait()
        with self.lock:
            session_id = job.session_id
            if self.jobs.get(session_id) is not job:
                return
            try:
                if not history.session_exists(session_id):
                    return
                snapshot = job.snapshot()
                if snapshot.state == "cancelled":
                    result = {"answer": "Stopped.", "status": "cancelled", "sources": []}
                elif snapshot.state == "complete":
                    result = snapshot.result
                else:
                    self.errors[session_id] = snapshot.error or "The local reply could not finish."
                    return
                metadata = {key: result[key] for key in REPLY_FIELDS if key in result}
                metadata["model"] = job.model_name
                history.add_message(session_id, "assistant", result["answer"], result.get("sources"), metadata)
            except Exception:
                LOG.exception("Could not persist a Space reply")
                self.errors[session_id] = "The reply could not be saved."
            finally:
                del self.jobs[session_id]

    def chat(self, session_id):
        with self.lock:
            self.require_chat(session_id)
            job = self.jobs.get(session_id)
            return {
                "messages": history.get_messages(session_id),
                "reply": job.snapshot().progress if job else None,
                "error": self.errors.get(session_id),
            }

    def stop(self, session_id):
        with self.lock:
            self.require_chat(session_id)
            job = self.jobs.get(session_id)
            if job:
                job.cancel()

    def delete(self, session_id):
        with self.lock:
            self.require_chat(session_id)
            history.delete_session(session_id)
            job = self.jobs.pop(session_id, None)
            if job:
                job.cancel()
            self.errors.pop(session_id, None)


async def limited_body(request, maximum):
    result = bytearray()
    async for chunk in request.stream():
        if len(result) + len(chunk) > maximum:
            raise HTTPException(413, "The request exceeds the size limit.")
        result.extend(chunk)
    return bytes(result)


async def json_body(request):
    import json
    try:
        data = json.loads(await limited_body(request, MAX_JSON))
    except (ValueError, UnicodeError) as exc:
        raise HTTPException(400, "Send a valid JSON object.") from exc
    if not isinstance(data, dict):
        raise HTTPException(400, "Send a valid JSON object.")
    return data


async def upload(request):
    filename = unquote(request.headers.get("x-space-filename", ""))
    if not filename or len(filename) > 180 or any(ord(char) < 32 for char in filename):
        raise ValueError("Choose a file with a valid filename.")
    return filename, await limited_body(request, MAX_FILE)


def create_app(folder=PROJECT):
    local = LocalWorkspace(Path(folder))

    @asynccontextmanager
    async def lifespan(_app):
        MemoryMonitor.start()
        try:
            yield
        finally:
            with local.lock:
                for job in local.jobs.values():
                    job.cancel()

    async def state(_request):
        return JSONResponse(await run_in_threadpool(lambda: {
            "settings": local.settings(), "chats": history.get_all_sessions(),
            "documents": local.documents(), "sources": local.sources.list(),
        }))

    async def chats(_request):
        return JSONResponse(await run_in_threadpool(history.get_all_sessions))

    async def new_chat(_request):
        return JSONResponse({"id": await run_in_threadpool(history.create_session, local.settings()["model"])}, status_code=201)

    async def chat(request):
        session_id = request.path_params["id"]
        if request.method == "DELETE":
            await run_in_threadpool(local.delete, session_id)
            return JSONResponse({"deleted": True})
        return JSONResponse(await run_in_threadpool(local.chat, session_id))

    async def answer(request):
        body = await json_body(request)
        await run_in_threadpool(local.reply, request.path_params["id"], body)
        return JSONResponse({"accepted": True}, status_code=202)

    async def stop(request):
        await run_in_threadpool(local.stop, request.path_params["id"])
        return JSONResponse({"stopping": True})

    async def documents(request):
        if request.method == "GET":
            return JSONResponse(await run_in_threadpool(local.documents))
        name, data = await upload(request)
        filename = await run_in_threadpool(local.add_document, name, data)
        return JSONResponse({"filename": filename}, status_code=201)

    async def document(request):
        name = request.path_params["name"]
        if request.method == "DELETE":
            await run_in_threadpool(local.remove_document, name)
            return JSONResponse({"deleted": True})
        path = local.document_path(name)
        text = await run_in_threadpool(ingest.read_document, path)
        return JSONResponse({"text": text[:30_000], "truncated": len(text) > 30_000})

    async def download(request):
        path = local.document_path(request.path_params["name"])
        return FileResponse(path, filename=path.name, media_type="application/octet-stream")

    async def refresh_index(_request):
        return JSONResponse({"message": await run_in_threadpool(local.refresh_documents)})

    async def sources(_request):
        return JSONResponse(await run_in_threadpool(local.sources.list))

    async def add_database(request):
        name, data = await upload(request)
        identifier = await run_in_threadpool(local.sources.add_database, name, data)
        return JSONResponse({"id": identifier}, status_code=201)

    async def add_example(_request):
        return JSONResponse({"id": await run_in_threadpool(local.example)}, status_code=201)

    async def add_web(request):
        body = await json_body(request)
        url = body.get("url")
        if not isinstance(url, str) or not url or len(url) > 2048:
            raise ValueError("Enter a public HTTPS URL.")
        identifier = await run_in_threadpool(local.sources.add_web, url)
        return JSONResponse({"id": identifier}, status_code=201)

    async def source(request):
        identifier = request.path_params["id"]
        if request.method == "DELETE":
            await run_in_threadpool(local.sources.remove, identifier)
            return JSONResponse({"deleted": True})
        if request.method == "PATCH":
            body = await json_body(request)
            enabled = body.get("enabled")
            if type(enabled) is not bool:
                raise ValueError("Choose whether to use this source in answers.")
            await run_in_threadpool(local.sources.get, identifier)
            await run_in_threadpool(local.sources.set_enabled, identifier, enabled)
            return JSONResponse({"enabled": enabled})
        return JSONResponse(await run_in_threadpool(local.source_details, identifier))

    async def query(request):
        body = await json_body(request)
        sql = body.get("sql")
        if not isinstance(sql, str):
            raise ValueError("Enter a read-only SQL query.")
        return JSONResponse(await run_in_threadpool(local.sources.database_query, request.path_params["id"], sql))

    async def refresh_web(request):
        await run_in_threadpool(local.sources.refresh_web, request.path_params["id"])
        return JSONResponse({"refreshed": True})

    async def mcp(_request):
        return JSONResponse(local.mcp_config())

    async def http_error(_request, exc):
        return JSONResponse({"error": exc.detail}, status_code=exc.status_code)

    async def input_error(_request, exc):
        return JSONResponse({"error": str(exc)}, status_code=400)

    frontend = HERE / "dist"
    digest = sha256()
    for path in sorted(frontend.iterdir()):
        if path.suffix in {".html", ".js", ".css"}:
            digest.update(path.name.encode())
            digest.update(path.read_bytes())
    revision = digest.hexdigest()[:12]
    static_files = StaticFiles(directory=frontend, html=True)

    async def welcome_page(_request):
        page = (frontend / "index.html").read_text(encoding="utf-8")
        page = page.replace('src="app.js"', f'src="/ui/{revision}/app.js"')
        page = page.replace('href="styles.css"', f'href="/ui/{revision}/styles.css"')
        return HTMLResponse(page, headers={"Cache-Control": "no-store"})

    app = Starlette(lifespan=lifespan, exception_handlers={HTTPException: http_error, ValueError: input_error}, routes=[
        Route("/api/state", state),
        Route("/api/chats", chats),
        Route("/api/chats", new_chat, methods=["POST"]),
        Route("/api/chats/{id}", chat, methods=["GET", "DELETE"]),
        Route("/api/chats/{id}/reply", answer, methods=["POST"]),
        Route("/api/chats/{id}/stop", stop, methods=["POST"]),
        Route("/api/documents", documents, methods=["GET", "POST"]),
        Route("/api/documents/refresh", refresh_index, methods=["POST"]),
        Route("/api/documents/{name}/download", download),
        Route("/api/documents/{name}", document, methods=["GET", "DELETE"]),
        Route("/api/sources", sources),
        Route("/api/sources/database", add_database, methods=["POST"]),
        Route("/api/sources/example", add_example, methods=["POST"]),
        Route("/api/sources/web", add_web, methods=["POST"]),
        Route("/api/sources/{id}", source, methods=["GET", "PATCH", "DELETE"]),
        Route("/api/sources/{id}/query", query, methods=["POST"]),
        Route("/api/sources/{id}/refresh", refresh_web, methods=["POST"]),
        Route("/api/mcp", mcp),
        Route("/", welcome_page),
        Route("/index.html", welcome_page),
        Mount("/ui/{revision}", static_files),
        Mount("/", static_files),
    ])

    async def local_only(request, call_next):
        if request.url.path.startswith("/api/"):
            if request.method not in {"GET", "HEAD", "OPTIONS"}:
                host = request.headers.get("host")
                if request.headers.get("x-space-request") != "workspace" or (
                    request.headers.get("origin") not in (None, f"http://{host}")
                ):
                    return JSONResponse({"error": "Open this workspace locally to make changes."}, status_code=403)
            response = await call_next(request)
            response.headers["Cache-Control"] = "no-store"
        else:
            response = await call_next(request)
            if request.url.path.endswith((".js", ".css")):
                response.headers["Cache-Control"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    app.add_middleware(BaseHTTPMiddleware, dispatch=local_only)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    return app


if __name__ == "__main__":
    import uvicorn

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8502)
    parser.add_argument("--workspace", type=Path, default=PROJECT)
    args = parser.parse_args()
    uvicorn.run(create_app(args.workspace), host="127.0.0.1", port=args.port, proxy_headers=False)
