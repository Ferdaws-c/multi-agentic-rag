"""AI-directed, bounded multi-agent research over real MCP source tools.

The explicit classic mode retains the earlier fixed-rule, model-free workflow.
Agentic mode never silently substitutes that workflow for failed AI decisions.
"""
from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass
import json
import re
import sqlite3
import time
import unicodedata
from urllib.parse import urlsplit

from mcp import Client

from agent_roles import AGENT_REQUEST_LOCK, AgentResponseError, AgentRoles, ResearchPlan
from rag_core import answer_from_sources, expand_query, preflight_query, _tokens
from source_connections import SourceStore, search_terms
from space_mcp import build_server


@dataclass(frozen=True)
class ResearchTask:
    agent: str
    tool: str
    arguments: dict


def plan_research(question: str, store: SourceStore, document_filter=None, chat_history=None) -> list[ResearchTask]:
    """Plan bounded source work; only explicitly enabled connectors participate."""
    if _named_web_scope(question, store) is not None and not (
            _required_kinds(question, {"document", "database", "web"}) & {"document", "database"}):
        return [ResearchTask("Web specialist", "web_search", {"query": question, "limit": 5})]
    tasks = [ResearchTask("Document specialist", "document_search", {
        "query": expand_query(question, chat_history), "focus_query": question,
        "document_filter": document_filter, "limit": 5,
    })]
    kinds = {source["kind"] for source in store.list(enabled_only=True)}
    explicit_database = bool(re.search(r"\b(?:database|sqlite|sql)\b", question, re.I))
    multiple_sources = bool(re.search(r"\b(?:compare|documents?|files?|web|website|online|across|combine|both)\b", question, re.I))
    database_intent = explicit_database
    if "database" in kinds and not multiple_sources:
        terms = search_terms(question)
        for source in store.list("database", enabled_only=True):
            try:
                schema = store.database_schema(source["id"])
            except (ValueError, sqlite3.Error, OSError):
                continue
            for table in schema["tables"]:
                table_terms = set(_tokens(table["table"].replace("_", " ")))
                columns = set().union(*(set(_tokens(column["name"].replace("_", " "))) for column in table["columns"]))
                if re.search(r"\b(?:how many|count|number of)\b", question, re.I) and terms <= table_terms | {"count", "number"}:
                    database_intent = True
                if terms & columns & {"stock", "inventory", "sku", "revenue", "price", "salary"}:
                    database_intent = True
    if database_intent and "database" in kinds and not multiple_sources:
        return [ResearchTask("Database specialist", "database_search", {"query": question, "limit": 5})]
    for kind, agent, tool in (("database", "Database specialist", "database_search"), ("web", "Web specialist", "web_search")):
        if kind in kinds:
            tasks.append(ResearchTask(agent, tool, {"query": question, "limit": 5}))
    return tasks


async def _retrieve(server, tasks: list[ResearchTask]) -> list[dict]:
    async with Client(server, read_timeout_seconds=20) as client:
        # Discovery is real MCP, and tool calls receive SDK schema validation.
        catalog = await client.list_tools()
        available = {tool.name for tool in catalog.tools}

        async def run(task):
            started = time.perf_counter()
            try:
                if task.tool not in available:
                    raise ValueError("This source tool is not available.")
                async with asyncio.timeout(20):
                    result = await client.call_tool(task.tool, task.arguments)
                if result.is_error:
                    raise ValueError(" ".join(block.text for block in result.content if getattr(block, "type", "") == "text"))
                payload = result.structured_content
                if not isinstance(payload, dict) or not isinstance(payload.get("sources"), list):
                    raise ValueError("The source tool returned an invalid evidence response.")
                sources = [source for source in payload["sources"] if isinstance(source, dict)
                           and isinstance(source.get("content"), str) and isinstance(source.get("filename"), str)]
                warnings = payload.get("warnings") or []
                status = "partial" if warnings and sources else "error" if warnings else "complete" if sources else "no_matches"
                return {"agent": task.agent, "tool": task.tool, "status": status,
                        "sources": sources, "evidence_count": len(sources),
                        "detail": "; ".join(map(str, warnings)) if warnings else f"Found {len(sources)} relevant source passage(s).",
                        "elapsed_ms": round((time.perf_counter() - started) * 1000)}
            except Exception as exc:
                return {"agent": task.agent, "tool": task.tool, "status": "error", "sources": [],
                        "evidence_count": 0, "detail": str(exc), "elapsed_ms": round((time.perf_counter() - started) * 1000)}

        return await asyncio.gather(*(run(task) for task in tasks))


def _evidence_identity(source: dict) -> tuple:
    """Deduplicate repeated retrievals without erasing distinct provenance.

    Equal result text can come from different SQL conditions or versions of a
    page. Those are separate receipts an evaluator needs to assess a retry.
    Runtime scores and assigned evidence IDs do not establish source identity.
    """
    kind = source.get("source_type", "document")
    identity = (kind, source.get("filename"), source.get("content"), source.get("source_id"))
    if kind == "database":
        parameters = json.dumps(source.get("parameters") or [], sort_keys=True,
                                ensure_ascii=False, separators=(",", ":"), default=str)
        return identity + (source.get("sql"), parameters)
    if kind == "web":
        return identity + (source.get("url"), source.get("fetched_at"))
    return identity + (source.get("page"), source.get("section"), source.get("chunk_index"))


