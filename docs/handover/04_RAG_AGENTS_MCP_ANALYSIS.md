# 04 RAG, agents and MCP analysis


## 4.1 Actual RAG pipeline

Inputs are readable TXT/Markdown, PDF, DOCX, CSV and JSON. pypdf extracts PDF text with one-based page metadata and warns on skipped blank/scanned pages; no OCR is implemented. DOCX extraction walks paragraphs and tables. CSV records pair values with headers; JSON preserves record keys. These formats become text evidence, not learned model weights (`ingest.py:59-178`).

Chunking detects titles/sections, keeps PDF pages separate, prefers sentence and word boundaries, targets 1,200 characters including prefix context and retains overlap up to 160 characters where feasible. It is character-based, not a fixed-token splitter. Very long headings may affect the nominal size budget. Embeddings are produced in batches of 16; counts, indices, dimensions and finite/nonzero vectors are validated. The replacement transaction starts after successful preparation and source-hash recheck (`ingest.py:23-30`, `ingest.py:245-415`, `ingest.py:501-555`).

The index is SQLite's documents table with embeddings serialized as JSON. Retrieval reads all scoped rows, builds deduplicated passages and scores them. Rank = 0.60 lexical + 0.22 nonnegative cosine + 0.18 section match. Lexical scores use term frequency-derived weights. Candidates normally need lexical >= 0.38; the agentic path can admit semantic-only candidates with cosine >= 0.55. Returned top-k is clamped to 1-12. These relevance scores are not probabilities of correctness (`rag_core.py:339-406`).

MCP document search can read a complete small scoped document when it has no more than eight passages and 12,000 characters. That path correctly reports `scoped_document`, and may avoid query embeddings. If configured semantic retrieval fails, the tool discloses lexical fallback. The standalone external server defaults to lexical retrieval (`space_mcp.py:161-172`, `space_mcp.py:229-299`).

The evaluator selects existing evidence IDs from a pool capped at 24. The writer builds a prompt from selected evidence and uses local chat inference, or returns quotations when requested. Unsupported generation gets one retry, then `generation_unavailable` with original source passages retained. No model answer is automatically substituted with quotations in AI-answer mode. Numeric, negation, feature and optional same-model claim review reduce unsupported output; no general entailment guarantee exists (`rag_core.py:676-843`).

Document evidence retains filename/section/page/chunk metadata. SQL evidence retains source, executed SQL, parameters, query time and truncation. Web evidence retains URL and fetch time. The UI provides source-level provenance; generated prose has no enforced per-sentence attribution. Web links are appended from retrieved metadata when citations are requested.

## 4.2 Agent inventory and classification

**Classification: a bounded, centrally orchestrated multi-role AI agent workflow sharing one local model.** The planner makes source-task decisions, specialists choose tools/queries, and the evaluator can direct additional research. This goes beyond ordinary fixed function dispatch in agentic mode. It does not create independently deployed models, persistent autonomous processes or peer-to-peer agents. The coordinator is programmed orchestration, and classic mode uses programmed routing rather than these AI roles.

| Role / source | Inputs and outputs | Tools and decisions | Interactions and boundary |
|---|---|---|---|
| Planner, `agent_roles.py:636-656` | Question, catalog, history, feedback / ResearchPlan | Selects available source specialists and queries; no direct tools | Coordinator validates plan and dispatches; no shell or arbitrary URL |
| Document researcher, `agent_roles.py:76-86`, `agent_roles.py:658-675` | Original request, scoped catalog, task / SpecialistAction | document_search arguments | Reads indexed evidence only inside document scope |
| Database researcher, `agent_roles.py:87-104`, `agent_roles.py:658-675` | Schema, catalog, task / bounded query action | database_search, database_query, database_aggregate | Schema and SQL guards precede read-only execution |
| Web researcher, `agent_roles.py:105-114`, `agent_roles.py:658-675` | Saved-page catalog, request / action | web_search; web_refresh only when freshness is authorized by routing | Uses enabled connected IDs, no free-form URL acquisition |
| Evidence evaluator, `agent_roles.py:677-731` | Actual evidence and requested facts / EvidenceAssessment | Selects evidence IDs, sufficient flag, missing facts, follow-up tasks | Coordinator performs next bounded round; cannot invent evidence IDs |
| Answer writer, `rag_core.py:676-843` | Selected evidence and question / generated answer or refusal | No source tools; wording and format only | Claim checks may call AgentRoles.verify_answer; exact quotes bypass final generation |

A claim reviewer is an additional model call in AgentRoles.verify_answer (`agent_roles.py:548-561`), not a separate deployed agent. All roles share model/settings locks and the same OS permissions. Permission enforcement is therefore in validation and tool execution, not in prompt wording alone.

