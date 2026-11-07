# Mapping the requested extension to Space

The request provided was: add **multiagentic RAG**, support multiple source
formats such as documents, databases and internet sources, and use **MCP-like
interfaces**. Space implements real MCP, rather than only a similarly shaped
Python interface.

The current [recorded teacher demonstration](teacher-demonstration.json) passed
one focused three-source case using actual local AI decisions and MCP, with
evaluator-directed follow-ups across three rounds and a correct generated answer.
The [validation record](VALIDATION.md) also records 307 passing offline tests.
This is a focused demonstration, not a claim that every question or the wider
seven-case suite passes.

| Requested capability | Implementation | How to demonstrate it |
| --- | --- | --- |
| Multiple cooperating AI agents | Separate local-model contexts for planner, document/database/web researchers, evaluator, and optional AI answer writer | Open an answer's Details and inspect the AI decisions and tool receipts |
| Agentic research | An AI planner chooses initial tasks; the evaluator can propose revised queries or sources, which the system coordinator dispatches directly in the next round | Inspect rounds, evaluator follow-ups, the system-labelled coordinator, missing information and stop reason |
| Document RAG | Local embeddings plus keyword retrieval over PDF, DOCX, TXT, Markdown, CSV and JSON evidence | Ask a document question and inspect its original passage; PDFs retain page metadata when available |
| Database source | Managed SQLite copy; AI selects typed aggregates and filters from its schema, or advanced read-only SQL | Ask for products with stock greater than 30; inspect the model's aggregate arguments, executed COUNT SQL, bound value, and result |
| Internet source | Add a public HTTPS page, preserve its URL and fetch time, and retrieve its saved text; explicitly requested freshness can enable refresh | Add Example Domain, ask what the page is for, and inspect the URL and timestamp |
| MCP interface | Typed discoverable tools, structured results and source resource; both in-process protocol and external stdio transport | Use Library → MCP connection or run the external-client regression test |
| Evidence and inspection | Original passages, SQL and parameters, URLs, dates, model/tool distinctions, rounds, failure reasons; deduplication preserves distinct provenance | Open Sources and Details or export the conversation; compare the actual receipts for revised searches |
| Bounded recovery | Rejected specialist decisions are isolated; successful work is retained for evaluation, and retries have round, tool and time budgets | Inspect rejected attempts, recovery tasks, source warnings and why the run stopped |

These agents share one selected local model. They have different instructions
and validated responsibilities; they are not six separate downloaded models.
New workspaces and the launcher default to **Qwen 2.5 · Research**
(`qwen2.5-1.5b`); saved preferences and explicit environment defaults remain
respected. The system coordinator is programmed dispatch, not another AI agent.
It executes validated evaluator follow-ups without asking a second planner to
replace that decision; the source specialists then choose their own tool calls.
Exact quotes keeps the AI research agents and changes the final answer style.
Quick search is an explicit simpler mode and is not labelled agentic research.

An explicit request to use available documents, databases, or saved web pages is
enforced as minimum planner coverage by the output grammar and Python validation.
The grammar reserves requested source kinds; the AI supplies their concrete
queries and chooses any additional work. Without explicit kinds, it chooses
those too. No task queries are supplied as a fallback for the model.
The evaluator's selected evidence must also cover the
requested types. Source instructions are distinguished from subject matter:
**“Explain SQL joins in this document”** does not make database retrieval mandatory
merely because the topic includes SQL.

Evidence with the same text can have different provenance. Database receipts
retain source ID, SQL, and bound parameters; web receipts retain source ID, URL,
and fetch date; document receipts retain page, section, and chunk location when
available. These identities participate in deduplication, so a revised query or a
different saved-page version is not erased just because its returned text matches
an earlier result.
The **Sources** control exposes this provenance; generated prose has no enforced
per-claim inline citation mapping. Grounding checks assess support, while final
answer completeness still needs inspection against the question and evidence.

The UI requests at most three research rounds; the backend accepts up to five.
Defaults are 12 MCP calls and a 180-second research budget checked between calls.
The budget does not itself cancel in-flight inference, so this is not a hard
wall-clock deadline. A rejected specialist decision is logged and skipped while
valid tasks continue; planner/evaluator or other fatal failures can stop the run.
An incomplete or degraded result stays visible and is not silently replaced with
a classic workflow labelled as agentic.

The chat UI keeps one composer at the bottom during research and provides
**Stop**. It cancels its active native chat request, prevents subsequent work,
and never publishes a late result from a cancelled reply. Already-running model
loads or source operations may finish before their worker releases resources.

For `database_aggregate`, the AI selects the source, table, operation
(`count`/`sum`/`avg`/`min`/`max`), optional column, and filter conditions. The
connector validates the schema fields and values and builds parameterized
read-only SQL. The model's typed decision and the tool's executed SQL are shown
separately. Advanced `database_query` calls still accept model-written SQL with
validation. This separates research decisions from ordinary tool implementation;
the connector does not supply a hardcoded answer to the user's question.

The web connector works with user-connected pages. Internet-wide search,
arbitrary external MCP providers, scanned-PDF OCR, and non-SQLite database
engines are outside this implementation. A web snapshot's date is visible;
refresh failure does not establish a current fact from an older copy.
Native web workers use short factual queries across the enabled saved-page set
(subject to the documented 20-page cap); their search decisions do not narrow to
a model-selected source ID. When the original question explicitly includes a
connected page's complete saved title with page/website wording, such as "Example
Domain web page", a conservative programmed rule restricts the allowed web
sources. MCP catalog, search, and refresh enforce that scope;
another page cannot replace the named one. The trace labels this constraint as a
rule, separately from AI research decisions. Informal page references may not
match. Direct MCP/legacy calls can still specify a page ID.
Workers use the original question to focus their subquestion and treat the
planner's proposal as fallible context.

## Evidence to present

Follow [the teacher demonstration](TEACHER_DEMO.md) for a three-source question
and an unsupported question. Run `agentic_evaluation.py` for a persistent JSON
report from real local inference on isolated sample data. Its optional
`--live-web` flag adds an actual public-page fetch and two cases: `live_web`
checks that page's purpose, and `combined_live_sources` asks for document
warranty, database product count, and actual Example Domain page purpose in the
same question. Together with the five fixture cases, that is a seven-case full
run. Synthetic shipping fixtures remain labelled explicitly; they do not stand
in for the real-page evidence required by the combined live-source case.

The automated suite separately verifies orchestration, a changed search in a
second round, source restrictions, read-only tools, malformed decisions, bounded
execution, and UI integration. Scripted-client tests make these checks
repeatable; they are distinct from native-model quality measurements.

This maps the requirements shown in the supplied message. A separate rubric,
deployment requirement, or required research metric should be checked against
that rubric before submission. Hosting is a separate delivery step.
