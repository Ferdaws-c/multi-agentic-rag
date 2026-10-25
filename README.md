# Space

**A local research workspace for your documents, databases, and saved web pages.**

Space brings documents, SQLite data, and public web pages into a searchable
library. Ask a question, read an answer, and open the evidence behind it.
Conversations and AI inference stay on your computer. Adding or refreshing a web
page contacts that website; ordinary questions search its saved text locally.
An explicit request for a current/fresh version can let the web agent refresh
an already connected page before searching it.

This is an improved continuation of
[Ferdaws-c/local-rag-intelligence-system](https://github.com/Ferdaws-c/local-rag-intelligence-system),
with a redesigned interface, safer document indexing, and evidence checks for
answers.

## Start here

Clone the project and create a local Python environment. Python 3.12 on Apple
silicon is the verified setup; other platforms have not been verified here.
The first model use downloads the selected chat and embedding models, so allow
internet access and several GB of free disk space. No cloud API key is needed.

```sh
git clone https://github.com/Ferdaws-c/multi-agentic-rag.git
cd multi-agentic-rag
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.lock.txt
.venv/bin/python ingest.py
./start.command
```

Open [Space at localhost:8501](http://127.0.0.1:8501). Stop it with Control-C in
the terminal. For later launches, double-click **`start.command`** or run it from
the checkout. See [LOCAL_SETUP.md](LOCAL_SETUP.md) for setup and testing details.
This repository is private: teammates need repository access before cloning.

### Test all three source types

The five sample documents are included. In **Library → Databases**, choose
**Try example database**. In **Library → Web pages**, save
**https://zoneapp.co/** and leave **Use in answers** enabled. In a new chat,
select **AI answer**, keep **Agentic research** on, and try:

- “How long are the hub and its accessories covered?” (3 years; 90 days.)
- “What power adapter does the hub need?” (12V DC, 2A.)
- “How many of our products have more than 30 in stock?” (2.)
- “Which item do we have the most of?” (Motion Sensor, 58.)
- “What's Zone? What would I use it for?”
- Follow up in that chat: “Will it alert me when someone gets home?”
- “هل أقدر أشوف تنقلات عائلتي خلال اليوم في زون؟”
- “Can I use Zone to make video calls?” (The saved page does not mention this.)

Open **sources** to check the evidence and **Details** to inspect research steps.
Web results depend on the page saved at setup time. Local chats, indexes,
connected-source copies, virtual environments, and downloaded models are not
distributed; each tester creates their own workspace. Recorded checks and their
limits are in [the natural-language evaluation report](docs/evaluations/natural-language-fix-results.md).

## How to use it

1. Use **+** in the chat composer to attach TXT, PDF, DOCX, Markdown, CSV, or JSON files,
   or add them in **Library**. Space reads their text and creates searchable passages.
   Chat uploads preserve existing documents and give different files with the same name a new filename.
2. Open **Chat** and enter a question about your documents. In **Chat settings**, search all documents,
   or choose a single file with **Search scope**. Answer style and **Agentic research** are in the same popover; agentic research is on by default, including in document-only workspaces.
   You can also ask “What's this document about?” Space offers file choices if
   the document is unclear, or shows source-backed highlights for the selected file.
3. Select the **sources** button under an answer to open its original passages in a dialog.
   PDF sources include page numbers when available.

The five included sample documents describe a SmartHome Hub. Try:

- “How long is the hardware warranty?”
- “What power adapter does the hub use?”
- “Can I use the hub without an internet connection?”

### Two answer styles

| Style | What it does |
| --- | --- |
| **AI answer** | Finds relevant passages and asks the local model for a short explanation in the question's language. Ordinary questions get a brief paragraph; explicit list, comparison, and detail requests retain their format. The writer retries a rejected answer once without relaxing evidence checks. If generation fails, Space reports that explicitly; it never substitutes copied source text. Original passages remain in the source viewer. Document overviews also use the AI writer. |
| **Exact quotes** | Returns relevant original passages without AI rewriting. With Agentic research on, the planner, specialists, and evaluator still use the local chat model. Switch Agentic research off for a document-only quick search without a chat model. |

Document questions need an index. Building that index uses the local
embedding model; semantic document search also uses that model. SQLite and saved-web retrieval tools do not need embeddings, but the AI agents deciding how to use them need the chat model. These modes help you inspect evidence; neither guarantees that
retrieval found every relevant passage or that an answer is correct.

Generated web summaries add links from retrieved source metadata when you ask
for citations. Full original passages remain available through the sources button.

### Your workspace

- **Chat:** start conversations, attach files, change the search scope or answer style, inspect
  sources, and ask a question again. Saved conversations can be renamed,
  exported as Markdown, or deleted. Source passages open on demand; research steps and answer downloads are under **Details**.
- **Library:** upload, search, preview, download, rename, or remove documents.
  Index status shows files that are new, changed, or missing. **Refresh index**
  rebuilds the library after source files change. The **Databases**, **Web pages**,
  and **MCP connection** tabs manage connected research.
- **Settings:** choose an answer style and chat model, configure idle memory
  release, release model memory immediately, and inspect local resource use.

Index updates are atomic: the old index remains usable if a document cannot be
read, embedding generation fails, or saving the replacement fails. Removing a
conversation keeps its source documents; removing a document removes its
searchable passages.

## Agentic research: multi-agent RAG through MCP

**Agentic research** is on by default in **Chat → Chat settings**. It works with
indexed documents alone, and also searches databases and saved web pages that
you enable in Library. Search scope still restricts which documents can be used.
Switch it off for the original single-pass document quick search.

1. The **AI research planner** examines the question and available sources, then
   assigns work to source specialists.
2. The **AI document, database, and web specialist roles** formulate bounded
   tool requests for their source types. Retrieval uses the real MCP Python SDK;
   document retrieval combines semantic embeddings with keyword matching.
3. The **AI evidence evaluator** judges whether the retrieved material covers
   the task. If it is missing information, another round can revise queries or
   switch sources. The UI allows three rounds; the backend never exceeds five.
4. The **answer writer** returns original evidence in Exact quotes mode or asks
   the local model for an answer, then applies grounding checks.

Natural questions do not need filenames or tool instructions. Source discovery
includes indexed document topics and bounded read-only schema inspection before
planning. Matching topics/columns establish minimum evidence coverage; the AI
still chooses queries, supporting passages and the final wording. Brand names
and pronoun follow-ups preserve the matching saved-page scope. Small selected
documents can be read in full so a top-one search cannot hide another requested
section. Numeric SQL conditions are validated before execution, and rankings
require a row query rather than a count. The writer checks translated claims
against the original page, and completion-capable clients review generated claims
independently of lexical overlap. Missing features are described as undocumented
in the supplied source, rather than assumed impossible.

These are separate AI roles sharing your selected local model, with different
instructions and validated outputs. They do not require separate model downloads.
Calls to the shared local model are serialized; independent retrieval I/O can run
concurrently. Greetings and document-overview shortcuts stay direct and do not
load the AI agents.

The cached compact 0.5B model can struggle with complex planning or structured
tool decisions. A larger selected model may improve results but needs more
memory and possibly a download; enabling this mode does not silently change it.

Open **Details → How Space researched this** to see the actual roles, research
rounds, concise decisions, MCP tool names and arguments, evidence counts, and stop
reason. An **AI decision** label means a model produced that step; programmed
checks and tool results have their own labels. This is an execution record,
not a display of private chain of thought. Agent failures are disclosed as
incomplete/unavailable research; fixed rules are not silently relabelled as AI.
Old saved chats retain the method and trace originally used.

SQLite tools include row/value search, table/column inspection, and read-only SQL.
For counts and simple aggregates, the AI selects a table, operation, and filters
through the typed `database_aggregate` MCP tool. The connector checks those choices
against the schema and builds SQL with bound parameters. Advanced questions can
use model-written `database_query` SQL. Both execute through the same read-only
validation and resource limits. Inspect the actual SQL and parameters in sources
and research details, or use the SQL editor for direct control.
The answer writer receives the returned values together with the executed SQL
and bindings. Count checks distinguish the actual result from filter thresholds;
a condition such as `stock > 30` cannot make 30 an acceptable count when SQL
returned 2. An explicitly named database constrains the database tools, and
"use only" also hides other source types from the research agents.
The connector exposes up to 30 ordinary tables and 32 columns
per table; each query has a two-second budget and a 50-row output cap.
Uploads are local copies, and write/attach/extension operations are blocked.

Web sources are **public HTTPS pages you add**, not a general internet search
engine. Login-only, paywalled, JavaScript-only, and scanned content are outside
the reader's scope. Failed refreshes preserve the last saved snapshot. Source
text is untrusted evidence, never agent instructions.

Try **Library → Databases → Try example database**, leave **Agentic research** on,
and ask “How many products are there?” or “What is the stock of SmartHome
Hub?” The example is clearly labelled and is added only when selected.

The app uses MCP's in-process transport. External MCP hosts can launch the same
tool server over stdio using the configuration in **Library → MCP connection**:

```sh
.venv/bin/python space_mcp.py --workspace /absolute/path/to/this/checkout
```

See [Connected research setup and architecture](docs/CONNECTED_RESEARCH.md) for
tool definitions, validation, and current boundaries. Use the [teacher demo walkthrough](docs/TEACHER_DEMO.md) to demonstrate actual AI decisions and distinguish them from offline tests. The integration follows the
[official MCP Python SDK](https://py.sdk.modelcontextprotocol.io/client/).

Share the [Space multi-agent RAG diagram](docs/space-multi-agent-rag-v2.png)
to explain the AI roles, MCP tools, and bounded follow-up loop. The diagram
describes the workflow; model-quality measurements are recorded separately in
[validation](docs/VALIDATION.md).

## What RAG means

**Retrieval-Augmented Generation** is an open-book approach to answering:

1. **Retrieve** passages related to your question.
2. **Augment** the question with those passages.
3. **Generate** an answer using the supplied evidence.

Adding files does not train a new model. Space uses a pretrained local model and
supplies relevant text when answering. Its search combines meaning-based
embeddings with word matches, keeps document sections together, and preserves
source metadata. It checks generated text for unsupported facts and numbers
before showing it. When the evidence is insufficient, it says so.

## Set up this checkout on a Mac

Python 3.12 and Apple silicon are the verified setup for this workspace. Initial
package installation and model downloads require internet access. Once the
needed models are cached, document processing and answers can run locally
without cloud API keys or a separate Foundry CLI service.

From the root of this updated Space checkout:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.lock.txt
.venv/bin/python ingest.py
./start.command
```

Run the commands from the repository root; there is no `final_project/`
subdirectory. The lock file records the versions installed for this Mac setup.
`requirements.txt` lists the main dependencies.

New workspaces and the launcher default to **Qwen 2.5 · Research**
(`qwen2.5-1.5b`) for agentic planning. An existing model preference saved in
Settings takes priority; an explicit `RAG_CHAT_MODEL` value supplies the default
when there is no saved preference. Compact (`qwen2.5-0.5b`) remains available
for a smaller footprint; these defaults do not overwrite a saved choice.
`qwen3-embedding-0.6b` builds the document index. Foundry selects the
supported device; this Mac uses cached CPU variants. Other model choices may
require a download, more disk space, and more memory. The app checks available
disk space before starting uncached model downloads.

## Checks and evaluation

Run the offline regression tests. They use temporary files, temporary databases,
and scripted model clients rather than modifying your documents. They verify contracts and failure paths; passing them does not establish real-model planning quality:

```sh
.venv/bin/python -m unittest discover -s tests -v
```

Evaluate the included sample-document questions in either mode:

```sh
.venv/bin/python test_suite.py --mode extractive
.venv/bin/python test_suite.py --mode grounded --model qwen2.5-1.5b
```

The grounded evaluation uses the local AI models. Rebuild the index with
`.venv/bin/python ingest.py` if the sample documents have changed.

## Files and local data

| File or folder | Purpose |
| --- | --- |
| `app.py`, `app_styles.py` | Space interface and visual design |
| `rag_core.py` | Retrieval, evidence selection, and answer checks |
| `research_workflow.py`, `agent_roles.py` | AI planner, source specialists, evaluator, bounded retries, and answer writing |
| `agent_sql_validation.py` | In-memory compilation of agent SQL against inspected table and column names |
| `space_mcp.py` | Discoverable MCP tools, resources, and external stdio server |
| `source_connections.py`, `web_sources.py` | Read-only SQLite copies, saved HTTPS pages, and provenance |
| `connections_ui.py` | Database, web page, MCP setup, and research trace screens |
| `ingest.py` | Document readers, chunking, and atomic index updates |
| `sdk_utils.py` | Foundry initialization, model loading, and memory lifecycle |
| `chat_history.py` | Saved conversations and settings |
| `source_documents/` | Your original documents |
| `connected_sources/` | Local database copies and saved web snapshots; ignored by Git |
| `knowledge_base.db` | Generated searchable document index |
| `chat_history.db` | Local conversations and preferences |
| `tests/`, `test_suite.py` | Regression tests and sample-document evaluation |

Databases, Python caches, and `.venv/` are ignored by Git. Downloaded models are
cached outside the repository under `~/.local_rag_assistant/`. Releasing model
memory unloads models from RAM; it keeps their cached downloads on disk.

## Practical limits

- Evidence checks reduce errors; they are not a proof that a generated statement
  is true. Read the original passages when the details matter.
- Scanned PDFs need OCR before upload. Space reports pages without readable text;
  it does not perform OCR itself.
- The compact model trades answer quality for a smaller local footprint. Larger
  models can still make mistakes.
- This is a local, single-user workspace. It does not include authentication or
  shared hosting; the launcher binds the app to `127.0.0.1`.
