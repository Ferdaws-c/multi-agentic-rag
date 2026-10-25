"""Beginner-facing connection setup and visible research handoffs for Space."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
import sys
from urllib.parse import urlsplit

import pandas as pd
import streamlit as st

from source_connections import SourceStore, example_database, identifier


def _saved_at(value: str | None) -> str:
    """Keep source timestamps readable while retaining their time zone."""
    if not value:
        return "Save date unavailable"
    try:
        saved = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if saved.tzinfo is None:
            return saved.strftime("%d %b %Y · %H:%M")
        return saved.astimezone(timezone.utc).strftime("%d %b %Y · %H:%M UTC")
    except ValueError:
        return value


def _inclusion(store: SourceStore, source: dict):
    included = st.toggle(
        "Use in answers", value=bool(source["enabled"]), key=f"include_{source['id']}",
        help="Include this source when Agentic research is on.",
    )
    if included != bool(source["enabled"]):
        store.set_enabled(source["id"], included)
        st.rerun()


def _remove(store: SourceStore, source: dict):
    st.divider()
    confirm = st.checkbox("Confirm removal", key=f"remove_confirm_{source['id']}")
    if st.button("Remove source", key=f"remove_source_{source['id']}", disabled=not confirm):
        store.remove(source["id"])
        st.session_state.pop(f"sql_result_{source['id']}", None)
        st.rerun()


def show_databases(store: SourceStore):
    st.subheader("Databases")
    st.write("Connect a SQLite file to ask about its tables and rows.")
    st.caption("Space uses a read-only local copy.")
    upload = st.file_uploader("Choose a SQLite database", type=["db", "sqlite", "sqlite3"], key="database_upload")
    if st.button("Connect database", type="primary", key="connect_database", disabled=upload is None):
        try:
            store.add_database(upload.name, upload.getvalue())
            st.success("Connected. Your database is ready for questions.")
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
    databases = store.list("database")
    if not databases:
        st.caption("Try it with a sample of three SmartHome products.")
        if st.button("Try example database", key="example_database", icon=":material/science:"):
            store.add_database("Space_example.sqlite", example_database())
            st.rerun()
    with st.expander("What can I ask?"):
        st.markdown('Try **“How many products are there?”** or search for a name or value in your tables.')
        st.caption("Agentic research can choose counts, totals, averages, and filters from your schema. Advanced read-only SQL is also available; open a database below for direct control.")
    if databases:
        st.markdown("#### Connected databases")
    for source in databases:
        with st.container(border=True):
            title, toggle = st.columns([3, 1.4], vertical_alignment="center")
            title.write(source["name"])
            title.caption("SQLite · Read-only")
            with toggle:
                _inclusion(store, source)
            with st.expander("Tables & SQL", key=f"database_details_{source['id']}"):
                try:
                    schema = store.database_schema(source["id"])
                    for table in schema["tables"]:
                        st.caption(f"{table['table']} · " + ", ".join(column["name"] for column in table["columns"]))
                    st.caption(schema["limits"] + " Read-only queries return up to 50 rows within two seconds.")
                    first_table = schema["tables"][0]["table"]
                    with st.form(f"sql_form_{source['id']}"):
                        sql = st.text_area("Read-only SQL", value=f"SELECT * FROM {identifier(first_table)} LIMIT 20", key=f"sql_{source['id']}")
                        if st.form_submit_button("Run query", disabled=not source["enabled"]):
                            st.session_state[f"sql_result_{source['id']}"] = store.database_query(source["id"], sql)
                    result = st.session_state.get(f"sql_result_{source['id']}")
                    if result:
                        st.dataframe(pd.DataFrame(result["rows"], columns=result["columns"]), hide_index=True, width="stretch")
                        st.caption(f"Queried {_saved_at(result['queried_at'])}" + (" · Some rows or long values are shortened" if result["truncated"] else ""))
                except Exception as exc:
                    st.error(str(exc))
                _remove(store, source)


def show_web_pages(store: SourceStore):
    st.subheader("Web pages")
    st.write("Save a public page to search its content and cite the original link.")
    st.caption("Answers use the pages you add. Refresh a saved page to update it.")
    with st.form("web_connection_form", clear_on_submit=False):
        url = st.text_input("Page URL", placeholder="https://example.com/guide", key="web_source_url", help="Use a public HTTPS page. Pages that require a login or JavaScript may not be readable.")
        if st.form_submit_button("Add web page", type="primary"):
            try:
                with st.spinner("Saving page…"):
                    store.add_web(url)
                st.rerun()
            except Exception as exc:
                st.error(str(exc))
    pages = store.list("web")
    if pages:
        st.markdown("#### Saved pages")
    for source in pages:
        with st.container(border=True):
            title, toggle = st.columns([3, 1.4], vertical_alignment="center")
            title.write(source["name"])
            source_url = source["resolved_url"] or source["url"]
            title.caption(f"{urlsplit(source_url).netloc} · Saved {_saved_at(source['fetched_at'])}")
            with toggle:
                _inclusion(store, source)
            original, refresh = st.columns([1, 1], vertical_alignment="center")
            original.link_button("Open original page", source_url, icon=":material/open_in_new:")
            with refresh:
                if st.button("Refresh page", key=f"refresh_web_{source['id']}", icon=":material/refresh:"):
                    try:
                        with st.spinner("Updating page…"):
                            store.refresh_web(source["id"])
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
            with st.expander("Saved text & settings", key=f"web_details_{source['id']}"):
                st.text(store.get(source["id"])["content"][:12_000])
                st.caption("Preview shows up to 12,000 characters." + (" This page was shortened when saved." if source["truncated"] else ""))
                _remove(store, source)


def show_mcp_setup(workspace: Path):
    st.subheader("Connect to another AI app")
    st.write("Use your Space sources from an app that supports MCP.")
    st.caption("Download the configuration and add it to your app's MCP settings.")
    config = {"mcpServers": {"space": {"command": sys.executable, "args": [str(workspace / "space_mcp.py"), "--workspace", str(workspace)]}}}
    text = json.dumps(config, indent=2)
    st.download_button("Download MCP configuration", text, file_name="space-mcp.json", mime="application/json", key="download_mcp")
    with st.expander("Configuration & access"):
        st.caption("MCP (Model Context Protocol) lets AI apps use tools. This configuration starts Space's local server and gives the app access to your connected sources.")
        st.code(text, language="json")
        st.markdown("**Available tools**")
        st.code("list_sources\ndocument_search\ndatabase_schema\ndatabase_aggregate\ndatabase_query\ndatabase_search\nweb_search\nweb_refresh", language="text")
        st.caption("Database queries are read-only. Web search reads saved pages; refresh fetches their latest text. Document search uses the local index.")


def show_research_trace(trace: list[dict], metadata: dict | None = None):
    """Expose concise decisions and tool receipts, never private chain of thought."""
    metadata = metadata or {}
    with st.expander("How Space researched this", icon=":material/account_tree:"):
        mode = metadata.get("research_mode", "classic")
        if mode == "agentic":
            st.markdown("**AI-directed multi-agent research**")
            if metadata.get("agentic_status") == "degraded" and metadata.get("status") == "answered":
                st.warning("Research completed with source limitations. Check the warnings and original evidence.")
            elif metadata.get("agentic_status") in {"degraded", "unavailable"}:
                st.warning("Research did not complete. Read the steps below before relying on the result.")
        else:
            st.caption("Classic search · fixed routing rules")
        if metadata.get("research_rounds") is not None:
            rounds = metadata["research_rounds"]
            st.caption(f"{rounds} research round{'s' if rounds != 1 else ''}")
        if metadata.get("tool_calls") is not None:
            st.caption(f"{metadata['tool_calls']} MCP tool call(s)")
        if metadata.get("stop_reason"):
            st.caption("Stopped: " + str(metadata["stop_reason"]).replace("_", " "))
        for step in trace:
            raw_status = step.get("status", "unknown")
            status = {"complete": "Done", "partial": "Partial results", "no_matches": "No matches", "error": "Unavailable", "skipped": "Skipped", "retry": "Search revised"}.get(raw_status, str(raw_status).replace("_", " ").capitalize())
            role = str(step.get("agent", "Research step"))
            round_label = f"Round {step['round']} · " if step.get("round") else ""
            st.markdown(f"**{role}** · {round_label}{status}")
            origin = {"model": "AI decision", "rule": "Programmed check", "tool": "MCP tool result", "system": "System step"}.get(step.get("decision_source"))
            if origin:
                counts = f" · {step['evidence_count']} evidence item(s)" if step.get("evidence_count") is not None else ""
                elapsed = f" · {step['elapsed_ms']} ms" if step.get("elapsed_ms") is not None else ""
                st.caption(origin + counts + elapsed)
            if step.get("detail"):
                st.write(str(step["detail"]))
            for task in step.get("tasks", []):
                if isinstance(task, dict):
                    st.caption(f"Assigned to {task.get('specialist', 'source')}: {task.get('query', '')}")
            if step.get("missing"):
                st.caption("Missing evidence: " + "; ".join(str(item) for item in step["missing"]))
            if step.get("evidence_ids"):
                st.caption("Selected evidence: " + ", ".join(str(item) for item in step["evidence_ids"]))
            for task in step.get("followups", []):
                if isinstance(task, dict):
                    st.caption(f"Proposed next search ({task.get('specialist', 'source')}): {task.get('query', '')}")
            if step.get("tool"):
                st.caption("Tool: " + str(step["tool"]))
                if step.get("arguments"):
                    st.code(json.dumps(step["arguments"], ensure_ascii=False, indent=2), language="json")
            retrieval_query = step.get("retrieval_query")
            arguments = step.get("arguments") or {}
            original_query = arguments.get("query") if isinstance(arguments, dict) else None
            if isinstance(retrieval_query, str) and retrieval_query != original_query:
                st.caption("Query used for retrieval · Programmed cleanup")
                st.code(retrieval_query, language="text")
            if step.get("executed_sql"):
                st.caption("Executed read-only SQL")
                st.code(str(step["executed_sql"]), language="sql")
                if "query_parameters" in step:
                    st.caption("Bound parameters: " + json.dumps(step["query_parameters"], ensure_ascii=False))
                if step.get("source_id"):
                    st.caption("Database source: " + str(step["source_id"]))
        if mode == "agentic":
            st.caption("Specialized AI roles share your selected local model. Searches use MCP; the evaluator can request another bounded round. These are decision summaries and tool inputs, not hidden reasoning.")
