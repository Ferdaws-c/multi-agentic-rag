# 09 Original project provenance and development history


## 9.1 What history establishes

The application repository has 91 commits at Git HEAD `170920a0483a740800071daca72c9f6aa5f477ed`. The visible history begins with a local SmartHome Hub RAG commit dated 19 July 2026. Commit messages show chat persistence, query expansion, UI work, ingestion changes and documentation before the latest committed replacement of private source documents with public SmartHome Hub samples. Commit timestamps/messages are repository evidence, not independently validated dates or author identity.

`evidence/git-history.txt` preserves commit IDs, dates and subjects. `evidence/provenance-comparison.json` compares current modules with the recorded HEAD. The README names Ferdaws-c/local-rag-intelligence-system as the preceding repository. The earlier implementation is available through local Git; a separate original Azure AI Foundry cloud project and complete AI conversation were not provided.

## 9.2 Baseline comparison

| Component | Original recorded implementation | Current inspected implementation | Change type | Evidence |
|---|---|---|---|---|
| Streamlit application | Document RAG UI and conversations | Redesigned Space chat/library/settings and connected research | Modified | HEAD:app.py versus snapshot app.py |
| Ingestion | TXT/PDF/DOCX paragraph extraction and embeddings | Added Markdown/CSV/JSON, metadata, validation, atomic updates | Modified | HEAD:ingest.py; `ingest.py:23-30`, `ingest.py:327-555` |
| Retrieval | Cached cosine retrieval in Python over SQLite vectors | Hybrid lexical/semantic/section ranking and support checks | Modified | HEAD:rag_core.py; `rag_core.py:339-406` |
| Embedding model | qwen3-embedding-0.6b alias | Same alias retained | Reused alias; surrounding code Modified | HEAD:rag_core.py and current constant |
| Runtime | Foundry SDK, prior platform-specific lifecycle code | SDK 2.2.1 setup, cache checks, lifecycle locks | Modified | HEAD:sdk_utils.py; `sdk_utils.py:68-137` |
| Chat history | SQLite session/message/settings storage | Metadata persistence and current UI use | Modified | Git diff of chat_history.py |
| Agent roles and coordinator | No such modules in HEAD | Planner, specialists, evaluator and bounded orchestration | Added relative to HEAD | agent_roles.py and research_workflow.py untracked at start |
| MCP/source connectors | No such modules in HEAD | SDK tools, SQLite copies, saved HTTPS pages | Added relative to HEAD | space_mcp.py, source_connections.py, web_sources.py |
| Grounding and SQL helpers | No separate helper modules in HEAD | Numeric/schema/feature guards; current ranking checks | Added relative to HEAD | database_evidence.py, agent_sql_validation.py, feature_grounding.py |
| Cancellation/jobs | No current helper modules in HEAD | Background jobs, native cancellation and late-result suppression | Added relative to HEAD | chat_jobs.py, cancellable_chat.py |
| Testing | Existing sample evaluation script | Modified sample CLI and 27-module regression suite | Modified / Added | test_suite.py and tests/ |
| Deployment/config | README and broad dependency minimums | Mac launcher, Streamlit config, pinned local lock | Modified / Added | requirements.txt, requirements-local.lock.txt, start.command |
| Legacy private documents | Earlier history references personal/academic documents | Latest committed source samples are public synthetic TXT | Removed from current sample set | HEAD commit message and current source_documents |
| Original Azure cloud architecture | Not established by available code/history | Current runtime is Foundry Local without cloud keys | Unverified original claim | PROJECT_REPORT.md versus source; no cloud project supplied |

No evidence supports claiming all code was written from scratch. No historical rationale, authorship percentage or AI-generated code percentage can be reconstructed reliably from filenames or coding style.

## 9.3 Concurrent changes and snapshot identity

The initial scan recorded hashes of 123 original files. During this assignment, original `rag_core.py`, `agent_roles.py` and `database_evidence.py` changed, and an existing evaluation artifact also changed. The audit tooling did not write those files. The final source snapshot therefore has its own file hashes and regression run. Initial live-model evidence carries its original implementation hashes and is not presented as native validation of the later snapshot.

The later inspected code adds ranking-answer checks, adjusts quantity/format guards and validates role actions. The source map and explicit snapshot manifest identify the exact captured implementation. This handover does not attribute those concurrent changes to a person or infer their intent beyond observed code.

## 9.4 Licensing and distribution limits

No project LICENSE or approved third-party notice file was found in the selected current repository files. A public repository URL does not itself establish redistribution permission. A dependency inventory can be generated from installed metadata, but is not a legal review or proof of license compatibility. Obtain a project license/owner decision and review package/model terms before public release.

The internal handover archive excludes raw .git objects because available history references private datasets; the current private chat/index/connected-source databases are also excluded. The commit log is included, while full historical content remains accessible only through the authorized local repository. This is an explicit safety limitation, not a claim that complete Git history was delivered. Model weights and native binary environments are not redistributed.
