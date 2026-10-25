# 01 Executive technical report


## 1.1 What has been built

**Assessment: Integrated MVP for a local, single-user research workspace.** Space combines a Streamlit interface, local document ingestion and hybrid retrieval, local Foundry inference, bounded AI role orchestration, read-only SQLite research and saved public-web pages. It has meaningful automated integration coverage. Release readiness is not established: clean-machine reproduction, broad native-model quality, a security review by a separate reviewer, licensing and formal requirements acceptance remain open.

The practical problem is finding and checking facts distributed among files, table data and reference pages without routinely sending those private sources to a cloud LLM. Intended users are local researchers, students and reviewers who can inspect source evidence. This user/problem interpretation is inferred from `README.md` and `app.py:652-856`; no signed stakeholder research or approved product brief was found.

## 1.2 Implemented capabilities

- Chat, persistent conversations, source dialogs, export, library management, model settings and cancellation (`app.py:210-321`, `app.py:607-856`; `chat_history.py:26-285`).
- TXT, text-based PDF, DOCX, Markdown, CSV and JSON extraction, section-aware chunking, validated embeddings and transactional replacement of the index (`ingest.py:23-30`, `ingest.py:59-178`, `ingest.py:327-415`, `ingest.py:501-555`).
- Weighted lexical plus cosine retrieval from JSON vectors stored in SQLite; no separate vector service (`rag_core.py:108-185`, `rag_core.py:339-406`).
- Model-backed planner, three source-specialist roles and evaluator; a generated-answer writer or explicitly selected quotations. Programmed dispatch is separate from model decisions (`agent_roles.py:66-133`, `agent_roles.py:542-731`; `research_workflow.py:383-791`).
- Actual MCP SDK tools, in-process client/server transport and optional external stdio server (`space_mcp.py:17-20`, `space_mcp.py:161-367`).
- Managed SQLite copies with schema validation, parameterized aggregate queries and bounded read-only SQL; web snapshots fetched only from accepted public HTTPS URLs (`source_connections.py:104-273`; `web_sources.py:18-58`, `web_sources.py:116-161`).

## 1.3 Inherited versus new

At recorded HEAD the project already had Streamlit, Foundry, SQLite, document readers, vector retrieval, chat history and a sample evaluation script. The current checkout modifies those foundations and adds the role engine, research loop, MCP server, connectors, grounding helpers, cancellation and the tests directory. This is established relative to HEAD by Git and source comparison, not proof of authorship. Later additions have no committed development history in this checkout. See 09 and `evidence/provenance-comparison.json`.

## 1.4 Execution and strengths

Observed environment: Python 3.12.4 on macOS 26.5.1 arm64, Foundry SDK 2.2.1, Streamlit 1.66.1 and MCP 2.3.0. Launcher: `./start.command`, loopback port 8501. Default chat alias: `qwen2.5-1.5b`; embeddings: `qwen3-embedding-0.6b`. Cached models enable local inference, but installation, missing model downloads and web refresh require networking. Offline operation under an OS-enforced disconnected network was not tested.

Strengths supported by code and regression results include explicit source scope, read-only query boundaries, atomic index updates, provenance metadata, failure disclosure, answer checks, bounded role outputs and tests of failure paths. These are implementation controls, not proof against all prompt injection or model errors.

## 1.5 Readiness, gaps and decisions

**New verification:** 357/357 regressions passed on the preserved final snapshot in 19.452 seconds (the earlier checkout run passed in 69.776 seconds), and 14/14 public sample questions passed in extractive mode. Native-model results are reported separately in 07; a correct native SQL answer was preserved, a correct warranty answer failed a retrieval-mode assertion, and the combined case was blocked by disk exhaustion. Those native artifacts precede the final snapshot and are not a complete evaluation of it. These small checks do not establish general accuracy or academic acceptance.

Missing/outside current scope: OCR, arbitrary web search, non-SQLite connectors, arbitrary external MCP provider management, user authentication, multi-user authorization, CI/CD configuration, a project license and approved management artifacts. Source citations exist, but generated sentences are not mapped to citations individually. Scalability and recovery objectives have no measured acceptance targets.

Before using this as the official baseline, the PM should approve scope and acceptance criteria, reconcile the dirty checkout into a reviewed version, resolve licensing, reproduce installation independently and review the security findings. The project can be reviewed now; it should not be represented as a tested release candidate or release-ready product.
