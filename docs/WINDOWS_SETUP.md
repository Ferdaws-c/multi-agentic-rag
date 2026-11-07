# Run Space on Windows

**Windows is our primary development, testing and demonstration platform.**
Use Python **3.12, 64-bit**. Space now prefers a compatible registered GPU automatically.
CPU remains available on computers without a working accelerator.

## 1. Install the tools

Install [Python 3.12](https://www.python.org/downloads/) and [Git](https://git-scm.com/downloads/win).
Open a new PowerShell window and check:

```powershell
py -3.12 --version
git --version
```

Use the GitHub account invited to the private repository.

## 2. Get the project

```powershell
git clone https://github.com/Ferdaws-c/multi-agentic-rag.git
cd multi-agentic-rag
```

Already cloned? Open PowerShell inside that folder and skip the clone.
During workflow-fix review, use this candidate:

```powershell
git fetch origin
git switch codex/fix-space-workflows
```

After the PR is accepted, use the reviewed `main` instead. Develop changes on your assigned member branch.

## 3. Install once

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-windows.lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/check_environment.py
```

No environment activation or permanent PowerShell policy change is needed.
The environment check verifies actual imports and rejects mixed SDK installations.

This project uses **only `foundry-local-sdk==2.2.1`**, which publishes a Windows wheel and matches our v2 API. `foundry-local-sdk-winml` is a different, mutually exclusive variant; its published version does not match this pinned v2 environment. Do not install both, substitute WinML into this environment or install the unrelated `foundry-local` package. A future SDK migration needs its own tests.

## 4. Download models and index the sample files

Keep internet available for this first step. Allow several GB of free space for packages, the chat/embedding models and temporary files.

```powershell
$env:RAG_MODEL_DEVICE = 'auto'
.\.venv\Scripts\python.exe ingest.py
```

This selects a compatible registered accelerator, or the same model alias's CPU variant,
downloads it if needed, and creates a local search index from `source_documents/`.
Changing embedding variants safely rebuilds derived vectors from preserved originals;
it never combines vectors from different variants. Existing sources should be backed up.

## 5. Open the app

```powershell
.\start.ps1
```

Open **http://127.0.0.1:8501** and keep PowerShell open. The launcher uses this folder's environment,
loopback binding, Qwen 2.5 Research and `auto` device selection. An existing `RAG_MODEL_DEVICE`
override is respected. It does not need a cloud API key or a separate Foundry CLI.

If Windows blocks the local script because of the current PowerShell policy, use the equivalent command below; do not change the machine policy:

```powershell
$env:RAG_MODEL_DEVICE = 'auto'
$env:RAG_CHAT_MODEL = 'qwen2.5-1.5b'
.\.venv\Scripts\python.exe -m streamlit run app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false
```

Press **Ctrl+C** in the terminal to stop. For later launches, run only `start.ps1`. Restart after code changes.

## 6. Check the complete flow

1. Select **Qwen 2.5 - Research (1.5B)** in **Settings**. Its first use downloads the chat model.
2. Keep **Agentic research** on and choose **AI answer** in Chat settings.
3. Ask **How long is the hardware warranty?** The sample says **3 years**. Open **Sources** and **Details** to inspect the evidence and actual AI/MCP steps.
4. In **Library > Databases**, add the example SQLite database. Ask **How many products have stock greater than 30?** Expected sample result: **2**.
5. Optionally add `https://example.com/` under **Library > Web pages**, then follow the [teacher demonstration](TEACHER_DEMO.md). Adding/refreshing a page needs internet; saved-page questions use stored evidence.

Use readable PDF, DOCX, TXT, Markdown, CSV or JSON. Scanned PDFs need OCR outside this app.

## Testing: two different kinds of evidence

**Repeatable CI checks - no model inference:**

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/audit_plan.py
```

These use scripted model responses with real temporary SQLite/MCP components. They do not prove downloaded model quality.

**Real-model check - after both models for your selected device are cached:**

```powershell
$env:RAG_MODEL_DEVICE = 'gpu' # Require GPU; use cpu on a CPU-only computer
.\.venv\Scripts\python.exe agentic_evaluation.py --model qwen2.5-1.5b --answer-mode grounded --live-web --output scratch/windows-native-evaluation.json
```

That command uses actual local chat/embedding inference and isolated synthetic sources. It does not download missing models; prepare them through the app first. Inspect all requested cases and retain failures. `--live-web` fetches the approved Example Domain page; it does not send local documents to a cloud LLM.

## Common problems

| Problem | Action |
| --- | --- |
| `py -3.12` fails | Install Python 3.12 64-bit, reopen PowerShell and check `py --list-paths`. A 3.13 installation is not the tested 3.12 environment. |
| Access denied during package installation | Close app/Python processes using this environment, wait for any security scan, then rerun the same install command. Preserve the error if it repeats; do not disable protection. |
| Both SDK variants installed | Create a fresh environment from the lock file. Do not combine or overlay their native binaries. |
| CUDA DLL / provider error | Follow the GPU section below. For temporary CPU operation, set `RAG_MODEL_DEVICE=cpu`; it skips CUDA registration even when GPU weights are cached. |
| Model missing / first reply slow | Keep internet for the download; check free disk and RAM. Source indexing needs embeddings; agentic planning also needs the chat model. |
| Port is busy | Use the existing app, or run `start.ps1 -Port 8502` and open that port. |
| Wrong or incomplete answer | Keep its trace and evidence; report it on your task card. Do not count it as a pass because the app launched. |

Report **Windows version, CPU, RAM, Python version, commit, command, model IDs and exact error** to Amer/Nouman. Hares records an independent follow-through on his device. Keep private data out of logs and screenshots.

### Cached CUDA embedding fails to load

The [embedding-provider fix](WINDOWS_EMBEDDING_FIX.md) checks actual registered providers and
falls back within the same model alias to CPU. Explicit CPU mode remains available. After changing variants, keep
the original library files and choose **Refresh index**; an upload can also safely rebuild an
old/incompatible derived index. A failed rebuild keeps the previous index. Do not install
WinML alongside the standard SDK or delete your source documents to clear the error.

### Use an NVIDIA GPU

Set `$env:RAG_MODEL_DEVICE='gpu'` before `start.ps1` when GPU operation is required.
This mode reports a setup error rather than silently using CPU. `auto` prefers a registered,
compatible accelerator and can retry the same alias on CPU if native loading fails.
Inspect **Settings > Model runtime and memory** for the actual device/provider.

The standard Windows x64 SDK 2.2.1 CUDA provider needs compatible **CUDA 12 and cuDNN 9**
runtime libraries. Provider registration alone does not prove inference works. Use official
Microsoft/NVIDIA installation instructions for your hardware; do not mix SDK variants.
Space exposes these existing dependency directories to both Windows native loaders for
its own process only:

- The app's existing `~/.local_rag_assistant/ep/cuda-ep` directory.
- `CUDA_PATH/bin` and `CUDNN_PATH/bin` when configured.
- Explicit, trusted directories in `RAG_CUDA_DLL_DIRS`, separated by semicolons.

For separately installed runtime DLLs, for example:

```powershell
$env:RAG_CUDA_DLL_DIRS = 'C:\path\to\cuda\bin;C:\path\to\cudnn\bin'
$env:RAG_MODEL_DEVICE = 'gpu'
.\start.ps1
```

Use your actual installation paths. Restart Space after changing them. Space does not install
drivers, modify machine PATH or disable protections. Both process PATH and retained
`AddDllDirectory` handles are required by the native runtime; see
[Microsoft's SDK 2.2.1 release notes](https://github.com/microsoft/foundry-local/releases/tag/v2.2.1).
On the tested RTX 3050 laptop, the previously installed official runtime DLLs were sufficient
after fixing these search paths. This is not proof that a fresh Windows installation has CUDA.

The [workflow evidence](evidence/space-workflow-fixes/README.md) records real GPU embeddings,
chat inference, browser DOCX upload and all seven actual multi-agent evaluation scenarios.
These are separate from scripted CI checks. Hares must repeat the guide independently.

### Storage

Open **Settings > Storage and downloads** to inspect workspace sizes, compact free SQLite
pages or explicitly remove an unused cached model variant. Close/release the model first.
Model weights take several GB; CPU and GPU variants are separate downloads. Removing one
requires confirmation and may affect other apps using that cache. Source documents are kept.
Reopening a source now reads a separate local text preview; downloading is an explicit action.

Package references: [SDK source and variant policy](https://github.com/microsoft/foundry-local/blob/main/sdk/python/README.md), [pinned standard package](https://pypi.org/project/foundry-local-sdk/2.2.1/), [WinML package](https://pypi.org/project/foundry-local-sdk-winml/).
