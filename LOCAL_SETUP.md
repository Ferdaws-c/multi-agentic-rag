# Set up and test Space

**Windows is now the primary project platform.** Follow [the Windows guide](docs/WINDOWS_SETUP.md)
and use `start.ps1`. The instructions below preserve the Mac Apple-silicon setup and launcher.
The Mac lock is not a Windows lock; Windows uses `requirements-windows.lock.txt`.

Clone the private repository after obtaining access, then install dependencies:

```sh
git clone https://github.com/Ferdaws-c/multi-agentic-rag.git
cd multi-agentic-rag
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.lock.txt
.venv/bin/python ingest.py
```

Python 3.12 on Apple silicon is the verified environment. The lock file captures
that environment. Initial model downloads require internet access and several GB
of free disk space. The repository includes source code, tests, documentation,
and the five sample documents; each clone creates its own local runtime data.

## Open the app

Double-click **`start.command`** in Finder, or run:

```sh
cd multi-agentic-rag
./start.command
```

Open [Space](http://127.0.0.1:8501). If the address is already running, use that
app instead of starting a second copy. Control-C in its terminal stops it.

Automatic code reload is disabled for a stable demo. After changing Python
source or configuration, stop the app and run `./start.command` again. Uploading
documents and refreshing the library work normally without a server restart.

## Use your documents

1. Attach a TXT, PDF, DOCX, Markdown, CSV, or JSON file using **+** in the chat composer, or add it in **Library**.
2. In **Chat**, enter a question about it. **Chat settings → Search scope** lets you search the
   whole library or a single document. Answer style and Agentic research are in the same settings popover.
3. Use the **sources** button under an answer to check original passages in a dialog and PDF page numbers when
   available.

After sending, the welcome screen disappears and the composer stays at the
bottom. Click **Stop** beside it to cancel a reply. The chat shows **Stopped.**
and you can type again; cancelled work cannot add a late answer. A model load
or source operation already in progress may still need to finish in the
background before its resources are released.

**AI answer** asks a local model to explain the evidence and checks the output.
**Exact quotes** shows original document wording. With **Agentic research** on,
the planner, source specialists, and evaluator still use the local chat model.
Turn Agentic research off for model-free exact-quote document quick search.
New or changed files still need the embedding model for indexing.

Your conversations are saved locally. Conversation options let you rename,
export, or delete a chat. The Library lets you preview, download, rename, or
remove files. Failed index updates keep the previous index intact.

**Library → Databases** accepts local SQLite copies and offers an optional
example database. **Library → Web pages** saves public HTTPS pages. Enable
**Agentic research** in **Chat settings** to use AI document, database, and web specialists
through MCP. It is on by default, including with documents alone. Research steps,
rounds, and source provenance are saved with the answer. Ordinary web questions
search dated local snapshots; an explicit request for fresh information may let
the web agent refresh an enabled page. [Agentic research details](docs/CONNECTED_RESEARCH.md) lists
supported queries, connector limits, and external MCP setup.

Try the included SmartHome Hub documents with:

```text
How long is the hardware warranty?
What power adapter does the hub use?
Can I use the hub without an internet connection?
```

## Models and settings

Qwen 2.5 Research (`qwen2.5-1.5b`), Qwen 2.5 Compact (`qwen2.5-0.5b`), and
the `qwen3-embedding-0.6b` embedding model are downloaded on first use as needed.
The verified Mac setup used their CPU variants;
Windows CUDA instructions do not apply. No cloud API key or separate Foundry CLI
installation is needed.

New workspaces default to **Qwen 2.5 · Research** (1.5B) for agent planning.
The launcher sets `RAG_CHAT_MODEL=qwen2.5-1.5b` unless you supply another value.
An existing model preference saved in **Settings** takes priority over the
environment default, so an earlier Compact selection is preserved. Choose
Research explicitly in Settings if you want to change that saved choice.
Other model choices are optional; Qwen 2.5 Research was used for the recorded natural-language checks.
Choosing an uncached model may trigger a download the next time it is needed, so check available disk
space before switching to a larger one.

In **Settings**, you can change the answer style and chat model, choose when idle
models are released from memory, or select **Release memory now**. Cached model
files stay on disk so they can reload without another download.

Evidence checks reduce unsupported answers, but they do
not guarantee accuracy. Use the sources to verify details. Scanned PDFs must
undergo OCR elsewhere before upload; OCR is not built into this app.

## Where your data lives

| Location | Contents |
| --- | --- |
| `source_documents/` | Original documents, including five supplied sample files |
| `knowledge_base.db` | Generated search index |
| `chat_history.db` | Saved chats and preferences |
| `connected_sources/` | Managed read-only database copies and saved web snapshots |
| `~/.local_rag_assistant/` | Downloaded models and Foundry runtime data |

The databases and `.venv` are ignored by Git. After editing files directly in
`source_documents/`, use **Library → Refresh index**, or run:

```sh
.venv/bin/python ingest.py
```

## Reproduce the environment

From the repository root:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.lock.txt
```

`requirements-local.lock.txt` records this Mac's installed versions, including
PDF and Word readers. Initial package installation and uncached model downloads
need internet access. Once models are cached, inference and document processing
can run locally.

## Run the checks

The regression tests use temporary test data:

```sh
.venv/bin/python -m unittest discover -s tests -v
```

The sample-document evaluations exercise retrieval and answers against the
included SmartHome Hub files:

```sh
.venv/bin/python test_suite.py --mode extractive
.venv/bin/python test_suite.py --mode grounded --model qwen2.5-1.5b
```

Exact-quote evaluation does not need a chat model. Grounded evaluation uses the
cached local AI models. See [README.md](README.md) for the app overview and code
map.

For the actual AI roles, bounded retries, and three-source teacher demo, follow
[the teacher walkthrough](docs/TEACHER_DEMO.md). Its live evaluation CLI creates
disposable sample data and preserves the resulting research trace as JSON.