```mermaid
sequenceDiagram
  participant UI as Streamlit
  participant C as Coordinator
  participant P as Planner AI
  participant S as Specialist AI roles
  participant M as MCP tools
  participant E as Evaluator AI
  participant W as Answer writer
  UI->>C: Question and selected source scope
  C->>M: Discover tools, sources and schemas
  C->>P: Request bounded research plan
  P-->>C: Validated tasks
  loop Until sufficient or limits reached
    C->>S: Source tasks and scoped catalog
    S-->>C: Validated tool actions
    C->>M: Execute permitted actions
    M-->>C: Sources, receipts and warnings
    C->>E: Evidence pool and original request
    E-->>C: Selected IDs or follow-up tasks
  end
  C->>W: Evidence or incomplete status
  W-->>UI: Checked answer and provenance
```

Defaults: three rounds, 12 tool calls and 180-second between-step budget. Backend permits at most five rounds, 30 calls and 600 seconds by configuration. Native inference already running can exceed the time budget; the UI has a separate cancellation mechanism. A JSON decision gets one repair attempt, then an explicit error, never a simulated AI decision (`agent_roles.py:611-634`; `research_workflow.py:680-745`).

## 4.3 MCP interface

The project imports MCPServer, Client, ToolAnnotations and SDK errors from the installed `mcp` package. The runtime discovers and invokes typed tools over SDK transport. Regression tests exercise in-process and stdio clients. This is evidence of genuine MCP integration, not only similarly named functions (`space_mcp.py:17-20`; `research_workflow.py:424-449`; `tests/test_research.py:125-157`).

| Tool / resource | Contract and effect | Boundary |
|---|---|---|
| list_sources | Scoped document/topic and connection metadata | May list disabled metadata; queries require enabled sources |
| document_search | Query <=5,000 chars, optional exact filenames/focus, limit 1-12 | Scoped document index; returns actual retrieval mode/fallback |
| database_schema | Source ID, tables/columns | Enabled copied SQLite only |
| database_query | SELECT/WITH <=5,000 chars, bindings, <=50 rows | Authorizer, read-only URI, allowed functions, two-second query budget |
| database_aggregate | Table, count/sum/avg/min/max, <=8 typed filters | Schema-checked identifiers and bound scalar parameters |
| database_search | Query, optional source ID, limit 1-8 | Bounded table/value search, no database writes |
| web_search | Query, optional connected ID, limit 1-8 | Saved snapshots, up to 20 enabled pages; no open search |
| web_refresh | Existing enabled page ID | Network GET plus local snapshot update; external hosts can invoke directly |
| space://sources | JSON source catalog resource | Same catalog scope as server instance |

Pydantic and role validation constrain schemas; tool annotations are descriptive hints, not access control. All tools except refresh are annotated read-only. The stdio entry point defaults to its workspace's entire enabled catalog and does not itself require a natural-language freshness request. That gate belongs to the app coordinator. No OAuth/remote HTTP MCP server, arbitrary provider manager or host-specific user permission store was found. The official SDK documents these transports [MCP client transports](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/client/transports.md).

## 4.4 Source support matrix

Completeness is limited to the stated behavior and observed checks. Not all encodings, office features, PDF layouts or database query semantics were tested.

| Source type | Implemented? | How it works | Source evidence | Test status |
|---|---|---|---|---|
| PDF text | Complete, bounded scope | pypdf extraction with page numbers; no OCR | `ingest.py:66-100` | Regression PDF reader mocked; separate real PDF fixture check in 07 |
| DOCX | Complete, bounded scope | Paragraph and table extraction | `ingest.py:103-133` | Real generated DOCX regression passed |
| TXT / Markdown | Complete | UTF-8 text, section chunking | `ingest.py:59-63`, `ingest.py:136-149` | Ingestion regressions and 14 sample checks passed |
| Structured database | Complete for SQLite; other engines Missing | Managed copy, schema, search, SQL and typed aggregates | `source_connections.py:104-337` | Real temporary SQLite and real MCP regressions passed |
| Internet / web | Partial against broad internet scope | Fetch explicit public HTTPS pages; saved-text retrieval | `web_sources.py:116-161`; `source_connections.py:339-377` | Fetch and safety checks; no general search engine |
| CSV / JSON | Complete as text evidence | Header-value rows or preserved JSON records | `ingest.py:152-178` | Parser/record regressions passed; no general analytics engine |
| Scanned PDF OCR | Missing | User must perform OCR externally | `ingest.py:80-90` | Explicit error-path regression passed |

