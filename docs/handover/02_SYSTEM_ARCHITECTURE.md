# 02 System architecture


## 2.1 Implemented topology

Space is a Python application served by Streamlit. The frontend and backend logic live in the same application process; there is no separate REST API backend or deployed agent service in the inspected source. The browser communicates with Streamlit. Model inference uses Foundry native bindings. SQLite stores the document index, conversation history and source catalog. Connected databases are copied into a managed directory.

```mermaid
flowchart TB
  U[Browser on local computer] --> S[Streamlit app.py]
  S --> H[Chat history and settings SQLite]
  S --> I[ingest.py document processors]
  I --> EM[Foundry embedding model]
  I --> K[knowledge_base.db]
  S --> W[research_workflow.py bounded coordinator]
  W --> A[AgentRoles planner specialists evaluator]
  A --> LM[Foundry local chat model]
  W --> MC[MCP Client in process]
  MC --> MS[space_mcp.py MCPServer]
  MS --> R[rag_core.py document retrieval]
  R --> K
  R --> EM
  MS --> C[SourceStore]
  C --> D[Managed read-only SQLite copies]
  C --> P[Saved web text in sources.db]
  MS --> F[web_refresh]
  F --> HTTPS[Validated public HTTPS pages]
  W --> WR[Answer writer and grounding checks]
  WR --> LM
  WR --> S
  X[External MCP host] -. stdio .-> MS
```

The external host path launches its own process. The diagram combines shared server code; it does not imply the external host connects to the embedded server over TCP. Defaults for external document search are lexical unless an embedding client is injected by application code. Only public-page fetch crosses the document-research boundary intentionally; SDK initialization/downloads may also need networking.

## 2.2 Component contracts

| Component and source | Inputs / outputs | Dependencies and failure behavior | Security / limitation |
|---|---|---|---|
| Streamlit UI, `app.py:13-47`, `app.py:449-856` | Uploads, questions, settings / answers, source dialogs | Calls ingestion and jobs; displays exceptions and research status | Single-user; launcher binds loopback; no app authentication |
| Ingestion, `ingest.py:59-178`, `ingest.py:327-555` | Files plus embedding client / indexed passages, warnings | pypdf, python-docx, SQLite; errors retain old index | Filename and symlink checks; no OCR or parser isolation |
| Retrieval/writer, `rag_core.py:339-406`, `rag_core.py:676-843` | Question, filters, clients / answer, status, provenance | Cosine/lexical ranking; rejected drafts produce explicit failure | Heuristic grounding plus optional same-model claim review |
| Roles, `agent_roles.py:542-731` | Catalog, task, evidence / validated plan, tool action, assessment | Foundry client; lock serializes shared settings; one repair attempt | Tool allowlists; untrusted evidence instructions; no separate OS identities |
| Coordinator, `research_workflow.py:383-791` | Question and source store / bounded trace and answer | MCP Client, asyncio, roles; errors and budgets stop research | No shell tool; time checks between inference calls |
| MCP server, `space_mcp.py:161-367` | Typed tool arguments / structured results and source resource | Official MCP SDK, Pydantic; ToolError feedback | Embedded scope checks; external host gets broader enabled workspace access |
| Connectors, `source_connections.py:63-377` | SQLite bytes, URLs, searches / rows or saved text | SQLite, web reader; failed refresh preserves snapshot | Read-only copied data; results capped; catalog plaintext |
| Web reader, `web_sources.py:18-161` | Explicit HTTPS URL / extracted text, URL, timestamp | DNS, TLS, HTMLParser; size/type/redirect errors | Public IP checks and pinned TLS; no JS, login, crawling or search engine |
| Model lifecycle, `sdk_utils.py:68-137`, `sdk_utils.py:162-343` | Model aliases, activity / local clients, memory status | Foundry manager; downloads uncached models; idle unload | No cloud API key; model cache outside repository; aliases can drift |
| Persistence, `chat_history.py:26-95`, `chat_history.py:221-285` | Sessions, messages, settings / saved records | sqlite3; some setting errors are swallowed | Plaintext content and source snapshots; no retention policy |
| Cancellation, `chat_jobs.py:23-103`, `cancellable_chat.py:9-65` | Worker, cancellation / state and native request cancel | Background threads, Foundry session APIs | Suppresses late results; cancellation cannot undo completed I/O |

`database_evidence.py:26-162` checks simple numeric predicates and separates SQL result values from filter parameters. `agent_sql_validation.py:24-90` validates query limits/schema through an in-memory schema. `feature_grounding.py:21-36` rejects a small vocabulary of unsupported features. These are bounded checks, not full semantic proof. `model_compat.py:110-156` can patch and restore known SmolLM3 cache templates; it is dormant for Qwen and not a general model converter.

## 2.3 Runtime and data flow

1. The launcher changes to the repository directory and starts Streamlit at 127.0.0.1:8501. `app.py` initializes chat tables, document directory and memory monitor; model clients are lazy cached resources.
2. An upload is validated and read. PDF text retains page numbers; DOCX paragraphs and tables retain order. CSV records get headers; JSON top-level records keep keys. Extracted sections become overlapping passages.
3. Foundry embeds passages; dimensions and finite values are checked before the SQLite transaction replaces all or one document's rows. Hash rechecks reject a source changed during indexing.
4. A question takes preflight routes for greetings or overviews, classic single-pass retrieval, or the agentic path. Scoped source names and enabled connections constrain available tools.
5. The coordinator discovers MCP tools/catalog/schema, obtains the model plan, asks specialists for validated tool requests and executes retrieval. Independent tool I/O can overlap; model calls share a lock.
6. The evaluator selects real evidence IDs or requests follow-ups. Rounds, tool counts, duplicate actions and elapsed checks bound the loop. SQL-only recovery may try a writer after inconclusive coverage review and labels the run degraded.
7. The writer produces quotations or generated text. Numeric, polarity, feature and support checks can reject generation. Source metadata and the visible execution trace are saved with the message. Web references derive from metadata, not invented model URLs.

## 2.4 Storage and external interfaces

`knowledge_base.db`: documents table with filename, content, JSON embedding, page, section, chunk index and file hash (`ingest.py:181-201`). `chat_history.db`: sessions, messages, sources, metadata and app_settings (`chat_history.py:26-67`). `connected_sources/sources.db`: source catalog and web text; `<source_id>.sqlite`: managed database copies (`source_connections.py:63-77`, `source_connections.py:104-136`). The five included source TXT files are synthetic SmartHome Hub material.

There is no application REST request/response schema. Principal interfaces are Python function contracts, Streamlit events, MCP typed tool schemas and result dictionaries. Results carry status, answer_method, sources, timings and optional research_trace, warnings and stop_reason (`rag_core.py:676-843`; `research_workflow.py:783-791`).

## 2.5 Deployment, boundaries and scale

The supported demonstrated setup is macOS arm64/Python 3.12.4. `start.command:1-5` fixes loopback and port 8501. The stdio server has no listening port. External HTTPS uses 443; model downloads contact SDK-selected endpoints. `RAG_CHAT_MODEL` supplies a default only when no saved choice exists. There are no required Azure credentials or cloud deployment files in this application.

Inference and indexed/saved-source queries can operate locally after setup. Web add/refresh and dependency/model acquisition are network operations. A hard-disconnected run remains Unverified. Scale is limited by full-table vector reads and Python scoring, serialized model calls, process-level locks and SQLite storage. No load benchmark supports a scalability claim. Future work could isolate ingestion, add vector indexing and strengthen service boundaries after measured need; these changes were not performed.