def review_evidence(outputs: list[dict], limit=6) -> list[dict]:
    """Deduplicate, balance source types, and bound the writer's evidence budget."""
    buckets = [list(output["sources"]) for output in outputs]
    seen, selected = set(), []
    while any(buckets) and len(selected) < limit:
        for bucket in buckets:
            if not bucket:
                continue
            source = bucket.pop(0)
            identity = _evidence_identity(source)
            if identity in seen or not source["content"].strip():
                continue
            seen.add(identity)
            selected.append(source)
            if len(selected) == limit:
                break
    return selected


def _classic_answer(question: str, store: SourceStore, chat_client=None, answer_mode="extractive",
                    document_filter=None, chat_history=None, progress_callback=None, chat_client_factory=None) -> dict:
    """Run specialist agents concurrently over MCP and preserve each source's origin."""
    started = time.perf_counter()
    if not str(question).strip() or len(question) > 5000:
        raise ValueError("Enter a question between 1 and 5,000 characters.")
    direct = preflight_query(question, document_filter, chat_history)
    if direct is not None:
        return _write_preflight(question, direct, answer_mode, chat_client, chat_client_factory)
    tasks = plan_research(question, store, document_filter, chat_history)
    trace = [{"agent": "Research planner", "status": "complete", "detail": "Selected " + ", ".join(task.agent.lower() for task in tasks) + ".", "elapsed_ms": 0}]
    if progress_callback:
        progress_callback("Searching documents, databases and saved web pages…")
    web_scope = _named_web_scope(question, store)
    outputs = asyncio.run(_retrieve(build_server(store, web_source_ids=web_scope), tasks))
    trace.extend({key: value for key, value in output.items() if key != "sources"} for output in outputs)
    sources = review_evidence(outputs)
    retrieval_time = time.perf_counter() - started
    trace.append({"agent": "Evidence reviewer", "status": "complete" if sources else "no_matches",
                  "detail": f"Kept {len(sources)} distinct passages with provenance. Match scores measure relevance, not truth.", "elapsed_ms": 0})
    if progress_callback:
        progress_callback("Checking the evidence and preparing your answer…")
    generation_note = None
    if sources and answer_mode != "extractive" and chat_client is None and chat_client_factory:
        try:
            chat_client = chat_client_factory()
        except Exception as exc:
            generation_note = f"Local AI unavailable ({type(exc).__name__})."
    result = answer_from_sources(question, sources, chat_client, answer_mode, quote_all=True)
    if generation_note:
        result["generation_note"] = generation_note
    errors = [output["detail"] for output in outputs if output["status"] in {"error", "partial"}]
    if not sources:
        result["answer"] = "I couldn't find enough information in the enabled sources to answer that. Try a more specific question, add a source, or refresh a saved web page."
        if errors:
            result["status"] = "source_error"
            result["answer"] += " One or more sources could not be searched; see the research steps below."
    trace.append({"agent": "Answer writer", "status": "complete", "detail":
                  "Local AI answer passed the grounding checks." if result["answer_method"] == "generated" else
                  "Showing explicitly requested quotes." if sources and answer_mode == "extractive" else
                  "No verified AI answer was generated; evidence remains in the source viewer.",
                  "elapsed_ms": round(result["timings"]["generation"] * 1000)})
    result.update(research_trace=trace, answer_kind="research", warnings=errors,
                  source_types=sorted({source.get("source_type", "document") for source in sources}))
    result["timings"]["retrieval"] = retrieval_time
    result["timings"]["total"] = time.perf_counter() - started
    return result


class ResearchLimit(RuntimeError):
    """A bounded run reached its between-step time or MCP call budget."""


def _step(trace, agent, detail, *, round_number=0, source="system", status="complete", **extra):
    trace.append({"agent": agent, "detail": str(detail)[:1600], "round": round_number,
                  "decision_source": source, "status": status, "elapsed_ms": 0, **extra})


def _required_kinds(question, available):
    """Recognize source instructions without turning subject words into scope.

    For example, SQL can be the topic of an uploaded PDF; it does not by itself
    require a connected database. This guard constrains model decisions, never
    constructs research tasks or searches on the model's behalf.
    """
    patterns = {"document": r"(?:documents?|files?|pdfs?)", "database": r"(?:databases?|sqlite)",
                "web": r"(?:web(?:\s+pages?)?|websites?|internet|online|webpages?)"}
    source_word = "(?:" + "|".join(patterns.values()) + ")"
    # A prohibition is not a positive coverage requirement. Enabled-source
    # switches remain the authoritative tool scope; this only parses requests.
    question = re.sub(r"\b(?:do not|don't|dont|never|without|avoid|exclude|no)\s+"
                      r"(?:(?:use|using|search|query|check|read|consult|include|any|the|my|connected|enabled|saved)\s+){0,5}"
                      + source_word + r"\b", "", question, flags=re.I)
    if re.search(r"\b(?:all|every) (?:my |the )?(?:connected |enabled )?sources\b", question, re.I):
        return set(available)
    relation = (r"\b(?:from|in|on|using|use|search|query|check|read|consult|according to|based on|within|across)\s+"
                r"(?:(?:all|both|my|the|your|our|connected|enabled|saved|uploaded|indexed|this|that|these|those|existing|original)\s+){0,5}")
    requested = {kind for kind, pattern in patterns.items()
                 if re.search(relation + pattern + r"\b", question, re.I)}
    # Named sources can sit between a strong source relation and its kind:
    # "according to the saved Example Domain web page".
    requested |= {kind for kind, pattern in patterns.items()
                  if re.search(r"\b(?:according to|based on|from)\s+[^,.!?;:\n]{0,65}?\b" + pattern + r"\b", question, re.I)}
    mentioned = {kind for kind, pattern in patterns.items() if re.search(r"\b" + pattern + r"\b", question, re.I)}
    if len(mentioned) > 1 and re.search(r"\b(?:compare|across|combine|both|all (?:three )?source types)\b", question, re.I):
        requested |= mentioned
    # Preserve explicitly coordinated source lists, e.g. "use documents and
    # databases", without treating "SQL and Python in this document" as one.
    if requested and re.search(r"\b" + source_word + r"\s+(?:and|or|,)\s+(?:the |saved |connected )?" + source_word + r"\b", question, re.I):
        requested |= mentioned
    return requested


