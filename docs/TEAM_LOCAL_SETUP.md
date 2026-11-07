# Run Space on your computer

Our project is **Multi-Agentic RAG**. The local app is called **Space**.
AI roles plan, research documents / SQLite / saved web pages, check evidence and write an answer through controlled MCP tools.

**Windows is the primary project platform.** Use the current [Windows setup and PowerShell launcher](WINDOWS_SETUP.md).
The Windows guide supersedes the provisional Windows commands below; the Mac section is retained.

## 1. Before starting

- Get access to [our private repository](https://github.com/Ferdaws-c/multi-agentic-rag).
- Install [Git](https://git-scm.com/downloads) and Python **3.12** from [Python](https://www.python.org/downloads/).
- Keep internet available for installation and first model downloads. Allow several GB for models, packages and temporary files; the final hardware minimum is not yet measured.
- Use your own computer and synthetic/sample files first. The app stores files and chats locally in plaintext.

The baseline is Windows + Python 3.12, using the Windows lock and real CPU variants. Apple-silicon Mac remains a compatibility target. Use [the Windows evidence register](evidence/windows/README.md) for actual verification status. Linux / Intel Mac are not accepted project environments yet. Upstream SDK support alone is not proof our full app works there.

## 2. Download the project

Open PowerShell on Windows, or Terminal on Mac. Choose a normal folder you can write to, then run:

```sh
git clone https://github.com/Ferdaws-c/multi-agentic-rag.git
cd multi-agentic-rag
```

Already cloned? Open a terminal **inside your existing `multi-agentic-rag` folder**. Skip the clone commands. Do not use Ferdaws's personal `D:` path on another device.

## 3. Install once

### Windows - PowerShell

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe ingest.py
```

### Mac - Apple silicon

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-local.lock.txt
.venv/bin/python -m pip check
.venv/bin/python ingest.py
```

`ingest.py` downloads the embedding model if needed and builds a local index from the sample documents. Wait for it to finish. These steps do not need a cloud API key or a separate Foundry CLI. The lock file records the Mac environment; do not treat it as a verified Windows lock. Do not upgrade pinned packages to hide installation failures: send the error to Amer and Nouman.

## 4. Start the app

Run from the project folder.

**Windows:**

```powershell
$env:RAG_CHAT_MODEL = 'qwen2.5-1.5b'
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

**Mac:**

```sh
./start.command
```

Open **http://127.0.0.1:8501**. Keep the terminal open. Press **Ctrl+C** there to stop. For later runs, repeat only this step. After editing code, stop and restart the app.

## 5. Check it works

1. In **Settings**, select **Qwen 2.5 - Research (1.5B)**. Its first use may download the chat model. Saved preferences can override the default.
2. In **Chat settings**, keep **Agentic research** on and select **AI answer**.
3. Ask: **How long is the hardware warranty?** The supplied sample says **3 years**.
4. Open **Sources**, then **Details**. Check the original passage and real planner / researcher / evaluator steps.
5. In **Library > Databases**, try the example database. Ask: **How many products have stock greater than 30?** Expected sample result: **2**.
6. In **Library > Web pages**, add `https://example.com/`. Ask what the saved page is for. It explains documentation examples. This step needs internet; saved-page retrieval uses its stored snapshot.

For the full three-source demonstration, use [TEACHER_DEMO.md](TEACHER_DEMO.md). A successful launch alone does not prove answer quality. If the answer is wrong or incomplete, retain it and its trace for QA.

## If something fails

| Problem | What to do |
| --- | --- |
| `git` / `py` / `python3.12` not found | Install the missing tool, reopen the terminal, and check the version. |
| Repository not found / access denied | Sign into the GitHub account invited to this private repository. Ask Ferdaws to check access. |
| Package has no compatible version / native library fails | Confirm Python 3.12 and device architecture. Send the exact error, OS and CPU to Amer / Nouman. Do not silently change versions. |
| Browser cannot open the app | Keep the launch terminal running and check its error. Use the exact local URL above. |
| Port 8501 is busy | Reuse your existing app, or launch on `--server.port=8502` and open that port. |
| No source results | Finish indexing, check the source is enabled, and try the sample question. Scanned PDFs need external OCR. |
| Slow model / download failure | Check internet, disk and memory. Keep the error and trace. Smaller models may make weaker research decisions. |

Send setup issues on your existing task card: **OS / CPU, Python version, commit, command, full error and screenshot**. Do not post private files, chats or credentials.

## Developer checks

Windows:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Mac:

```sh
.venv/bin/python -m unittest discover -s tests -v
```

Record results separately from real-model checks and Hares's independent manual QA. Push changes to your own branch, open a PR and wait for Amer's latest-commit confirmation; his work also needs peer review. Ferdaws records final acceptance.

Setup references: repository [LOCAL_SETUP.md](../LOCAL_SETUP.md), [SDK documentation](https://github.com/microsoft/foundry-local/blob/main/sdk_v2/python/README.md). This guide follows the pinned project SDK; newer upstream examples can use different packages.
