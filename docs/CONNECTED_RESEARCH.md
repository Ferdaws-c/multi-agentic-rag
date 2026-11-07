# Agentic research in Space

Space coordinates model-driven research roles over documents, SQLite databases,
and saved public web pages. A planner assigns work, source specialists formulate
MCP requests, an evaluator checks coverage, and the writer produces an answer
with supporting provenance available in **Sources**. The evaluator can ask for
another bounded round with revised searches.
Each AI role uses the selected local chat model with separate instructions and
validated outputs; these are specialized roles sharing a model, not independent
models or background processes. The writer uses that model for **AI answer**;
**Exact quotes** returns original evidence without AI rewriting.

New workspaces and the launcher default to **Qwen 2.5 · Research**
(`qwen2.5-1.5b`). Existing saved model preferences remain respected, and an
explicit `RAG_CHAT_MODEL` supplies the default when no preference is saved.
Choosing a model does not establish that it will make correct research decisions;
inspect its actual trace and live evaluation.

## Set it up

1. Start Space with `./start.command` and open http://127.0.0.1:8501.
2. In **Library → Documents**, upload PDF, DOCX, TXT, Markdown, CSV, or JSON
   files. Indexing uses the local embedding model. CSV must include column
   headings; structured uploads are searched as evidence, not calculated.
3. In **Library → Databases**, add a SQLite file smaller than 25 MB. Space
   copies it into its managed folder. **Try example database** adds the labelled
   three-product sample when there are no existing database connections. If it
   was added earlier, use its existing connection card.
4. In **Library → Web pages**, add a public HTTPS URL. Space saves readable text
   and the original URL, redirect destination, and UTC fetch time. **Refresh
   page** updates the snapshot; a failure preserves the previous snapshot.
5. Leave **Use in answers** on for sources Space should use.
6. In **Chat → Chat settings**, leave **Agentic research** on. This is also
   available with documents alone. **Search scope** restricts documents; enabled
   databases and saved web pages can participate alongside them.
7. Choose **AI answer** or **Exact quotes**. Both use AI for planning, source
   specialization, and evaluation when Agentic research is on. Exact quotes
   changes the final output to original wording, not the research process.
8. Open the **sources** button and **Details → How Space researched this**.
   Inspect the evidence and actual decisions, rounds, tools, and stop reason.
   Conversation exports preserve provenance and research steps.

Switch **Agentic research** off for document-only quick search. Exact quotes in
that mode needs no chat model. The backend also exposes `research_mode="classic"`
for explicit deterministic connector workflows and offline regression tests;
those traces are labelled classic rather than agentic. The UI never silently
substitutes this mode if an AI role fails. At the chat entry point, greetings and
document overviews use the direct intent route without starting models or MCP
retrieval. The MCP `document_search` tool itself always retrieves evidence inside
the validated document scope; worker-generated search wording does not trigger
the UI's greeting, file-choice, or overview shortcuts.

## Architecture

```text
Question + selected sources
          |
    AI research planner (initial plan)
          |
    System research coordinator <---------------+
          |                                     |
    AI source specialist roles                  | evaluator's validated
          |                                     | follow-up tasks
    Validated MCP tool requests                 |
          |                                     |
    +-----+----------------+----------------+   |
    |                      |                |   |
Document search      SQLite tools      Saved-page search
Semantic + keyword   Read-only rows     Local page passages
    |                      |                |   |
    +----------------------+----------------+   |
                           |                    |
                    AI evidence evaluator ------+
                           |                  if incomplete,
                     enough evidence         within round limit
                           |
                     Answer writer
              Original quotes OR local AI + checks
                           |
              Answer + sources + research trace
```

The app uses `mcp.Client(server)` from the official MCP Python SDK. Discovery,
argument validation, tool calls, and structured results go through the SDK's
in-process protocol transport. The same `MCPServer` runs over stdio for external
hosts. Agent-proposed tool calls are constrained by role and source availability;
source content remains untrusted evidence, not agent instructions.