def _freshness_requested(question):
    # An explicit prohibition takes priority over words such as "current".
    deny = r"\b(?:do not|don't|dont|never|without|no)\b[^.!?;]{0,65}\b(?:refresh|fetch|network|internet|online|browse|browsing)\b|\b(?:offline|cached|saved)[ -]only\b|\b(?:only|just) (?:use |search )?(?:the )?(?:cached|saved)\b"
    return not re.search(deny, question, re.I) and bool(re.search(
        r"\b(?:latest|current|refresh|fresh|updated|up.to.date|today)\b", question, re.I))


def _named_web_scope(question, store):
    """Honor an explicitly named connected page before exposing MCP tools.

    This conservative source constraint is a rule, not a research decision.
    Titles, title prefixes before a tagline, and exact stored hostnames identify
    sources. English and Arabic page labels are supported. Disabled matches
    remain in the scope so they cannot silently fall back to another page.
    """
    def normalize(value):
        value = unicodedata.normalize("NFKC", str(value)).casefold()
        value = "".join(char for char in value if unicodedata.category(char) != "Mn" and char != "ـ")
        value = value.translate(str.maketrans("أإآى", "اااي"))
        return " ".join(re.findall(r"\w+", value))

    clauses = re.split(r"[;!?؛؟\n]+|\.(?=\s|$)", question)
    selected = []
    for source in store.list("web"):
        titles = {normalize(source["name"]), normalize(re.split(r"\s+[—–|]\s+", source["name"], maxsplit=1)[0])}
        titles = {title for title in titles if len(title) >= 3}
        patterns = []
        for title in titles:
            # Users name the subject directly ("What's Acme?") without having
            # to say "the Acme website". Keep whole-word and negation checks.
            if " " not in title and re.search(r"\s+[—–|]\s+", source["name"]):
                patterns.append(r"\b" + re.escape(title) + r"\b(?!\s+اخر\b)")
            patterns.append(r"\b" + re.escape(title) + r"\s+(?:web page|webpage|website|page)\b|"
                            r"\bwebsite\s+" + re.escape(title) + r"(?=$|\s+(?:is|for|to|and)\b)|"
                            r"\b(?:موقع|صفحة|صفحه)\s+" + re.escape(title) +
                            r"(?=$|\s+(?:المحفوظ|المتصل|في|من|و|ما|هو|هي|عن|على)\b)")
        host = (urlsplit(source.get("url") or "").hostname or "").removeprefix("www.")
        brand = host.split(".")[0]
        aliases = {brand, re.sub(r"(?:app|hq|online)$", "", brand)} - {"example", "docs", "help", "support", "blog", "www"}
        # A brand alias is a word in the user's prose, never a fragment of
        # another URL or hostname. Exact hostname matching happens below.
        raw_prose = re.sub(r"(?:https?://\S+|\S*\.[A-Za-z]{2,}\S*)", " ", question)
        prose = normalize(raw_prose)
        aliases = {alias for alias in aliases if re.search(r"\b" + re.escape(alias) + r"\b", prose)}
        patterns.extend(r"\b" + re.escape(alias) + r"\b" for alias in aliases if len(alias) >= 4)
        for raw_clause in clauses:
            text = normalize(raw_clause)
            matches = [match.span() for pattern in patterns for match in re.finditer(pattern, text)]
            for url in (source.get("url"), source.get("resolved_url")):
                host = (urlsplit(url or "").hostname or "").removeprefix("www.")
                if host:
                    # Match the actual hostname, never a substring of another
                    # domain. Locate normalized spans for the same negation checks.
                    for match in re.finditer(r"(?<![\w./:@-])(?:https?://)?(?:www\.)?" + re.escape(host) + r"(?![\w-]|\.\w)", raw_clause, re.I):
                        prefix = normalize(raw_clause[:match.start()])
                        start = len(prefix) + bool(prefix)
                        end = len(normalize(raw_clause[:match.end()]))
                        matches.append((start, end))
            for start, end in matches:
                prefix, suffix = text[:start].strip(), text[end:]
                if re.search(r"\b(?:not|don t|dont|never|without|avoid|exclude)\s+"
                             r"(?:(?:use|using|search|searching|read|reading|consult|consulting|check|checking)\s+)?"
                             r"(?:(?:the|my|saved|connected|website|page)\s*)*$", prefix + " "):
                    continue
                if re.search(r"(?:\bلا\s+(?:تستخدم|تستعمل|تقرا|تبحث)|\b(?:بدون|تجنب|استبعد))\s*"
                             r"(?:(?:موقع|صفحة|صفحه|المحفوظ|المتصل)\s*)*$", prefix + " "):
                    continue
                if re.match(r"\s+(?:(?:means? |mentioned |described )?in (?:this|the uploaded|my uploaded) (?:pdf|document|file)\b|"
                            r"(?:المذكور|المذكورة)\s+في\s+(?:الملف|المستند)\b)", suffix):
                    continue
                selected.append(source["id"])
                break
            if source["id"] in selected:
                break
    return selected if selected else None


