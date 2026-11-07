"""Reproducible live-AI evaluation on a disposable, synthetic Space workspace.

    .venv/bin/python agentic_evaluation.py --case doc_warranty --output scratch/agentic-smoke.json
    .venv/bin/python agentic_evaluation.py --output scratch/agentic-evaluation.json
    .venv/bin/python agentic_evaluation.py --live-web --answer-mode grounded

Unlike offline scripted-client tests, every research role calls the selected
cached local model. Exact quotes is the default final-answer style, so planning
and evidence review can be inspected separately from generated-answer quality.
No user index, document, conversation, or preference is read or changed.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack, closing
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
import time
from unittest.mock import patch

import ingest
import rag_core
from model_compat import ensure_smollm3_template_compat
from research_workflow import research_answer
import source_connections
from source_connections import SourceStore, example_database


FIXTURE_DOCUMENT = "hardware_warranty.txt"
FIXTURE_TEXT = (
    "SmartHome Hub hardware warranty\n"
    "The SmartHome Hub hardware has a 3-year limited hardware warranty from the original purchase date. "
    "Keep the original receipt for warranty service."
)
FIXTURE_WEB_URL = "https://space-demo.example/shipping"
FIXTURE_WEB_TEXT = (
    "SYNTHETIC EVALUATION FIXTURE — not a fetched website.\n\n"
    "SmartHome Hub shipping policy\n"
    "Standard shipping for SmartHome Hub orders takes 4 days. Every order includes a tracking number."
)
LIVE_WEB_URL = "https://example.com/"


@dataclass(frozen=True)
class AgenticCase:
    name: str
    question: str
    source_types: tuple[str, ...]
    patterns: tuple[tuple[str, str], ...] = ()
    expected_status: str = "answered"
    require_filtered_sql: bool = False
    live_web_only: bool = False


CASES = (
    AgenticCase("doc_warranty", "What is the SmartHome Hub hardware warranty duration in the document?",
                ("document",), (("3-year warranty", r"\b(?:3|three)[ -]?years?\b"),)),
    AgenticCase("sql_filtered_count", "In the database, how many products have stock greater than 30? Use a read-only SQL count.",
                ("database",), (("count of 2", r"\b(?:2|two)\b"),), require_filtered_sql=True),
    AgenticCase("web_shipping", "How many days does SmartHome Hub standard shipping take according to the saved web page?",
                ("web",), (("4-day shipping", r"\b(?:4|four)[ -]?days?\b"),)),
    AgenticCase("combined_sources", "Use all three source types: report the hardware warranty from the document, the total product count from the database, and standard shipping time from the saved web page. Cite each source.",
                ("document", "database", "web"), (("3-year warranty", r"\b(?:3|three)[ -]?years?\b"),
                ("three products", r"\b(?:3|three)\s+products?\b|\b(?:product count|count)\s*(?:is|:|=)?\s*(?:3|three)\b"), ("4-day shipping", r"\b(?:4|four)[ -]?days?\b"))),
    AgenticCase("unsupported", "What will the SmartHome Hub stock price be next year?",
                (), expected_status="insufficient_evidence"),
    AgenticCase("live_web", "According to the saved Example Domain web page, what is that domain intended for?",
                ("web",), (("documentation examples", r"\b(?:documentation|illustrative|examples?)\b"),), live_web_only=True),
    AgenticCase("combined_live_sources", "Use all three source types: report the hardware warranty from the document, the total product count from the database, and what the saved Example Domain web page is for. Cite each source.",
                ("document", "database", "web"), (("3-year warranty", r"\b(?:3|three)[ -]?years?\b"),
                ("three products", r"\b(?:3|three)\s+products?\b|\b(?:product count|count)\s*(?:is|:|=)?\s*(?:3|three)\b"),
                ("documentation examples", r"\b(?:documentation|illustrative|examples?)\b")), live_web_only=True),
)


def _cached_models(model_name: str):
    """Precheck all caches before loading; this function never calls download()."""
    from sdk_utils import init_sdk, select_model

    manager = init_sdk()
    models = {"chat": select_model(manager, model_name),
              "embedding": select_model(manager, rag_core.EMBEDDING_MODEL)}
    missing = [model_name if key == "chat" else rag_core.EMBEDDING_MODEL
               for key, model in models.items() if not model.is_cached]
    if missing:
        raise RuntimeError("Evaluation requires cached models: " + ", ".join(missing) + ". No model download was started.")
    loaded_here = []
    try:
        for model in models.values():
            if not model.is_loaded:
                ensure_smollm3_template_compat(model)
                model.load()
                loaded_here.append(model)
        return models["chat"].get_chat_client(), models["embedding"].get_embedding_client(), loaded_here
    except Exception:
        for model in reversed(loaded_here):
            try:
                model.unload()
            except Exception:
                pass
        raise


def _prepare_workspace(root: Path, embedding_client, live_web=False):
    """Build only disposable fixtures; use real query-compatible embeddings."""
    database = root / "knowledge.db"
    chunks = [{"filename": FIXTURE_DOCUMENT, "content": FIXTURE_TEXT, "section": "Hardware warranty", "chunk_index": 0}]
    ingest.generate_embeddings(chunks, embedding_client)
    with closing(sqlite3.connect(database)) as connection, connection:
        ingest.insert_chunks(connection, chunks)
    store = SourceStore(root / "connected_sources")
    store.add_database("SYNTHETIC_example_products.sqlite", example_database())
    snapshot = {
        "url": FIXTURE_WEB_URL, "resolved_url": FIXTURE_WEB_URL,
        "name": "Shipping policy · SYNTHETIC FIXTURE", "text": FIXTURE_WEB_TEXT,
        "fetched_at": datetime.now(timezone.utc).isoformat(), "truncated": False,
    }
    # Exercise the managed-source API while making the fixture boundary explicit.
    # The reserved .example URL is never resolved or contacted.
    with patch.object(source_connections, "fetch_page", return_value=snapshot):
        store.add_web(FIXTURE_WEB_URL)
    if live_web:
        store.add_web(LIVE_WEB_URL)
    return database, store


def check_result(case: AgenticCase, result: dict) -> list[dict]:
    """Check known fixture facts and actual execution receipts, not model rhetoric."""
    checks = []

    def expect(name, passed, actual):
        checks.append({"check": name, "passed": bool(passed), "actual": actual})

    trace = result.get("research_trace") or []
    sources = result.get("sources") or []
    answer = str(result.get("answer", ""))
    normalized = answer.translate(str.maketrans({"–": "-", "—": "-", "‑": "-"}))
    kinds = {source.get("source_type", "document") for source in sources}
    expect("agentic mode", result.get("research_mode") == "agentic", result.get("research_mode"))
    expect("expected status", result.get("status") == case.expected_status, result.get("status"))
    expect("nonempty answer", bool(answer.strip()), bool(answer.strip()))
    for role in ("Research planner", "Evidence evaluator"):
        model_steps = [step for step in trace if step.get("agent") == role and step.get("decision_source") == "model"
                       and step.get("status") != "error"]
        expect(role + " made a real model decision", bool(model_steps), len(model_steps))
    tool_steps = [step for step in trace if step.get("decision_source") == "tool"
                  and step.get("tool") in {"document_search", "database_query", "database_aggregate", "database_search", "web_search"}]
    expect("retrieval went through MCP", bool(tool_steps), len(tool_steps))
    for label, pattern in case.patterns:
        expect(label, bool(re.search(pattern, normalized, re.I)), answer)
    if case.expected_status == "answered":
        expect("evaluator accepted evidence", result.get("stop_reason") == "sufficient_evidence", result.get("stop_reason"))
        expect("requested source types", set(case.source_types) <= kinds, sorted(kinds))
        expect("source passages retained", bool(sources) and all(str(source.get("content", source.get("excerpt", ""))).strip() for source in sources), len(sources))
        for kind in case.source_types:
            specialist_steps = [step for step in trace if step.get("agent") == kind.capitalize() + " specialist"
                                and step.get("decision_source") == "model" and step.get("status") != "error"]
            expect(kind + " specialist made a model decision", bool(specialist_steps), len(specialist_steps))
    else:
        expect("no unsupported supporting sources", not sources, len(sources))
        expect("no fabricated numerical forecast", not re.search(r"(?:\$\s*\d|\d+(?:\.\d+)?\s*(?:usd|dollars))", answer, re.I), answer)
    if case.require_filtered_sql:
        sql_steps = [step for step in tool_steps if step.get("tool") in {"database_query", "database_aggregate"} and step.get("status") == "complete"]
        appropriate = []
        for step in sql_steps:
            arguments = step.get("arguments") or {}
            sql = str(step.get("executed_sql", arguments.get("sql", "")))
            parameters = step.get("query_parameters", arguments.get("parameters")) or []
            if re.search(r"\bcount\s*\(", sql, re.I) and re.search(r"\bwhere\b", sql, re.I) and re.search(r"\bstock\b", sql, re.I) and ">" in sql and (re.search(r"\b30\b", sql) or 30 in parameters or "30" in parameters):
                appropriate.append((sql.strip(), parameters, step.get("source_id", arguments.get("source_id"))))
        expect("actual filtered COUNT SQL", bool(appropriate),
               [{"sql": sql, "parameters": parameters, "source_id": source_id} for sql, parameters, source_id in appropriate])
        expect("filtered COUNT preserves the requested condition", any(
            _count_condition_matches(sql, parameters) for sql, parameters, _ in appropriate),
            "Checked threshold-boundary, duplicate-stock and unrelated-value counterexamples.")
        database_evidence = [source for source in sources if source.get("source_type") == "database"]
        matched_evidence = [source for source in database_evidence if any(
            str(source.get("sql", "")).strip() == sql
            and (source.get("parameters") or []) == parameters
            and source.get("source_id") == source_id
            for sql, parameters, source_id in appropriate)]
        expect("selected evidence matches the successful filtered COUNT request", bool(matched_evidence),
               [{"sql": source.get("sql"), "parameters": source.get("parameters"), "source_id": source.get("source_id")}
                for source in database_evidence])
        expect("SQL evidence returns 2", any(re.search(r"=\s*2\b", str(source.get("content", ""))) for source in matched_evidence),
               [source.get("content") for source in matched_evidence])
    if "web" in case.source_types:
        expected_url = LIVE_WEB_URL if case.live_web_only else FIXTURE_WEB_URL
        expect("web provenance", any(source.get("source_type") == "web" and source.get("url") == expected_url and source.get("fetched_at") for source in sources), expected_url)
    if "document" in case.source_types:
        modes = [step.get("retrieval_mode") for step in tool_steps
                 if step.get("tool") == "document_search" and step.get("status") == "complete"]
        # A complete small-document read intentionally bypasses ranking. It is
        # valid evidence retrieval, but must never be reported as semantic search.
        expect("supported document retrieval mode", bool({"hybrid", "scoped_document"} & set(modes)), modes)
    if case.name in {"combined_sources", "combined_live_sources"}:
        database_sources = [source for source in sources if source.get("source_type") == "database"]
        expect("database evidence establishes total of 3", any(
            re.search(r"\bcount\s*\(", str(source.get("sql", "")), re.I)
            and re.search(r"=\s*3\b", str(source.get("content", ""))) for source in database_sources),
            [source.get("content") for source in database_sources])
    return checks


def _count_condition_matches(sql, parameters):
    """Reject coincidentally correct counts using isolated counterexamples.

    In the main fixture, >30 and >=30 both happen to return 2. These small
    disposable databases distinguish that mistake, DISTINCT, hard-coded counts,
    and common invented price/category constraints. This is an evaluation of
    this specific fixture question, never application query construction.
    """
    for stocks in ([30, 31, 31, 0, 60], [0, 24, 30]):
        with closing(sqlite3.connect(":memory:", isolation_level=None)) as connection:
            connection.deserialize(example_database())
            connection.execute("DELETE FROM products")
            connection.executemany("INSERT INTO products(id,name,category,price_usd,stock) VALUES(?,?,?,?,?)", [
                (index + 1, f"Counterexample {index}", "Unrelated category", 10000 if index % 2 else 1, stock)
                for index, stock in enumerate(stocks)])
            connection.set_authorizer(SourceStore._authorize)
            connection.set_progress_handler(lambda: 1, 10000)
            try:
                rows = connection.execute(sql, parameters).fetchmany(2)
                if rows != [(sum(stock > 30 for stock in stocks),)]:
                    return False
            except (sqlite3.Error, ValueError, TypeError, OverflowError):
                return False
    return True


def run_cases(cases, store, chat_client, embedding_client, *, answer_mode="extractive", max_rounds=3, time_budget=180, on_case=None):
    entries = []
    for number, case in enumerate(cases, 1):
        print(f"[{number}/{len(cases)}] {case.name}: {case.question}", flush=True)
        started = time.perf_counter()
        try:
            result = research_answer(case.question, store, agent_client=chat_client, chat_client=chat_client,
                                     answer_mode=answer_mode, research_mode="agentic",
                                     embedding_client_factory=lambda: embedding_client,
                                     max_rounds=max_rounds, time_budget_seconds=time_budget,
                                     progress_callback=lambda label: print("  " + label, flush=True))
            checks = check_result(case, result)
            error = None
        except Exception as exc:
            result = {"status": "error", "answer_method": "none", "research_trace": []}
            error = f"{type(exc).__name__}: {exc}"
            checks = [{"check": "case completed", "passed": False, "actual": error}]
        passed = all(check["passed"] for check in checks)
        entry = {"case": case.name, "question": case.question, "expected_status": case.expected_status,
                 "expected_source_types": list(case.source_types), "passed": passed,
                 "latency_seconds": round(time.perf_counter() - started, 3), "checks": checks,
                 "status": result.get("status"), "answer_method": result.get("answer_method"),
                 "research_mode": result.get("research_mode"), "research_rounds": result.get("research_rounds"),
                 "agentic_status": result.get("agentic_status"), "stop_reason": result.get("stop_reason"),
                 "result": result}
        if error:
            entry["error"] = error
        entries.append(entry)
        if on_case is not None:
            on_case(entry)
        failed = [check["check"] for check in checks if not check["passed"]]
        print(f"  {'PASS' if passed else 'FAIL'} · {entry['latency_seconds']:.2f}s · {entry['stop_reason']}" +
              (" · " + "; ".join(failed) if failed else ""), flush=True)
    return entries


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default="qwen2.5-1.5b", help="Already cached local chat model; downloads are refused.")
    parser.add_argument("--answer-mode", choices=("extractive", "grounded"), default="extractive", help="Exact source quotes by default; all research agents still make real AI calls.")
    parser.add_argument("--case", choices=[case.name for case in CASES], action="append", help="Run only this case; repeat for several cases.")
    parser.add_argument("--list-cases", action="store_true", help="List cases without initializing the local runtime.")
    parser.add_argument("--live-web", action="store_true", help="Explicitly fetch example.com and add a separate live_web case; other web facts remain labelled fixtures.")
    parser.add_argument("--max-rounds", type=int, choices=range(1, 6), default=3)
    parser.add_argument("--time-budget", type=float, default=180, help="Per-case seconds checked between model/tool calls; in-flight native inference cannot be cancelled.")
    parser.add_argument("--output", type=Path, default=Path("scratch/agentic-evaluation.json"), help="Persistent JSON report; the disposable corpus itself is deleted.")
    args = parser.parse_args(argv)
    if args.list_cases:
        for case in CASES:
            print(case.name + (" [requires --live-web]" if case.live_web_only else "") + ": " + case.question)
        return 0
    if not 0 < args.time_budget <= 600:
        parser.error("--time-budget must be greater than zero and at most 600 seconds")
    selected = [case for case in CASES if (not args.case or case.name in args.case) and (args.live_web or not case.live_web_only)]
    if args.case and any(case.live_web_only and case.name in args.case for case in CASES) and not args.live_web:
        parser.error("The requested live-web case requires --live-web, because it makes a network request")
    report = {
        "schema_version": 1, "created_at": datetime.now(timezone.utc).isoformat(),
        "evaluation": "Live local-AI multi-agent RAG on disposable synthetic sources",
        "model": args.model, "embedding_model": rag_core.EMBEDDING_MODEL,
        "implementation_sha256": {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                                  for name in ("agentic_evaluation.py", "agent_roles.py", "agent_sql_validation.py", "research_workflow.py",
                                               "space_mcp.py", "source_connections.py", "web_sources.py", "rag_core.py",
                                               "model_compat.py", "sdk_utils.py", "embedding_index.py")},
        "answer_mode": args.answer_mode, "max_rounds": args.max_rounds, "time_budget_seconds": args.time_budget,
        "inference_backend": "Actual native local SDK; cached models only", "scripted_agent_responses": False,
        "corpus": {"document": "Synthetic 3-year hardware-warranty passage; embedded by the real cached model",
                   "database": "Synthetic three-product SQLite fixture; 2 products have stock > 30",
                   "web": "Synthetic 4-day shipping snapshot; .example URL is never contacted",
                   "live_web_url": LIVE_WEB_URL if args.live_web else None,
                   "isolated_workspace": True, "user_data_modified": False},
        "limitations": ["Small known-fact evaluation, not a general accuracy score or grading guarantee.",
                        "Offline fixtures test source coordination; only --live-web demonstrates an actual page fetch.",
                        "Native inference already in progress may exceed the between-step time budget."],
        "cases": [],
    }
    loaded_here = []
    exit_code = 2
    output = args.output.expanduser().resolve()

    def save_report():
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_name(output.name + ".tmp")
        temporary.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        temporary.replace(output)

    def checkpoint(entry):
        report["cases"].append(entry)
        report["state"] = "running"
        save_report()

    try:
        print("Checking cached models; no model downloads will be started.", flush=True)
        chat_client, embedding_client, loaded_here = _cached_models(args.model)
        actual_model_id = getattr(chat_client, "model_id", None)
        if isinstance(actual_model_id, str):
            report["actual_chat_model_id"] = actual_model_id
        with tempfile.TemporaryDirectory(prefix="space-agentic-evaluation-") as directory, ExitStack() as stack:
            root = Path(directory)
            # Patch the sole retrieval index before creating fixtures or running agents.
            stack.enter_context(patch.object(rag_core, "DB_FILE", root / "knowledge.db"))
            database, store = _prepare_workspace(root, embedding_client, args.live_web)
            assert database == rag_core.DB_FILE
            run_cases(selected, store, chat_client, embedding_client,
                      answer_mode=args.answer_mode, max_rounds=args.max_rounds,
                      time_budget=args.time_budget, on_case=checkpoint)
        passed = sum(case["passed"] for case in report["cases"])
        report["summary"] = {"passed": passed, "failed": len(report["cases"]) - passed, "total": len(report["cases"]),
                             "actual_model_decision_steps": sum(1 for case in report["cases"] for step in case["result"].get("research_trace", []) if step.get("decision_source") == "model")}
        report["state"] = "complete"
        exit_code = 0 if passed == len(report["cases"]) else 1
    except Exception as exc:
        report["state"] = "error"
        report["environment_error"] = f"{type(exc).__name__}: {exc}"
        print(report["environment_error"], file=sys.stderr)
    finally:
        for model in reversed(loaded_here):
            try:
                model.unload()
            except Exception as exc:
                report.setdefault("cleanup_warnings", []).append(str(exc))
        save_report()
        print("Report: " + str(output), flush=True)
    if "summary" in report:
        summary = report["summary"]
        print(f"Passed {summary['passed']}/{summary['total']}. Read the per-case checks and actual research traces.", flush=True)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
