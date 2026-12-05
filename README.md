# Multi-Agenetic RAG

Local-first evidence-based question answering across documents, read-only structured data and
explicitly enabled approved public internet sources.

**Current state:** an integrated Multi-Agentic RAG MVP called **Space**. It uses local embeddings,
planner/researcher/evaluator/writer AI roles, real MCP tools, readable documents, read-only SQLite
copies and approved saved web pages. Final delivery still requires review and acceptance.

[See screenshots and get started on Windows or macOS](about.md).

**Windows is our primary development, CI and demonstration platform.** Use Python 3.12 and
the [Windows setup guide](docs/WINDOWS_SETUP.md). macOS Apple silicon retains its launcher and
CI compatibility job.

## Run Space on Windows

From the cloned project folder, after installing Python 3.12 and Git:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-windows.lock.txt
.\.venv\Scripts\python.exe -m pip check
$env:RAG_MODEL_DEVICE = 'cpu'
.\.venv\Scripts\python.exe ingest.py
.\start.ps1
```

Open **http://127.0.0.1:8501**. Initial model downloads need internet and several GB of disk space.
Choose Qwen 2.5 Research, leave Agentic research on, then ask **How long is the hardware warranty?**
Inspect Sources and Details. The launcher uses real CPU model variants; it does not require CUDA
or a cloud API key. Stop with Ctrl+C. Later launches need only `start.ps1`.

Install only the standard `foundry-local-sdk==2.2.1` from the project lock. Do not combine it
with `foundry-local-sdk-winml`. See the full guide for script-policy fallback and troubleshooting.

Mac Apple silicon: follow [LOCAL_SETUP.md](LOCAL_SETUP.md), then run `./start.command`.
Windows CI and the macOS job install their platform lock before running **all tests**.
CI uses scripted model responses; [real-device evidence](docs/evidence/windows/README.md)
separately records downloaded local-model checks. Neither establishes universal model accuracy.

[Start here](docs/START_HERE.md) | [Trello](https://trello.com/b/GAIEsUmr/multi-agenetic-rag) |
[GitHub guide](docs/GITHUB_GUIDE.md) |
[WBS](docs/WBS.md) | [Roadmap](docs/ROADMAP.md) | [Requirements](docs/REQUIREMENTS.md)

## Run the Space web workspace

After setting up the project, run `.\start.ps1 -Web` on Windows or
`./welcome-prototype/start.command` on macOS. Open [Space](http://127.0.0.1:8502/)
for the animated welcome screen, chat, and Library. See the
[web workspace guide](welcome-prototype/README.md) for chat modes and source management.

## Earlier retrieval proof of concept

The earlier lexical spike remains available; it is not the full Space app. Its own command
needs only Python, while the complete test suite needs installed application dependencies.
Run from the repository root with your Python environment:

~~~sh
.venv/Scripts/python.exe -m backend.retrieval_poc --source-root examples/fixtures --query "When is the final project delivery?"
.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe scripts/audit_plan.py
~~~

The command returns matching passages and paragraph locators, not a generated RAG answer.
Lexical overlap is not a calibrated confidence score. The selected directory is a user-authorized
trust boundary; do not use this spike as a hardened parser for hostile or concurrently changing files.

Ferdaws Qaem owns management and approval, never coding. Amer owns RAG/integration, Abdelmagied
application UX, Hares independent QA, Nouman connectors/security. Human review precedes every main
merge. Amer confirms the latest commit and Ferdaws records approval.

Deadlines Europe/Istanbul: October 25, November 8, November 15, November 22, 2026. Substantive Sprint 2
work targets October 26 to November 1; November 2 to 8 is protected examination time. Sprint 3 starts
November 9. Read AGENTS.md and CONTRIBUTING.md before working.

Do not commit secrets, private corpora, models or student IDs. No redistribution license for the
student project has been approved; third-party components retain their own licenses.