def _named_document_scope(question, documents):
    return [name for name in documents if re.search(
        r"(?<![\w/.-])" + re.escape(name) + r"(?![\w-]|\.\w)", question, re.I)]


def _named_database_scope(question, store):
    sources = store.list("database")
    names = _named_document_scope(question, [source["name"] for source in sources])
    return [source["id"] for source in sources if source["name"] in names] or None


def _exclusive_document_request(question, documents):
    return any(re.search(r"\b(?:use\s+only|only\s+use|using\s+only|search\s+only|read\s+only|solely\s+from)\s+"
                         r"(?:the\s+)?" + re.escape(name) + r"(?!\w)", question, re.I)
               for name in documents)


def _missing_measurement(question, sources):
    """A duration request cannot be satisfied by passages without durations."""
    if not re.search(r"\b(?:durations?|how long|warranty (?:periods?|length)|time (?:periods?|limits?))\b", question, re.I):
        return False
    text = " ".join(source.get("content", "") for source in sources)
    return not re.search(r"\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|ninety)\s*[-–]?\s*"
                         r"(?:years?|months?|weeks?|days?|hours?|minutes?|seconds?)\b", text, re.I)


def _catalog_matches(question, catalog):
    """Ground source coverage in real names/topics/schema, not answer templates.

    These are minimum coverage checks. Models still choose search terms,
    read-only queries, evidence and prose. No table, field or result is assumed.
    """
    terms = set(_tokens(expand_query(question)))
    schema_terms, numeric_columns = set(), set()
    for schema in catalog.get("schemas", {}).values():
        for table in schema.get("tables", []):
            schema_terms.update(_tokens(table["table"].replace("_", " ")))
            for column in table.get("columns", []):
                schema_terms.update(_tokens(column["name"].replace("_", " ")))
                if re.search(r"INT|REAL|NUM|FLOAT|DOUBLE|DECIMAL", str(column.get("type", "")), re.I):
                    numeric_columns.add(column["name"])
    analytic = bool(re.search(r"\b(?:how many|count|number of|total|average|sum|most|least|highest|lowest|top|bottom)\b", question, re.I))
    ranking = bool(re.search(r"\b(?:most|least|highest|lowest)\b", question, re.I) and
                   re.search(r"\b(?:item|items|product|products|record|records)\b", question, re.I))
    if analytic and ((terms & schema_terms) or (ranking and numeric_columns)):
        return {"database"}
    # Filenames are strong topic labels, unlike common product names repeated
    # throughout manuals. Do not let common words like 'guide' select a source.
    generic = {"txt", "pdf", "docx", "md", "guide", "manual", "readme", "document", "file"}
    named_topics = set().union(*(set(_tokens(name.replace("_", " "))) - generic
                                for name in catalog.get("documents", []))) if catalog.get("documents") else set()
    for topics in catalog.get("document_topics", {}).values():
        named_topics.update(_tokens(" ".join(topics)))
    competing = set().union(*(set(_tokens(source.get("name", ""))) for source in catalog.get("connections", []))) if catalog.get("connections") else set()
    named_topics -= competing
    if terms & named_topics:
        return {"document"}
    return set()


def _empty_research(answer, status="insufficient_evidence"):
    return {"answer": answer, "sources": [], "status": status, "answer_method": "none",
            "timings": {"retrieval": 0.0, "generation": 0.0, "total": 0.0}}


def _write_preflight(question, direct, answer_mode, client=None, factory=None):
    if answer_mode != "extractive" and direct.get("sources") and direct.get("answer_method") == "extractive":
        if client is None and factory:
            try:
                client = factory()
            except Exception as exc:
                direct["generation_note"] = f"Local AI unavailable ({type(exc).__name__})."
        direct.update(answer_from_sources(question, direct["sources"], client, answer_mode))
    return direct