The planner chooses the initial tasks. When the evaluator supplies validated
follow-up tasks, the **system research coordinator** dispatches those tasks
directly in the next round; another planner call does not replace the evaluator's
decision. This coordinator is programmed orchestration, labelled **system** in
the trace. If evaluation provides no follow-up tasks, the planner may be called
again with feedback. Source specialists still make their own AI decisions about
the permitted tool requests for each assigned task.

Workers receive the original question alongside the planner's fallible proposal.
Document and web workers formulate short subject-and-fact searches for their
part of a combined question; database workers choose schema fields and typed
operations. A planner suggestion is context, not permission to invent filenames,
fields, tables, or instructions to load a page.

MCP document and web search can apply programmed query cleanup to remove
retrieval-command wording and filename-extension, underscore, or URL-syntax
noise, including dropping URL query parameters from the search terms. Remaining
subject/fact terms and numbers drive retrieval. The trace keeps the original
tool arguments and source provenance; when the effective terms differ, **Query used for retrieval ·
Programmed cleanup** shows the tool's `retrieval_query` separately. This is query
preparation rather than another AI decision. Original source evidence and
retrieval thresholds remain unchanged, and direct document quick search retains
its existing query path.

For database aggregates, the AI researcher can choose `database_aggregate` with
an actual schema table, an operation (`count`, `sum`, `avg`, `min`, or `max`),
an aggregate column when needed, and typed filter conditions. The connector
validates those choices, quotes identifiers, binds filter values, and constructs
the read-only SQL before using the existing query executor. The AI chooses the
research operation and conditions; the tool implements their database syntax.
`database_query` remains available for advanced model-written SQL, including
queries outside that typed aggregation interface. Both paths retain their exact
executed SQL and parameters in the evidence and tool trace.

Explicit instructions about which available source types to use constrain the
AI plan. For example, asking for facts **from the documents and the database**
requires both corresponding specialists in the plan. The output grammar reserves
one task slot for each explicitly requested available kind; the model writes the
actual queries and can choose additional relevant work within the limit. With no
explicit source instruction, the model chooses the kinds too. Python validation
also checks this minimum coverage and allows one repair for invalid output.
A second invalid plan is disclosed
as a failure rather than replaced with predefined research tasks. Requested
source coverage is checked again against the evaluator's selected evidence.
Topic words alone do not create a source requirement: **“Explain SQL joins in
this document”** makes SQL the topic and the document the requested source;
the word SQL does not itself require a connected database.

Each question has a bounded workflow: the UI requests at most three research
rounds, and the backend caps the configured maximum at five. AI requests share a
lock because the local model client/settings are shared; independent source I/O
can run concurrently. A tool failure is recorded and does not erase successful
evidence from other sources. A rejected specialist decision (`AgentResponseError`)
is isolated to that task: it is logged as a rejected attempt, valid specialist
tasks still run, and the evaluator can request a recovery search. The rejected
attempt is not labelled as a successful model decision. A complete answer still
needs the required evidence; a missing requested source cannot be replaced by an
unrelated successful source. Planner/evaluator failures and other fatal errors
can stop research visibly. Evidence is deduplicated and budgeted before it
reaches evaluation and writing. Grounding checks can replace unsupported generated
text with original evidence; these checks do not establish factual truth.
They assess support rather than guaranteeing that the final answer covers every
requested detail. Generated prose has no enforced per-claim inline citations;
inspect the answer and **Sources** passages, SQL, and URLs together.

Deduplication preserves distinct evidence receipts even when their returned text
is identical. Database identity includes its source ID, SQL, and bound parameters;
web identity includes its source ID, URL, and fetch date; document identity retains
page, section, and chunk location when available. Filename and content also
participate in identity. Repeated retrieval of the same receipt can be merged,
while different SQL conditions, saved-page versions, or document locations remain
available for evaluation. Retrieval scores and assigned evidence IDs do not
establish source identity.

