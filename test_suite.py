"""Evaluate the bundled public SmartHome Hub documents.

    .venv/bin/python test_suite.py
    .venv/bin/python test_suite.py --mode grounded --model qwen2.5-0.5b

The default checks exact-passage retrieval without loading native models. Grounded
mode checks the complete local model pipeline and refuses to download missing
models. This is a small known-fact regression set, not a general accuracy score.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
from contextlib import closing
import sqlite3
import sys
import time

import rag_core
from rag_core import answer_query, init_models

BASE_DIR = Path(__file__).parent
RESULTS_FILE = BASE_DIR / "test_results.txt"
SAMPLE_FILES = {"faq.txt", "setup_guide.txt", "specifications.txt", "troubleshooting.txt", "warranty.txt"}


@dataclass(frozen=True)
class EvaluationCase:
    name: str
    question: str
    patterns: tuple[tuple[str, str], ...] = ()
    expected_status: str = "answered"
    document_filter: tuple[str, ...] = ()


TEST_CASES = (
    EvaluationCase("Hardware warranty", "How long is the hardware warranty?", (("3 years", r"\b(?:3|three)[ -]?years?\b"),)),
    EvaluationCase("Accessory warranty", "How long is the accessories warranty?", (("90 days", r"\b(?:90|ninety)[ -]?days?\b"),)),
    EvaluationCase("Refund window", "What is the return and refund policy?", (("30 days", r"\b(?:30|thirty)[ -]?days?\b"),)),
    EvaluationCase("Power adapter ratings", "What power adapter does the SmartHome Hub use?", (("12V", r"\b12\s*(?:v|volts?)\b"), ("2A", r"\b2\s*(?:a|amps?|amperes?)\b")), document_filter=("specifications.txt",)),
    EvaluationCase("Device limit", "How many devices can the SmartHome Hub support?", (("128 devices", r"\b128\b"),)),
    EvaluationCase("Factory reset", "How do I reset the hub to factory settings?", (("10 seconds", r"\b(?:10|ten)[ -]?seconds?\b"),)),
    EvaluationCase("Offline operation", "Can I use the hub without an internet connection?", (("offline or local-only operation", r"\boffline\b|\blocal[ -]only\b"),)),
    EvaluationCase("No Power over Ethernet", "Does the hub support Power over Ethernet (PoE)?", (("PoE is not supported", r"(?:not|doesn't|cannot|can't)\s+support(?:ed)?[^.!?]{0,70}(?:power over ethernet|poe)|(?:power over ethernet|poe)[^.!?]{0,70}not\s+supported"),)),
    EvaluationCase("No built-in battery", "Does the hub have a built-in battery?", (("no battery", r"\b(?:no|not|without)\b[^.!?]{0,40}\bbattery\b|\bbattery\b[^.!?]{0,40}\b(?:not|no)\b"),)),
    EvaluationCase("Operating temperature", "What is the operating temperature range?", (("0 degrees", r"(?<!\d)0\s*(?:°\s*c|degrees?)"), ("40 degrees", r"\b40\s*(?:°\s*c|degrees?)"))),
    EvaluationCase("Wi-Fi bands", "Which Wi-Fi bands does the hub support?", (("2.4 GHz", r"\b2\.4\s*ghz\b"), ("5 GHz", r"\b5\s*ghz\b"))),
    EvaluationCase("Unavailable price", "What is the current price of Bitcoin?", expected_status="insufficient_evidence"),
    EvaluationCase("Unavailable company fact", "Who is the CEO of Microsoft?", expected_status="insufficient_evidence"),
    EvaluationCase("Document-scope assistant help", "Do you love me?", (("document assistant guidance", r"\b(?:documents?|files?|library)\b"),), expected_status="assistant_help"),
)


def _check_corpus() -> tuple[bool, str]:
    """Avoid evaluating private or arbitrary user documents against sample facts."""
    database = rag_core.DB_FILE
    if not database.exists():
        return False, "No knowledge base exists. Index the bundled sample documents in the library first."
    try:
        with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as conn, conn:
            rows = conn.execute("SELECT filename, content FROM documents").fetchall()
    except sqlite3.Error as exc:
        return False, f"The knowledge base could not be read: {exc}"
    indexed = {name for name, _ in rows}
    missing = SAMPLE_FILES - indexed
    if missing:
        return False, "Sample evaluation skipped: missing indexed sample files: " + ", ".join(sorted(missing)) + ". This evaluation is only for the bundled public SmartHome Hub documents."
    for filename in sorted(SAMPLE_FILES):
        if not any(name == filename and "smarthome hub v2.0" in content.lower() for name, content in rows):
            return False, f"Sample evaluation skipped: {filename} does not contain the bundled SmartHome Hub sample. Custom documents need their own evaluation questions."
    return True, "All five public SmartHome Hub sample files are indexed."


def _check_result(case: EvaluationCase, result: dict) -> tuple[bool, list[str]]:
    reasons = []
    if result.get("status") != case.expected_status:
        reasons.append(f"Expected status {case.expected_status}; received {result.get('status', 'missing')}.")
    answer = str(result.get("answer", ""))
    normalized = answer.lower().translate(str.maketrans({"–": "-", "—": "-", "‑": "-"}))
    if not answer.strip():
        reasons.append("No answer was returned.")
    for label, pattern in case.patterns:
        if not re.search(pattern, normalized, re.I):
            reasons.append("Missing expected fact: " + label + ".")
    sources = result.get("sources") or []
    if case.expected_status == "answered":
        if not sources:
            reasons.append("An answered question must include document evidence.")
        elif any(not source.get("excerpt", source.get("content", "")).strip() for source in sources):
            reasons.append("An evidence passage is empty.")
        if case.document_filter and any(source.get("filename") not in case.document_filter for source in sources):
            reasons.append("A source escaped the selected document scope.")
    elif sources:
        reasons.append("A refusal or assistant guidance should not present passages as supporting evidence.")
    if case.expected_status == "assistant_help" and result.get("answer_method") != "direct":
        reasons.append("Assistant guidance should be identified as a direct response, not a document answer.")
    return not reasons, reasons


def run_tests(embedding_client=None, chat_client=None, *, mode="extractive", cases=TEST_CASES) -> list[dict]:
    results = []
    # Keep this benchmark scoped to public fixtures when the user's library also
    # contains other documents. One rating question exercises a single-file scope.
    sample_scope = sorted(SAMPLE_FILES)
    for index, case in enumerate(cases, 1):
        started = time.perf_counter()
        try:
            result = answer_query(case.question, embedding_client, chat_client,
                                  document_filter=list(case.document_filter) or sample_scope,
                                  answer_mode=mode)
            passed, reasons = _check_result(case, result)
        except Exception as exc:
            result = {"answer": "", "sources": [], "status": "error", "answer_method": "none", "timings": {}}
            passed, reasons = False, [f"{type(exc).__name__}: {exc}"]
        elapsed = time.perf_counter() - started
        entry = {"case": case, "result": result, "passed": passed, "reasons": reasons, "elapsed": elapsed}
        results.append(entry)
        print(_case_report(index, len(cases), entry), flush=True)
    return results


def _case_report(index: int, total: int, entry: dict) -> str:
    case, result = entry["case"], entry["result"]
    sources = result.get("sources") or []
    evidence = []
    for source in sources:
        label = source.get("filename", "unknown")
        if source.get("page"):
            label += f" p.{source['page']}"
        if source.get("section"):
            label += " / " + source["section"]
        if label not in evidence:
            evidence.append(label)
    expected = ", ".join(label for label, _ in case.patterns) or "refusal with no supporting sources"
    lines = [f"[{index:02d}/{total:02d}] {'PASS' if entry['passed'] else 'FAIL'} — {case.name}",
             f"  Question: {case.question}",
             f"  Scope: {', '.join(case.document_filter) if case.document_filter else 'public sample documents'}",
             f"  Expected: {case.expected_status}; {expected}",
             f"  Returned: {result.get('status')} / {result.get('answer_method', 'none')} / {entry['elapsed']:.2f}s",
             "  Evidence: " + ("; ".join(evidence) if evidence else "none"),
             "  Answer: " + str(result.get("answer", "")).replace("\n", "\n          ")]
    timings = result.get("timings") or {}
    if timings:
        lines.append("  Timing: " + ", ".join(f"{key}={value:.2f}s" for key, value in timings.items()))
    lines.extend("  Failure: " + reason for reason in entry["reasons"])
    return "\n".join(lines) + "\n"


def print_summary(results: list[dict], *, mode="extractive", model=None) -> str:
    passed = sum(entry["passed"] for entry in results)
    total = len(results)
    average = sum(entry["elapsed"] for entry in results) / total if total else 0
    lines = ["Public sample evaluation summary", f"Mode: {mode}",
             f"Chat model: {model if mode == 'grounded' else 'none; exact-passage retrieval'}",
             f"Passed: {passed}/{total} | Failed: {total - passed} | Average: {average:.2f}s per question",
             "This is a small known-fact regression set, not a guarantee of general answer accuracy."]
    summary = "\n".join(lines)
    print(summary, flush=True)
    return summary


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=("extractive", "grounded"), default="extractive", help="Default: exact passages without loading local models.")
    parser.add_argument("--model", default="qwen2.5-0.5b", help="Cached chat model to use in grounded mode.")
    parser.add_argument("--output", type=Path, default=RESULTS_FILE, help="Full plain-text report path.")
    args = parser.parse_args(argv)
    valid, message = _check_corpus()
    if not valid:
        print(message, file=sys.stderr)
        return 2
    print(message)
    models = None
    try:
        if args.mode == "grounded":
            # The CLI does not turn a test run into a multi-GB model download.
            from sdk_utils import init_sdk
            manager = init_sdk()
            missing = [name for name in (rag_core.EMBEDDING_MODEL, args.model) if not manager.catalog.get_model(name).is_cached]
            if missing:
                print("Grounded evaluation requires cached models: " + ", ".join(missing) + ". Download/select them in the app first. No download was started.", file=sys.stderr)
                return 2
            print(f"Loading cached models for {args.model}...", flush=True)
            models = init_models(args.model)
        results = run_tests(models["embedding_client"] if models else None,
                            models["chat_client"] if models else None, mode=args.mode)
        summary = print_summary(results, mode=args.mode, model=args.model)
        report = ("Space public SmartHome Hub sample evaluation\n"
                  + datetime.now().astimezone().isoformat(timespec="seconds") + "\n"
                  + f"Mode: {args.mode}; model: {args.model if models else 'none'}\n\n"
                  + "\n".join(_case_report(i, len(results), entry) for i, entry in enumerate(results, 1))
                  + "\n" + summary + "\n")
        args.output.write_text(report, encoding="utf-8")
        print(f"Full answers and evidence saved to: {args.output}")
        return 0 if all(entry["passed"] for entry in results) else 1
    except Exception as exc:
        print(f"Evaluation could not run: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    finally:
        if models:
            for key in ("chat_model", "embedding_model"):
                try:
                    models[key].unload()
                except Exception:
                    pass


if __name__ == "__main__":
    raise SystemExit(main())
