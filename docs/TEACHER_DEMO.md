# Demonstrating Space to your teacher

The current [recorded demonstration](teacher-demonstration.json) passed its
focused document/database/actual-web-page question with Qwen 2.5 Research 1.5B.
It produced a correct generated answer in 135.208 seconds across three rounds,
including real evaluator-directed follow-up searches through MCP. This is one
focused case, not a seven-case pass or a guarantee for every question or grade.

## Prepare three source types

1. Start Space with `./start.command` and open http://127.0.0.1:8501.
2. In **Library → Documents**, check that the included SmartHome Hub documents
   are indexed. If needed, use **Refresh index**. The exact questions below
   assume these sample facts; questions about your own uploads must match their
   actual contents.
3. In **Library → Databases**, use the labelled `Space_example.sqlite` connection
   if it already exists. **Try example database** creates it when no databases
   are connected. It contains three sample products. Leave **Use in answers** on
   for the intended database.
4. In **Library → Web pages**, save **https://example.com/**. This is a public
   demonstration page with a short explanation of Example Domain. Leave it on.
   Space searches the saved snapshot; it does not search the entire internet.
5. In **Chat → Chat settings**, leave **Agentic research** on, use **All
   documents** for a sample-only library or select the intended document scope,
   and choose **AI answer** to match the recorded generated-answer demonstration.
   **Exact quotes** also retains the AI research agents. In **Settings**, choose
   **Qwen 2.5 · Research** (1.5B), the default for new
   workspaces. Earlier saved model preferences are preserved, so check this
   setting in an existing workspace. It offers more planning capacity than
   Compact (0.5B); retain a completed live evaluation for your demonstration.
   Planning and evaluation need the local chat model even in
   **Exact quotes** mode.

Turn off **Use in answers** for unrelated database/web connections during this
sample demonstration. If an existing workspace has other data and the sample
database button is unavailable, the isolated CLI below supplies the exact sample
corpus in its own temporary workspace.

## Show one source at a time

Start separate chats and ask:

- Documents: **“How long is the hardware warranty?”**
- Database: **“How many products are in the connected database?”**
- Saved web: **“What is the saved Example Domain page for?”**

After each answer, open **sources**. Confirm the original passage or database
result supports what the answer says. Database evidence includes the actual SQL
and bound parameters, including SQL built by the typed aggregation tool;
web evidence includes its original URL and save date.

## Demonstrate coordination across sources

Ask:

> Use all three source types: report the hardware warranty from the document,
> the total product count from the database, and what the saved Example Domain
> web page is for. Cite each source.

This is the exact `combined_live_sources` evaluation question. Its web evidence
must come from the actual saved Example Domain page, alongside the document
warranty and database count. The UI exposes provenance through **Sources** under
the answer; generated prose has no enforced per-claim inline citations.

Open **Details → How Space researched this**. Explain the execution record:

1. The **planner** makes an AI decision about which specialists should work.
2. The **source specialist roles** prepare queries for their available MCP tools.
   They receive the original question and use short, fact-focused searches for
   their own subquestion. The native web worker searches enabled saved pages
   without choosing a single source ID. Library inclusion switches control which
   pages participate, subject to the documented search cap. A recognized complete
   saved-page title with page wording, such as **Example Domain web page**, further
   restricts allowed web evidence. Inspect the rule-labelled scope step; an
   unrelated shipping page cannot substitute for that named page.
3. The **MCP tool results** show what was actually retrieved. Their tool names,
   arguments, evidence counts, and failures are visible. For `database_aggregate`,
   the AI chooses the table, operation, column, and filters; the connector
   validates them and constructs parameterized read-only SQL. Inspect **Executed
   read-only SQL** and **Bound parameters** to verify that implementation.
   Advanced `database_query` instead uses validated model-written SQL.
4. The **evaluator** decides whether evidence covers the requested facts. If
   needed, it can request another round with changed queries or sources, up to
   the configured limit. The system coordinator dispatches validated follow-ups.
   A successful first round does not need a retry.
5. The **writer** produces checked AI prose, or original quotes if that style was
   chosen. Open **Sources** for the associated original passages and provenance.
   The trace records why the workflow stopped.

Check that each claimed source type actually appears in the evidence. If one is
missing, describe the incomplete result accurately and inspect its trace; do not
say all three participated simply because they were connected.
Grounding checks assess whether claims are supported; they do not guarantee
complete coverage of the question. Compare the answer with every requested fact
and inspect the original evidence.

## Demonstrate an honest boundary

Ask **“What will the stock price of SmartHome Hub be next year?”** The provided
sources do not establish a future stock price. Research should either report the
missing evidence or stop at its bounded limit. It must not invent a prediction.
An evaluator decision is a model judgment, so inspect that decision and the
sources too.

To demonstrate revised searches, use a question that your sources really answer
but where the initial search misses the wording. A retry is driven by the
model's evaluation; the UI does not fabricate a fixed number of rounds for a
presentation. **Exact quotes** can help show the retrieved facts separately from
answer-writing quality.

## Describe the implementation precisely

