# Windows verification - 7 November 2026

Windows is the primary platform by Ferdaws's instruction. This is **Codex execution on a real Windows laptop**, separate from hosted CI and from Hares's independent human acceptance.

## Environment

- ASUS TUF Gaming F15; Intel Core i5-11400H, 6 cores / 12 logical processors; approximately 16 GB RAM.
- Windows 10 Pro 22H2, build 19045; Python 3.12.14 AMD64.
- Fresh project `.venv`, installed from declared requirements and captured in `requirements-windows.lock.txt`; `pip check` and all required imports passed.
- Only standard Foundry Local SDK 2.2.1 installed. WinML is not installed.
- Actual chat model: `qwen2.5-1.5b-instruct-generic-cpu:4`.
- Actual embedding model: `qwen3-embedding-0.6b-generic-cpu:1`.
- Both CPU models were actually downloaded. No weights are included in Git. No cloud LLM calls or private data were used.

The initial package installation encountered a transient access-denied native-file write; rerunning the same install completed and the import/dependency checks passed. No security protection was disabled. The optional CUDA provider reported DLL load error 126; the tested Windows baseline explicitly selects real CPU variants and skips CUDA registration.

## Results and evidence

| Check | Result | Evidence and scope |
| --- | --- | --- |
| Clean Windows environment, imports, dependencies | Pass | `environment.json`; fresh venv on this existing laptop, not a freshly installed OS |
| Complete regression suite | 376 tests passed | `windows-regression.log`; scripted/mocked models, real temporary SQLite/MCP and Streamlit AppTest |
| Project WBS/governance audit and compilation | Pass | Existing audit retained; no failing test removed or skipped |
| PowerShell launcher | Pass | `powershell-startup.json`; actual Windows PowerShell, isolated source copy, spaces in path, launch from another directory, HTTP 200/ok; only its own test processes stopped |
| Six real parsers + model-based ingestion | Pass | `native-components.json`; TXT, Markdown, CSV, JSON, DOCX and PDF, real CPU embeddings, PDF page 1 checked |
| Semantic retrieval | Pass | Real query embeddings; MCP returned `hybrid` evidence containing the expected fact |
| SQLite and MCP transports | Pass | Filtered count 2, denied write, unchanged copied DB hash; in-process and external stdio MCP executed |
| Live Windows browser, document answer | Pass | `browser-workflows.json`, `windows-answer-proof.jpg`, `windows-source-proof.jpg`; real AI answer, Sources, planner/specialist/evaluator/writer steps, sufficient evidence |
| Live Windows browser, database answer | Pass | `browser-workflows.json`, `windows-sql-proof.jpg`; generated count 2; Sources showed `COUNT("stock") WHERE "stock" > ?` with `[30]` |
| Complete native seven-case evaluation | **4/7 pass; 3 fail** | `native-seven-cases.json`; actual CPU inference, including the real approved Example Domain fetch; all failures retained |
| Alternative evaluator prompt diagnostic | **3/6 pass; not promoted** | `evaluator-prompt-diagnostic.json`; positive/negative pairs using the actual model; application evaluator prompt unchanged |
| Hosted Windows and macOS Python 3.12 CI | Pass at first candidate | [Run 42367201728](https://github.com/Ferdaws-c/multi-agentic-rag/actions/runs/42367201728). The final commit's run is linked in the PR and `verification-summary.json` |
| Independent second-member setup / manual QA | Pending | Hares must execute the Windows guide on his own device and record his acceptance |

The real browser used a disposable sample-only application workspace on loopback port 18502, launched with `start.ps1` and the fresh Python environment. Normal AI answer mode and Agentic research remained enabled. Models and tool responses were not mocked. The actual source and SQL receipts were inspected. The user's existing application and private documents were not used.

## Native quality limits

The complete native run passed filtered SQLite count, the saved shipping fixture, synthetic three-source coordination and the unsupported-price boundary. It failed the tiny warranty fixture, the actual-page-only question and the combined actual-page case because research/evaluation did not accept the needed evidence. These are application/model quality gaps, not passing results. The successful realistic-library browser warranty answer is separate evidence and does not erase the failed fixture.

A bounded alternative evaluator prompt diagnostic was run against supported/missing evidence pairs. It failed positive cases and was **not** applied to the application. No answer, expected result, test assertion or acceptance threshold was relaxed to obtain a pass. The existing harness correction merely recognizes the actual full-small-document retrieval path; the real semantic check is independently exercised above.

The application launches and completes the observed real Windows workflows. **A broader native-model quality gate and final project acceptance remain open.** CI success is not proof of general AI accuracy or independent acceptance.

## CI and review policy

`Windows checks (Python 3.12)` is a mandatory matrix job on `windows-latest`. It installs the full Windows lock, checks SDK exclusivity/imports, runs every regression, runs the plan audit, compiles source, parses the launcher and checks actual PowerShell/Streamlit readiness. macOS arm64 retains a full-suite compatibility job. Neither uses `continue-on-error`.

GitHub's `main` protection endpoint returned **403: upgrade to GitHub Pro or make the repository public**. The current private plan therefore cannot technically enforce required status checks. No billing, visibility or approval setting was changed. The Windows gate remains mandatory team policy; enforce it technically only after Ferdaws chooses an appropriate repository plan.

Review: [PR #2](https://github.com/Ferdaws-c/multi-agentic-rag/pull/2), branch `codex/windows-first-ci`. Amer's latest-commit technical confirmation and Ferdaws's approval remain pending. Nothing was merged to main.

## Repeat

Follow [WINDOWS_SETUP.md](../../WINDOWS_SETUP.md), then:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts/check_streamlit_start.py
$env:RAG_MODEL_DEVICE = 'cpu'
.\.venv\Scripts\python.exe scripts/verify_native_components.py
.\.venv\Scripts\python.exe agentic_evaluation.py --answer-mode grounded --live-web --output scratch/windows-native-evaluation.json
```

Cache the real CPU models first through ingestion and the app. The native checks do not download missing models. Keep failures and label the tested commit, environment, exact model IDs and scope. Validate the actual Windows UI separately from the HTTP-only startup check.