The default budget is 12 MCP calls, including catalog and requested database
schema reads. Database schemas are inspected only after the planner selects
database work. The default 180-second research budget is checked between calls;
it is not a hard wall-clock response deadline. During a reply, the UI shows a
**Stop** button beside the bottom composer. Stop cancels the active native chat
request, prevents further research steps, and discards any late result. Model
loading or a source operation already in progress may finish in the background;
the chat becomes available immediately. Search output, SQL rows,
agent output tokens, and the accumulated evidence are also bounded.

A trace distinguishes **model**, **rule**, **tool**, and **system** steps. Each
step can include the role, round, status, concise decision, tool and arguments,
evidence count, and duration. Database tool receipts also expose `executed_sql`,
`query_parameters`, and `source_id`; Details renders the actual SQL separately
from the model's tool arguments. The answer records `research_mode`,
`research_rounds`, `stop_reason`, and `agentic_status`. Unavailable or invalid AI
role outputs stop or degrade the workflow visibly; they are never presented as
successful AI decisions. The trace shows decision summaries and execution
receipts, not private chain of thought.

Role outputs use an ordered `%json` grammar through the SDK's Lark response
format. This keeps the decision before its dependent fields, such as judging
sufficiency before selecting evidence IDs. Native trials exposed reordered
fields in the JSON-object schema transport; the grammar string preserves the
declared order without modifying the installed SDK. The
[grammar documentation](https://github.com/guidance-ai/llguidance/blob/main/docs/json_schema.md)
describes property ordering and bounded whitespace. Structure validation still
does not establish that a model's factual decision is correct.

## MCP interface

| Tool | Purpose |
| --- | --- |
| `list_sources` | Indexed filenames and connected source metadata/inclusion state |
| `document_search` | Hybrid retrieval when an embedding client is configured; keyword retrieval otherwise; optional document filter and limit |
| `database_schema` | Up to 30 ordinary tables with up to 32 columns per table |
| `database_search` | Row/value search, table structure, simple unfiltered counts |
| `database_aggregate` | Schema-validated count/sum/avg/min/max with up to eight bound AND filters; returns actual SQL, parameters, and result |
| `database_query` | One read-only SELECT/WITH, optional bound parameters, up to 50 rows |
| `web_search` | Relevant original passages from enabled saved web pages within any recognized named-page constraint; MCP/legacy callers can also pass an explicit source ID |
| `web_refresh` | Re-fetch an existing public web source and update its snapshot |

The `space://sources` resource exposes the source catalog. The server uses MCP
annotations to identify read-only tools and the network-capable refresh action.
Source contents are passed as untrusted evidence data, never as system
instructions or permission to use additional tools.

The app supplies a lazy embedding client for semantic document retrieval. A bare
external stdio server defaults to keyword search. Every document search reports
its actual retrieval mode; an unavailable embedding model can retain keyword
evidence with an explicit semantic-fallback warning.

**Library → MCP connection** provides a host configuration using absolute paths.
An external host launches this process with no network listener:

```sh
.venv/bin/python space_mcp.py --workspace /absolute/path/to/space
```

Only configure hosts that should be able to read this workspace's sources.
There is no arbitrary server-command input or unreviewed third-party MCP server
installation in the Space UI.

## SQLite boundaries

- Supported input: a SQLite database file, up to 25 MB. PostgreSQL, MySQL,
  remote connection strings, views, and virtual tables are not connected.
- Managed copies open with SQLite `mode=ro`, `query_only=ON`, and
  `trusted_schema=OFF`. An authorizer limits queries to ordinary approved
  tables and selected built-in functions. Writes, ATTACH, extension loading,
  PRAGMA changes, and multi-statement execution are blocked.
- A progress handler interrupts expensive queries after about two seconds.
  A database specialist also has an eight-second overall search budget.
  Each output has at most 50 rows and 32 columns; long text cells are bounded
  and binary cells are described without dumping their bytes.
- `database_search` matches words and values and supports simple unfiltered
  table counts. `database_aggregate` lets the AI choose a table, operation,
  optional column, and up to eight filter conditions combined with AND. Fields
  are checked against the actual schema and values are bound as parameters;
  the connector constructs the SQL from those typed choices. This interface
  does not provide arbitrary joins or grouping.
- For advanced work, the AI can write a `database_query` using the supplied
  schema, including joins. The same read-only authorizer and time/row limits
  apply. A generated query or typed aggregate is not guaranteed to answer the
  intended question; inspect the actual arguments, SQL, and result.
  Before execution, raw agent-written SQL is compiled with `EXPLAIN` against empty
  in-memory tables copied from the inspected schema. This detects invalid
  names and bindings without running the query or touching source data. The
  model can repair a rejected query; this check does not write SQL for it or
  establish that its conditions answer the question.
  The SQL editor provides direct control.
- Source metadata preserves SQL, bound parameters, and UTC query time.

## Web boundaries

- Fetches only explicitly added public HTTPS pages; no open-web search,
  link crawling, cookies, credentials, browser execution, or API keys.
- DNS addresses must all be public. The connection is pinned to a validated
  IP while TLS still validates the original hostname. Every redirect is
  revalidated. Localhost, private networks, metadata endpoints, nonstandard
  ports, and credential-bearing URLs are rejected.
- Responses must be readable HTML/text, at most 1.5 MB. Up to 180,000 extracted
  characters are saved. Scripts, styles, menus, and embedded frames are ignored.
  Snapshot truncation is visible in Library.
- A web search considers up to 20 enabled pages per call; a limited search is
  disclosed in the research steps. Disable unused pages to focus retrieval.
- Native AI `web_search` decisions supply a short query and optional result
  limit, without model-selected `source_id` narrowing. They search the enabled
  snapshot set within the page cap above, unless the original question explicitly
  names a connected page by its complete saved title with page/website wording,
  such as "Example Domain web page". Recognized references
  restrict the allowed web sources: the MCP catalog, search, and refresh enforce
  that scope, so a different page cannot substitute for the named page. This
  conservative title match is a programmed rule shown in the research steps;
  it is not another AI decision or a guarantee that every informal page reference
  will be understood. Explicit source-ID filtering remains
  available to direct MCP and legacy callers. Refreshing a specific connected
  page still requires its source ID and the user's explicit freshness request.
- Ordinary questions search the saved snapshot locally. When a question
  explicitly asks for a fresh/current version, the web specialist may use
  `web_refresh` for an already enabled page, then search the updated snapshot.
  An external guard enforces this freshness requirement; the model cannot
  introduce arbitrary URLs. Add/refresh contacts the page without sending the
  user's question to the website. The fetch date is visible in evidence; it is
  not a claim that the content remains current.

## Validate

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python test_suite.py --mode extractive
```

The connection tests use real temporary SQLite databases and mocked public-page
responses. Workflow tests exercise the actual MCP protocol with scripted AI
responses, including tool validation, retries, source isolation, incomplete
evidence, source-instruction coverage and planner repair, provenance-preserving
deduplication, and model failures. AppTest covers forms, SQL, inclusion switches,
agentic defaults for document-only workspaces, persistence of rounds and trace
metadata, and no-model greeting/overview shortcuts. Scripted clients verify
control flow, not the selected real model's reasoning quality. Tests do not
modify user documents.

For an honest live demonstration, follow [TEACHER_DEMO.md](TEACHER_DEMO.md): use
real local AI decisions, inspect every participating source type, and show the
actual trace. A small local model may produce weak searches or invalid decisions;
those failures should stay visible rather than being replaced with a fake trace.

The evaluation CLI has five synthetic-corpus cases by default. `--live-web`
additionally enables `live_web` and `combined_live_sources`: the latter combines
the document warranty and database count with the actual saved Example Domain
page's purpose in one question. All seven requested cases must be inspected in a
completed report before describing a full run as validated.

MCP reference: [official Python client and transports](https://py.sdk.modelcontextprotocol.io/client/transports/).