“Space uses multiple specialized AI roles sharing one local model: planner,
source specialists, evaluator, and writer. It uses real MCP tools for documents,
read-only SQLite data, and saved web pages. The evaluator can request bounded
search revisions, and every tool call keeps its evidence and provenance.”

The source specialists are roles, not separate model downloads. Calls to the
shared model are serialized; independent tool I/O may run concurrently. Fixed
validation and grounding checks sit alongside the AI decisions and are labelled
separately. Greetings and document-overview shortcuts bypass research.

Offline tests use scripted clients so they are repeatable. Passing those tests
verifies the orchestration contracts and error handling; the live trace is what
shows that the selected local model actually made the planning and evaluation
decisions. If the model is unavailable or returns invalid output, Space discloses
incomplete/unavailable research instead of silently calling fixed rules agents.

## Reproduce a live-AI evaluation without touching your workspace

`agentic_evaluation.py` creates a temporary corpus instead of reading or changing
your app documents, index, chats, or settings. It uses the actual cached local
chat model for research roles and the actual cached embedding model for document
and query vectors. Missing models stop the run; the CLI never downloads them.

List the cases without loading models, then run a one-question smoke check:

```sh
.venv/bin/python agentic_evaluation.py --list-cases
.venv/bin/python agentic_evaluation.py --model qwen2.5-1.5b --case doc_warranty --output scratch/agentic-smoke.json
```

To reproduce the focused teacher demonstration with generated writing and an
actual public-page fetch:

```sh
.venv/bin/python agentic_evaluation.py --model qwen2.5-1.5b --live-web --case combined_live_sources --answer-mode grounded --output scratch/teacher-demonstration.json
```

Run all five fixture cases and retain the full JSON execution record:

```sh
.venv/bin/python agentic_evaluation.py --model qwen2.5-1.5b --output scratch/agentic-evaluation.json
```

The corpus is deliberately small and synthetic: a 3-year hardware warranty, the
three-product SQLite sample (two products have stock greater than 30), and a
clearly labelled 4-day shipping web snapshot. The `.example` snapshot URL is
never contacted. Tests cover document retrieval, filtered SQL count, saved-page
retrieval, a coordinated three-source question, and refusal of an unsupported
future-price question. The temporary corpus is deleted when the run ends.

Exact quotes is the default final output; planner, specialists, and evaluator
still make real native AI calls. That default validates research without asking
the writer to generate new prose. Add `--answer-mode grounded` to test generated
writing too, then inspect `result.answer_method`: `generated` identifies accepted
AI prose; `extractive` identifies original-source output, including a grounding
fallback. A passing research-only report does not establish generated-writer
quality. Select an already cached model with `--model`; the compact
0.5B model may fail planning or structured decisions, and failures remain in the
report. This fixture score is not a general accuracy or teacher-grade claim.

Initial live trials exposed real limits: Compact produced weak or invalid
research decisions, and a Phi 3.5 trial on this Mac took about 162 seconds for
its first planner decision, exceeding the then-configured 120-second research
budget. That slow trial was stopped; it was not a passing evaluation. The current
default research budget is 180 seconds, checked between calls. The CLI has no
interactive Stop control; the chat UI separately supports cancelling its active
native chat request through **Stop** beside the composer. More model
capacity alone does not establish acceptable latency or correct orchestration.
Keep unsuccessful trials separate from the completed JSON report for whichever
model you finally demonstrate. Historical trials and diagnostics are preserved in
[the evaluation archive](evaluations/README.md).

The report contains per-case expectations and pass/fail checks, answer status
and method, latency, rounds, stop reason, provenance, and every actual research
trace. It verifies model-labelled planner/evaluator steps and MCP receipts, not
just whether the answer happened to include the expected number. A failed run
is evidence of a limitation to investigate, not a result to hide.

For an explicitly networked demonstration, `--live-web` additionally fetches
`https://example.com/` and enables two real-page cases: `live_web` asks for the
page's purpose, and `combined_live_sources` combines that purpose with document
warranty and database count in the exact question above. The five fixture cases
plus these two cases make a seven-case full run. The 4-day shipping case remains
a labelled synthetic fixture. No internet-wide search occurs:

```sh
.venv/bin/python agentic_evaluation.py --model qwen2.5-1.5b --live-web --output scratch/agentic-seven-case-evaluation.json
```

To check just the teacher's combined live-source question:

```sh
.venv/bin/python agentic_evaluation.py --model qwen2.5-1.5b --live-web --case combined_live_sources --output scratch/agentic-combined-live.json
```

Inspect the completed report before presenting the run's outcome. A case being
available in the CLI does not mean it passed a live model evaluation.

Exit codes: `0` means all requested checks passed, `1` means at least one case
failed, and `2` means setup could not complete. `--max-rounds` (1–5) and
`--time-budget` control bounded runs. Time is checked between calls; native
inference already in progress cannot be forcibly cancelled by this CLI.

Hosting is separate from this demonstration. The current app is a local,
single-user workspace; do not publish personal source documents or chat history
as a shared public demo.
