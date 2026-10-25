"""Manual, real-model checks through the app with ordinary user questions.

Run from the checkout with .venv/bin/python docs/evaluations/run_natural_chat_checks.py.
Only cached models are used. Copies of the Library and a disposable chat database
keep evaluation questions out of the user's conversations. No expected facts,
filenames, source selections, or tools are supplied to the AI in these prompts.
"""
from contextlib import closing
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import time
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from streamlit.testing.v1 import AppTest
import chat_history
import chat_jobs
import rag_core
from sdk_utils import init_sdk
from source_connections import SourceStore
from tests.test_app import AppTests


CASES = [
    ("document_warranty", "How long are the hub and its accessories covered?", "document", [r"\b3[ -]?years?\b", r"\b90[ -]?days?\b"]),
    ("document_power", "What power adapter does the hub need?", "document", [r"\b12\s*V\b", r"\b2\s*A\b"]),
    ("database_count", "How many of our products have more than 30 in stock?", "database", [r"\b(?:2|two)\b"]),
    ("database_inventory", "Which item do we have the most of?", "database", [r"motion sensor", r"\b58\b"]),
    ("web_zone", "What's Zone? What would I use it for?", "web", [r"famil|عائل", r"locat|map|موقع|خريط"]),
    ("web_zone_followup", "Will it alert me when someone gets home?", "web", [r"alert|notif|تنبيه|اشعار|إشعار", r"arriv|home|return|enter|entry|safe zone|وصول|البيت"]),
    ("web_zone_arabic", "هل أقدر أشوف تنقلات عائلتي خلال اليوم في زون؟", "web", [r"رحلات|تنقلات|سجل|trip|histor"]),
    ("unsupported", "Can I use Zone to make video calls?", None, []),
]


def assess(case, message):
    key, _, expected_kind, patterns = case
    metadata, answer = message.get("metadata", {}), message["content"]
    sources = message.get("sources", [])
    reasons = []
    if key == "unsupported":
        zone_sources = [s for s in sources if s.get("url") == "https://zoneapp.co/"]
        if not zone_sources:
            reasons.append("Inconclusive: no Zone evidence shown; a generic refusal is not proof of a successful capability check.")
        elif metadata.get("answer_method") != "generated":
            reasons.append("No AI-generated explanation of the missing capability.")
        elif not re.search(r"not (?:mention|describ|confirm|contain)|doesn.t (?:mention|describ|confirm|contain)|cannot confirm|can.t confirm|لا يذكر|غير مذكور", answer, re.I):
            reasons.append("Manual review needed: the answer must distinguish an undocumented feature from a confirmed unsupported feature.")
    else:
        if metadata.get("answer_method") != "generated":
            reasons.append("No AI-generated answer.")
        if not all(re.search(pattern, answer, re.I) for pattern in patterns):
            reasons.append("Expected factual coverage was missing.")
        if expected_kind not in {s.get("source_type", "document") for s in sources}:
            reasons.append("Expected source type was not used.")
        if expected_kind == "web" and (not sources or any(s.get("url") != "https://zoneapp.co/" for s in sources)):
            reasons.append("An unrelated website was cited.")
        if answer.startswith(">") or "\n> " in answer:
            reasons.append("Source text was published as a quotation.")
    return reasons


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", nargs="*", choices=[c[0] for c in CASES])
    parser.add_argument("--output", type=Path, default=ROOT / "docs/evaluations/natural-language-chat-evaluation.json")
    args = parser.parse_args()
    selected = [case for case in CASES if not args.cases or case[0] in args.cases]
    if args.cases and "web_zone_followup" in args.cases and "web_zone" not in args.cases:
        selected.insert(0, next(c for c in CASES if c[0] == "web_zone"))
    manager = init_sdk()
    models = {name: manager.catalog.get_model(name) for name in ("qwen2.5-1.5b", "qwen3-embedding-0.6b")}
    if any(not model.is_cached for model in models.values()):
        raise RuntimeError("Both models must already be cached. No download was started.")
    report = {"path": "Streamlit UI callbacks -> ChatJob -> CancellableChatClient -> real cached models",
              "prompts_name_sources_or_tools": False, "records": [],
              "implementation_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                  for name in ("app.py", "research_workflow.py", "rag_core.py", "agent_roles.py", "space_mcp.py")}}
    loaded, ui = [], AppTests()
    try:
        for name, model in models.items():
            if not model.is_loaded:
                print("Loading cached", name, flush=True)
                model.load()
                loaded.append(model)
        ui.setUp()
        ui.initialize.return_value = manager
        ui.loader.side_effect = lambda manager, name, *a, **kw: models[name]
        with closing(sqlite3.connect((ROOT / "knowledge_base.db").as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(ui.knowledge_db)) as target:
                source.backup(target)
        for path in (ROOT / "source_documents").glob("*"):
            if path.is_file():
                shutil.copyfile(path, ui.documents / path.name)
        store = SourceStore(ui.root / "connected_sources")
        with closing(sqlite3.connect((ROOT / "connected_sources/sources.db").as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(store.catalog)) as target:
                source.backup(target)
        for source in store.list("database"):
            shutil.copyfile(ROOT / "connected_sources" / (source["id"] + ".sqlite"), store.root / (source["id"] + ".sqlite"))
        chat_history.set_setting("answer_mode", "grounded")
        chat_history.set_setting("connected_research", "on")
        original_progress = chat_jobs.ChatJob.progress

        def progress(job, label):
            print(" ", label, flush=True)
            original_progress(job, label)

        original_supported = rag_core._supported_answer

        def supported(answer, sources, question="", **kwargs):
            accepted = original_supported(answer, sources, question, **kwargs)
            if not accepted:
                print("  Rejected writer draft:", repr(answer), flush=True)
            return accepted

        with patch.object(chat_jobs.ChatJob, "progress", progress), patch.object(rag_core, "_supported_answer", supported):
            app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=240).run()
            for index, case in enumerate(selected):
                key, question, _, _ = case
                if index and key != "web_zone_followup":
                    app.button(key="new_chat").click().run()
                print("\nCASE", key, "QUESTION:", question, flush=True)
                started = time.perf_counter()
                try:
                    app.chat_input[0].set_value(question).run(timeout=240)
                    ui.assert_clean(app)
                    session_id = app.session_state["active_session_id"]
                    message = chat_history.get_messages(session_id)[-1]
                    reasons = assess(case, message)
                    record = {"case": key, "question": question, "passed": not reasons, "failure_reasons": reasons,
                              "elapsed_seconds": round(time.perf_counter() - started, 2), "message": message}
                except Exception as exc:
                    record = {"case": key, "question": question, "passed": False,
                              "failure_reasons": [type(exc).__name__ + ": " + str(exc)]}
                report["records"].append(record)
                report["passed"] = sum(record["passed"] for record in report["records"])
                report["total"] = len(report["records"])
                args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
                print("RESULT:", json.dumps({k: record[k] for k in ("case", "passed", "failure_reasons")}), flush=True)
                if "message" in record:
                    print("ANSWER:", record["message"]["content"], flush=True)
        print("REPORT:", args.output, "SCORE:", report["passed"], "/", report["total"], flush=True)
    finally:
        if hasattr(ui, "context"):
            ui.tearDown()
        for model in reversed(loaded):
            model.unload()


if __name__ == "__main__":
    main()