async def _agentic_research(question, store, roles, document_filter, chat_history,
                            progress_callback, embedding_client_factory, max_rounds,
                            max_tool_calls, time_budget_seconds, started, cancel_check=None):
    trace, warnings, pool, seen_actions = [], [], [], set()
    current_role = "MCP connection"
    counter, rounds, assessment, missing_information = 0, 0, None, []
    required = set()
    stop_reason = "round_limit"
    web_scope = _named_web_scope(question, store)
    if web_scope is None and chat_history and re.search(r"\b(?:it|its|they|their|that|those|this|them)\b", question, re.I):
        web_scope = _named_web_scope(expand_query(question, chat_history), store)
    database_scope = _named_database_scope(question, store)
    server_options = {"embedding_client_factory": embedding_client_factory, "read_small_documents": True}
    from rag_core import _read_rows
    named_documents = _named_document_scope(question, {r["filename"] for r in _read_rows(document_filter)})
    if named_documents:
        server_options["document_names"] = named_documents
    if database_scope is not None:
        server_options["database_source_ids"] = database_scope
        names = [source["name"] for source in store.list("database") if source["id"] in database_scope]
        if _exclusive_document_request(question, names):
            server_options["document_names"] = []
            server_options["web_source_ids"] = []
        _step(trace, "Source scope", "Restricted database tools to the database explicitly named in the question.",
              source="rule", source_ids=database_scope)
    if web_scope is not None:
        server_options["web_source_ids"] = web_scope
        _step(trace, "Source scope", "Restricted web tools to the connected pages explicitly named in the question.",
              source="rule", source_ids=web_scope)
    server = build_server(store, **server_options)

    def check_budget():
        if cancel_check:
            cancel_check()
        if time.perf_counter() - started >= time_budget_seconds:
            raise ResearchLimit("time_budget")

    def notify(message):
        if progress_callback:
            progress_callback(message)

    async with Client(server, read_timeout_seconds=20) as client:
        discovered = {tool.name for tool in (await client.list_tools()).tools}
        _step(trace, "MCP connection", f"Discovered {len(discovered)} source tools through MCP.", source="tool")

        async def call(tool, arguments, round_number=0, agent="MCP source tool"):
            nonlocal counter
            check_budget()
            if counter >= max_tool_calls:
                raise ResearchLimit("tool_budget")
            if tool not in discovered:
                raise ValueError("The requested tool was not discovered through MCP.")
            counter += 1
            before = time.perf_counter()
            try:
                async with asyncio.timeout(20):
                    response = await client.call_tool(tool, arguments)
                if response.is_error:
                    raise ValueError(" ".join(block.text for block in response.content if getattr(block, "type", "") == "text"))
                payload = response.structured_content
                if not isinstance(payload, dict):
                    raise ValueError("The MCP tool returned no structured result.")
                notes = [str(note) for note in payload.get("warnings", [])]
                warnings.extend(notes)
                _step(trace, agent, "; ".join(notes) if notes else "MCP tool completed.",
                      round_number=round_number, source="tool", status="partial" if notes else "complete",
                      tool=tool, arguments=arguments, evidence_count=len(payload.get("sources", [])),
                      retrieval_mode=payload.get("retrieval_mode"),
                      retrieval_query=payload.get("retrieval_query"),
                      source_scope=payload.get("source_scope"), scoped=payload.get("scoped"),
                      elapsed_ms=round((time.perf_counter() - before) * 1000))
                return payload
            except ResearchLimit:
                raise
            except Exception as exc:
                detail = str(exc)[:1200]
                warnings.append(detail)
                _step(trace, agent, detail, round_number=round_number, source="tool", status="error",
                      tool=tool, arguments=arguments, evidence_count=0,
                      elapsed_ms=round((time.perf_counter() - before) * 1000))
                return {"sources": [], "error": detail}

        try:
            catalog_payload = await call("list_sources", {})
            if "error" in catalog_payload:
                raise AgentResponseError("Source discovery failed: " + catalog_payload["error"])
            documents = catalog_payload.get("documents", [])
            named_documents = _named_document_scope(question, documents)
            exclusive_document = _exclusive_document_request(question, named_documents)
            if named_documents:
                documents = named_documents
            if document_filter is not None:
                documents = [name for name in documents if name in document_filter]
            connections = [source for source in catalog_payload.get("connections", []) if source.get("enabled")]
            if exclusive_document:
                connections = []
                _step(trace, "Source scope", "Only the document explicitly requested by the user is available to the research agents.",
                      source="rule", document_names=documents)
            available = (["document"] if documents else []) + sorted({source["kind"] for source in connections})
            catalog = {"documents": documents, "connections": connections, "available_specialists": available,
                       "document_topics": {name: topics for name, topics in catalog_payload.get("document_topics", {}).items()
                                           if name in documents},
                       "schemas": {}, "allow_web_refresh": _freshness_requested(question),
                       "research_question": question}
            required = _required_kinds(question, available)
            if named_documents:
                required.add("document")
            if database_scope is not None:
                required.add("database")
            if web_scope is not None:
                required.add("web")
            catalog["required_specialists"] = sorted(required & set(available))
            if not available:
                return {"trace": trace, "warnings": warnings, "sources": [], "rounds": 0,
                        "stop_reason": "no_sources", "sufficient": False, "tool_calls": counter}
            # Schema discovery is metadata, not a query decision. The planner
            # must see real table/column names BEFORE choosing a specialist.
            # Reserve calls for research and never invent schema from filenames.
            for source in [s for s in connections if s["kind"] == "database" and
                           (document_filter is None or "database" in required)][:max(0, min(3, max_tool_calls - counter - 2))]:
                schema = await call("database_schema", {"source_id": source["id"]})
                if "error" not in schema:
                    catalog["schemas"][source["id"]] = schema
            if not required:
                matched = _catalog_matches(question, catalog) & set(available)
                if matched:
                    required |= matched
                    catalog["required_specialists"] = sorted(required)
                    _step(trace, "Catalog coverage", "The question matches indexed document topics or live table columns; "
                          "require evidence from " + ", ".join(sorted(matched)) + ".", source="rule",
                          required_source_types=sorted(matched))
            feedback, followup_plan = {}, None
            for round_number in range(1, max_rounds + 1):
                check_budget()
                rounds = round_number
                notify(f"Research round {round_number}/{max_rounds}: " +
                       ("following the evaluator’s next searches…" if followup_plan else "planning source searches…"))
                before = time.perf_counter()
                current_role = "Research planner"
                if followup_plan is not None:
                    plan, followup_plan = followup_plan, None
                    _step(trace, "Research coordinator", "Running the evidence evaluator’s proposed follow-up tasks.",
                          round_number=round_number, tasks=[asdict(task) for task in plan.tasks],
                          requested_by="Evidence evaluator")
                else:
                    planning_catalog = catalog
                    if round_number == 1 and len(required) == 1:
                        planning_catalog = {**catalog, "available_specialists": sorted(required)}
                    plan = roles.plan(question, planning_catalog, chat_history, feedback)
                    _step(trace, "Research planner", plan.reason, round_number=round_number, source="model",
                          tasks=[asdict(task) for task in plan.tasks], elapsed_ms=round((time.perf_counter() - before) * 1000))
                actions, role_errors = [], []
                for task in plan.tasks:
                    check_budget()
                    notify(f"Research round {round_number}/{max_rounds}: " +
                           task.specialist + " researcher is preparing a source query…")
                    if task.specialist == "database" and not catalog["schemas"]:
                        # Inspect schemas only after the AI selects database work.
                        # Reserve enough calls for the planned source actions.
                        schema_slots = max(0, max_tool_calls - counter - len(plan.tasks))
                        for source in [s for s in connections if s["kind"] == "database"][:schema_slots]:
                            schema = await call("database_schema", {"source_id": source["id"]}, round_number)
                            if "error" not in schema:
                                catalog["schemas"][source["id"]] = schema
                    before = time.perf_counter()
                    current_role = task.specialist.capitalize() + " specialist"
                    try:
                        action = roles.act(task, catalog)
                        arguments = dict(action.arguments)
                        if action.tool == "document_search":
                            # A model may narrow a scope; it can never broaden the user's selection.
                            arguments["document_filter"] = arguments.get("document_filter") or documents
                            if not set(arguments["document_filter"]) <= set(documents):
                                raise AgentResponseError("The document researcher exceeded the selected document scope.")
                            arguments["focus_query"] = task.query if len(required) > 1 else question
                            if re.search(r"\b(?:and|both)\b", question, re.I):
                                # A multi-part question needs room for separate
                                # passages; a one-result model limit can hide an
                                # entire requested subquestion.
                                arguments["limit"] = max(arguments.get("limit", 5), 3)
                        if action.tool == "web_refresh" and not _freshness_requested(question):
                            raise AgentResponseError("Refreshing a connected page requires an explicit request for fresh information.")
                    except AgentResponseError as exc:
                        # A rejected decision is evidence for recovery, not a
                        # reason to discard successful independent specialists.
                        detail = f"{current_role} decision rejected: {str(exc)[:1000]}"
                        warnings.append(detail)
                        role_errors.append(detail)
                        _step(trace, current_role, detail, round_number=round_number, status="error",
                              attempted_decision_source="model", elapsed_ms=round((time.perf_counter() - before) * 1000))
                        continue
                    identity = json.dumps([action.tool, arguments], sort_keys=True)
                    agent_name = task.specialist.capitalize() + " specialist"
                    _step(trace, agent_name, action.reason, round_number=round_number, source="model",
                          tool=action.tool, arguments=arguments, elapsed_ms=round((time.perf_counter() - before) * 1000))
                    if identity in seen_actions:
                        _step(trace, "Research limits", "Skipped an identical tool action already attempted.",
                              round_number=round_number, status="skipped", tool=action.tool, arguments=arguments)
                        continue
                    seen_actions.add(identity)
                    actions.append((task, action.tool, arguments))
                if not actions and not role_errors:
                    stop_reason = "no_progress"
                    break
                notify(f"Research round {round_number}/{max_rounds}: retrieving source evidence…")

                async def retrieve(task, tool, arguments):
                    payload = await call(tool, arguments, round_number, task.specialist.capitalize() + " tool")
                    if tool == "web_refresh":
                        # Refresh returns metadata. Reading the snapshot is a distinct,
                        # visible protocol call. A failed refresh cannot establish
                        # a current fact from an older snapshot.
                        if "error" in payload:
                            return payload
                        payload = await call("web_search", {"query": task.query, "source_id": arguments["source_id"], "limit": 5},
                                             round_number, "Web snapshot search")
                    if tool in {"database_query", "database_aggregate"} and "rows" in payload:
                        payload["sources"] = store._row_sources(payload, "AI query")
                        if not payload["rows"]:
                            payload["sources"] = [{"source_type": "database", "filename": payload["name"],
                                "content": "The read-only SQL query returned zero matching rows.", "source_id": payload["source_id"],
                                "sql": payload["sql"], "parameters": payload.get("parameters", []), "queried_at": payload["queried_at"]}]
                        # Attach returned row counts to the actual tool trace.
                        for step in reversed(trace):
                            if step.get("tool") == tool and step.get("arguments") == arguments and step["decision_source"] == "tool":
                                step["evidence_count"] = len(payload["sources"])
                                step["executed_sql"] = payload["sql"]
                                step["query_parameters"] = payload.get("parameters", [])
                                step["source_id"] = payload["source_id"]
                                break
                    return payload

                # Drain already-started tools before leaving the MCP session.
                # gather's default early exception can otherwise strand a
                # synchronous SQLite worker when a sibling hits the budget.
                outputs = await asyncio.gather(*(retrieve(*action) for action in actions), return_exceptions=True)
                for output in outputs:
                    if isinstance(output, BaseException):
                        raise output
                incoming = review_evidence([{"sources": output.get("sources", [])} for output in outputs], limit=18)
                known = {_evidence_identity(source) for source in pool}
                for source in incoming:
                    key = _evidence_identity(source)
                    if key not in known and len(pool) < 24:
                        pool.append({**source, "evidence_id": f"E{len(pool) + 1}"})
                        known.add(key)
                check_budget()
                notify(f"Research round {round_number}/{max_rounds}: checking whether the evidence answers your question…")
                missing_pool_kinds = (required & set(available)) - {s.get("source_type", "document") for s in pool}
                if missing_pool_kinds:
                    _step(trace, "Source coverage check", "Required source evidence is still missing: " +
                          ", ".join(sorted(missing_pool_kinds)) + ". Evaluation must request more research.",
                          round_number=round_number, source="rule", status="needs_research",
                          missing_source_types=sorted(missing_pool_kinds))
                before = time.perf_counter()
                current_role = "Evidence evaluator"
                assessment = roles.evaluate(question, pool, catalog, round_number)
                selected = [source for source in pool if source["evidence_id"] in assessment.evidence_ids]
                missing_kinds = required - {s.get("source_type", "document") for s in selected}
                missing_information = assessment.missing + ["Missing requested source: " + kind for kind in sorted(missing_kinds)]
                sufficient = assessment.sufficient and bool(selected) and not missing_kinds
                measurement_missing = assessment.sufficient and _missing_measurement(question, selected)
                if measurement_missing:
                    sufficient = False
                    missing_information.append("The requested duration is absent from the selected passages.")
                    _step(trace, "Evidence coverage check", missing_information[-1], round_number=round_number,
                          source="rule", status="needs_research")
                _step(trace, "Evidence evaluator", assessment.reason, round_number=round_number, source="model",
                      status="sufficient" if sufficient else "needs_research", sufficient=assessment.sufficient,
                      accepted=sufficient,
                      evidence_ids=assessment.evidence_ids, missing=assessment.missing,
                      followups=[asdict(task) for task in assessment.followups],
                      elapsed_ms=round((time.perf_counter() - before) * 1000))
                if assessment.sufficient and missing_kinds:
                    _step(trace, "Source coverage check", "Coverage guard: selected evidence is missing requested " +
                          ", ".join(sorted(missing_kinds)) + " evidence.", round_number=round_number,
                          source="rule", status="needs_research", missing_source_types=sorted(missing_kinds))
                if sufficient:
                    check_budget()
                    return {"trace": trace, "warnings": warnings, "sources": selected, "rounds": rounds,
                            "stop_reason": "sufficient_evidence", "sufficient": True, "tool_calls": counter}
                if assessment.followups:
                    # These tasks are a validated model decision already made by
                    # the evaluator. Do not overwrite them with another planner.
                    followup_plan = ResearchPlan(assessment.followups, assessment.reason)
                feedback = {"missing": missing_information,
                            "followups": [asdict(task) for task in assessment.followups], "review": assessment.reason,
                            "previous_actions": [{"tool": tool, "arguments": args} for _, tool, args in actions],
                            "tool_errors": role_errors + [output["error"] for output in outputs if "error" in output]}
        except ResearchLimit as exc:
            stop_reason = str(exc)
            _step(trace, "Research limits", "Stopped at the " + stop_reason.replace("_", " ") + ".", round_number=rounds, status="stopped")
        except Exception as exc:
            warnings.append(f"AI research stopped: {type(exc).__name__}: {str(exc)[:1000]}")
            _step(trace, current_role, warnings[-1], round_number=rounds, status="error", attempted_decision_source="model")
            stop_reason = "agent_error"
        return {"trace": trace, "warnings": warnings, "sources": [], "rounds": rounds,
                "stop_reason": stop_reason, "sufficient": False, "tool_calls": counter,
                "missing": missing_information,
                "candidate_sources": [source for source in pool if source.get("source_type") == "database" and source.get("sql")]
                    if required == {"database"} and stop_reason in {"round_limit", "no_progress", "time_budget"} else []}


