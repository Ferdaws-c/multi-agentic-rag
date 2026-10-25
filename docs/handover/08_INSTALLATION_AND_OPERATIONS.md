# 08 Installation, operations and reproducibility


## 8.1 Supported and unverified environments

Observed working environment: Apple-silicon macOS 26.5.1 with Python 3.12.4. The launcher is zsh/macOS-specific. Windows, Linux, Intel Mac, other Python versions and clean installation are **Unverified for this application**, even where upstream libraries support them. No validated minimum RAM, free-space target or throughput benchmark was found. The local model cache occupied approximately 3.1 GB when inspected, but this is not a universal installation-size requirement.

Reserve space for the Python/native environment, selected chat and embedding model artifacts, documents, SQLite and OS working memory/swap. This audit encountered temporary disk exhaustion during native evaluation despite later free-space recovery. The code's 256 MB pre-download margin does not establish a sufficient inference-time reserve (`sdk_utils.py:96-125`).

## 8.2 Obtain the correct implementation

Use the supplied sanitized source snapshot, not only the remote repository's HEAD. Current working additions include the agents/MCP/tests and are untracked. HEAD is `170920a0483a740800071daca72c9f6aa5f477ed`; the delivered file manifest identifies newer working content. Verify the archive SHA-256 before extraction, then verify its internal files using the supplied manifest. Raw .git history and user databases are intentionally excluded.

No compiled application build is necessary; the app runs Python source. Native dependencies are supplied by wheels, and model weights are acquired separately. The archive is a source handover, not a standalone offline installer.

## 8.3 Clean setup procedure - not independently reproduced here

From the extracted application directory, with Python 3.12 already installed:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.lock.txt
.venv/bin/python -m pip check
.venv/bin/python ingest.py
./start.command
```

Package installation requires internet and compatible wheels. The lock file pins the installed Mac environment but has no hashes and has not been replayed on a clean computer. Do not silently upgrade it if a wheel is unavailable; record the failure and resolve a reviewed environment variant. `requirements.txt` lists main dependencies with some version ranges; use the local lock for the inspected version.

`ingest.py` processes source_documents, downloads the embedding model if missing and builds knowledge_base.db. On a new workspace this creates derived data. It can rebuild an existing index, so back it up first if that index matters. This command is a reproduction instruction, not a command run against user data during the audit. Models can also download when selected in the app; cached aliases are preferred.

Open http://127.0.0.1:8501 after launch. Expected server output includes the local URL; the UI provides Chat, Library and Settings. Stop with Control-C in the launch terminal. The isolated audit started a temporary copy on port 18501 and confirmed HTTP readiness; it did not validate a clean package install.

## 8.4 Models and configuration

| Item | Observed value / operation | Reproduction limit |
|---|---|---|
| Default chat alias | qwen2.5-1.5b | Saved chat_model preference overrides default |
| Observed native chat ID | qwen2.5-1.5b-instruct-generic-cpu:4 | Immutable artifact hash and exact redistribution license not established |
| Embedding alias | qwen3-embedding-0.6b | Exact selected variant/hash not captured; rebuilding with another model requires compatible vectors |
| Optional chat aliases | qwen2.5-0.5b, phi-3.5-mini, phi-4-mini | Other selections may download; not all were tested |
| SDK cache | Default ~/.local_rag_assistant/cache | SDK Configuration may override path; use sdk_utils cache logic |
| UI bind/port | 127.0.0.1:8501 in start.command | Keep local single-user deployment |
| RAG_CHAT_MODEL | Optional default alias | Only used when no saved model preference exists |
| Telemetry | Streamlit gatherUsageStats=false; SDK disables nonessential telemetry if supported | No packet-capture proof of all SDK behavior |
| Upload cap | 25 MB per file; chat attachments up to 10 | Not a parser-resource guarantee |

No cloud API key, Azure account, .env loader or secret setting is required by the implemented local path. `docs/handover/.env.example` is a nonsecret shell-reference example; the app does not automatically load it. To override the default in a fresh workspace:

```sh
RAG_CHAT_MODEL=qwen2.5-1.5b ./start.command
```

Use the Foundry catalog through the app/SDK to acquire models. The artifact source, hardware variant and license must be recorded during independent setup; catalog aliases alone are not a complete model release manifest. No weights are bundled because of size and unverified redistribution terms. See [Microsoft Foundry source and model management](https://github.com/microsoft/foundry-local) for upstream runtime material.

## 8.5 Data and sample workflows

The archive includes five public synthetic SmartHome Hub TXT files. Try “How long is the hardware warranty?” and inspect Sources. Try Exact quotes with Agentic research off for lexical document retrieval without a chat model. AI answer needs chat inference; agentic Exact quotes still needs a chat model for role decisions. Semantic retrieval and indexing need embeddings.

Library > Databases > Try example database creates a clearly labelled synthetic products table only when selected. Ask “How many products have stock greater than 30?”; expected example count is 2. Original databases are not bundled or modified. Library > Web pages can add https://example.com/; add/refresh contacts that site and stores text. Saved-web questions search the saved copy and should expose its date. General search, login, JavaScript rendering and OCR are not supported.

New chat, message and settings tables are created on application startup. Derived document index is created by ingestion. SourceStore creates its catalog when used. The schema source is documented in section 02; no production-data migration or safe backup/restore automation was found.

## 8.6 Test and MCP operations

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python test_suite.py --mode extractive --output sample-results.txt
.venv/bin/python agentic_evaluation.py --case sql_filtered_count --answer-mode grounded --output native-sql.json
.venv/bin/python space_mcp.py --workspace /absolute/path/to/extracted/project
```

The MCP command waits for a stdio client, rather than opening a browser/port. Library > MCP connection generates host configuration using the chosen Python executable and workspace. Trust that host with enabled source content. External refresh may fetch pages without the app's natural-language freshness gating.

The native evaluator requires already cached models and refuses model downloads. It uses a disposable synthetic corpus. Its current doc_warranty check can fail on a legitimate scoped_document retrieval optimization; see T-04. Prefer fixing/reviewing that test contract before treating a full evaluation score as acceptance.

## 8.7 Troubleshooting and maintenance

| Symptom | Check / action |
|---|---|
| Port 8501 unavailable or in use | Confirm correct process and address; reuse the intended app or choose another port in a controlled launch |
| Missing native wheel or import | Confirm Python/architecture and exact lock versions; retain logs rather than replacing packages blindly |
| No readable PDF text | Run OCR outside the app and upload searchable PDF; unlock protected PDFs |
| Embedding dimension mismatch | Rebuild the derived index using the intended embedding alias/variant after preserving sources |
| Slow/incomplete AI research | Inspect trace, model selection and missing evidence; compact models can fail planning; larger models need more resources |
| Correct evidence but no generated answer | Open Sources; inspect generation_note and checks; AI mode can reject unsupported output |
| Disk full during inference/reporting | Stop the audit/model workload and free authorized space; do not delete user data or model caches automatically |
| Duplicate Objective-C/deprecation warnings | Preserve native logs; investigate compatible runtime package set and direct-client migration |
| Source snapshot stale | Use explicit refresh; it requires network and updates local saved text |
| UI unchanged after source edits | Launcher disables auto reload; stop and restart explicitly |

Backups must include approved source documents and relevant local databases under an agreed privacy policy. Model memory release unloads RAM, not cached downloads. Removing a chat does not delete its source documents. Retention, backup verification and disaster recovery need PM-approved procedures.