def research_answer(question: str, store: SourceStore, chat_client=None, answer_mode="extractive",
                    document_filter=None, chat_history=None, progress_callback=None, chat_client_factory=None,
                    *, research_mode="agentic", agent_client=None, agent_client_factory=None,
                    embedding_client_factory=None, max_rounds=3, max_tool_calls=12, time_budget_seconds=180,
                    cancel_check=None) -> dict:
    """Research with distinct local-AI roles, review/retry and bounded MCP tools.

    Time is checked between model calls; the native runtime has no hard inference
    cancellation contract. A call already in progress can exceed that budget.
    """
    started = time.perf_counter()
    if cancel_check:
        cancel_check()
    if not isinstance(question, str) or not question.strip() or len(question) > 5000:
        raise ValueError("Enter a question between 1 and 5,000 characters.")
    if research_mode not in {"agentic", "classic"}:
        raise ValueError("Choose agentic or classic research mode.")
    if isinstance(document_filter, str):
        document_filter = [document_filter]
    if document_filter is not None and (not isinstance(document_filter, (list, tuple, set)) or
            any(not isinstance(name, str) for name in document_filter)):
        raise ValueError("Document scope must contain exact document names.")
    if type(max_rounds) is not int or not 1 <= max_rounds <= 5:
        raise ValueError("Research is limited to between 1 and 5 rounds.")
    if type(max_tool_calls) is not int or not 1 <= max_tool_calls <= 30:
        raise ValueError("Choose a tool budget between 1 and 30 calls.")
    if not isinstance(time_budget_seconds, (int, float)) or not 0 < time_budget_seconds <= 600:
        raise ValueError("Choose a research time budget between 0 and 600 seconds.")
    direct = preflight_query(question, document_filter, chat_history)
    if direct is not None:
        direct = _write_preflight(question, direct, answer_mode, chat_client or agent_client,
                                  chat_client_factory or agent_client_factory)
        direct.update(research_mode=research_mode, research_rounds=0, research_trace=[], stop_reason="preflight",
                      agentic_status="complete", warnings=[])
        return direct
    if research_mode == "classic":
        result = _classic_answer(question, store, chat_client, answer_mode, document_filter, chat_history,
                                 progress_callback, chat_client_factory)
        for step in result.get("research_trace", []):
            step.update(round=1, decision_source="tool" if step.get("tool") else "rule")
        result.update(research_mode="classic", research_rounds=1, stop_reason="single_pass", agentic_status="complete")
        return result
    # No sources is a setup issue and should not load a model or invent agents.
    from rag_core import _read_rows
    if not _read_rows(document_filter) and not store.list(enabled_only=True):
        result = _empty_research("Add a document, a database, or a web page to your Library before starting research.")
        result.update(research_mode="agentic", research_rounds=0, stop_reason="no_sources", agentic_status="unavailable",
                      research_trace=[], source_types=[], warnings=[], answer_kind="research", tool_calls=0)
        return result
    try:
        # Streamlit factories are resolved on the calling thread, not in an MCP worker.
        active_client = agent_client or chat_client
        factory = agent_client_factory or chat_client_factory
        if active_client is None and factory:
            if progress_callback:
                progress_callback("Loading the local model for AI research agents…")
            active_client = factory()
        if cancel_check:
            cancel_check()
        roles = AgentRoles(active_client)
        run = asyncio.run(_agentic_research(question, store, roles, document_filter, chat_history,
                            progress_callback, embedding_client_factory, max_rounds, max_tool_calls,
                            time_budget_seconds, started, cancel_check))
    except Exception as exc:
        run = {"sources": [], "rounds": 0, "sufficient": False, "stop_reason": "agent_unavailable", "tool_calls": 0,
               "warnings": [f"Local research model unavailable: {type(exc).__name__}: {str(exc)[:1000]}"], "trace": []}
        _step(run["trace"], "AI research", run["warnings"][0], status="error")
    retrieval_time = time.perf_counter() - started
    if cancel_check:
        cancel_check()
    writer_recovery = bool(not run["sufficient"] and run.get("candidate_sources") and answer_mode != "extractive")
    if run["sufficient"] or writer_recovery:
        if writer_recovery:
            run["sources"] = run["candidate_sources"]
            _step(run["trace"], "SQL answer recovery", "The coverage reviewer was inconclusive. Attempt an AI answer from executed SQL receipts; all quantity, condition and claim checks still apply.",
                  round_number=run["rounds"], source="system", evidence_count=len(run["sources"]))
        if progress_callback:
            progress_callback("Verifying an AI answer against executed database results…" if writer_recovery else
                              "Writing the answer from the evaluator’s selected evidence…")
        with AGENT_REQUEST_LOCK:
            if cancel_check:
                cancel_check()
            result = answer_from_sources(question, run["sources"], chat_client or active_client, answer_mode, quote_all=True)
            if writer_recovery and result["answer_method"] == "generated" and not result.get("claims_verified"):
                verified = roles.verify_answer(question, result["answer"], run["sources"])
                result["claims_verified"] = verified
                if not verified:
                    result.update(answer="The retrieved database results could not be verified as an answer to this question. Open Sources to inspect the evidence.",
                                  answer_method="none", status="generation_unavailable")
        _step(run["trace"], "Answer writer", "Local AI answer passed grounding checks." if result["answer_method"] == "generated"
              else "Showing the exact passages explicitly requested." if answer_mode == "extractive" else
              "The local writer could not produce a verified answer. Source passages are available separately.",
              round_number=run["rounds"], source="model" if result["answer_method"] == "generated" else "rule",
              evidence_count=len(run["sources"]), elapsed_ms=round(result["timings"]["generation"] * 1000))
        if result["status"] == "generation_unavailable":
            run["warnings"].append(result.get("generation_note", "AI answer generation was unavailable."))
    elif run["stop_reason"] in {"agent_error", "agent_unavailable"}:
        result = _empty_research("AI research could not complete a valid decision. Open Details to inspect the research steps. Check your local model in Settings, or turn off Agentic research to use Quick search.", "agent_unavailable")
    else:
        missing = "; ".join(run.get("missing", []))
        result = _empty_research("I couldn't verify enough evidence to answer every part of your question within this research run. " +
                                 ("Still missing: " + missing + ". " if missing else "") +
                                 "Try a more specific question or add a relevant source. See Research steps for the searches attempted.")
    result.update(research_trace=run["trace"], research_mode="agentic", research_rounds=run["rounds"],
                  stop_reason=run["stop_reason"], tool_calls=run["tool_calls"],
                  agentic_status="complete" if run["sufficient"] and not run["warnings"] else
                  "unavailable" if run["stop_reason"] in {"agent_error", "agent_unavailable", "no_sources"} else "degraded",
                  answer_kind="research", warnings=run["warnings"],
                  source_types=sorted({source.get("source_type", "document") for source in result["sources"]}))
    result["timings"]["retrieval"] = retrieval_time
    result["timings"]["total"] = time.perf_counter() - started
    return result
