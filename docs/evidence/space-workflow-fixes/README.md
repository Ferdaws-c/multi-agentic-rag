# Workflow verification - real Windows device

Operator: Codex, 7 November 2026. Windows 10 Pro build 19045, Python 3.12.14, standard Foundry
SDK 2.2.1, NVIDIA RTX 3050 Laptop GPU (4 GB), driver 610.88. No WinML co-installation.
Candidate: `codex/fix-space-workflows`, based on `145470c`. Human acceptance remains pending.

| Check | Actual result | Record |
| --- | --- | --- |
| Complete regression suite | 416 tests passed in 49.832 seconds; scripted models with real temporary files, SQLite, MCP and Streamlit AppTest | `full-regression-final.log` |
| Native GPU embedding and chat | Pass; CUDA registered, 1024-dimensional embeddings and real chat response | `app-gpu.json`, `app-gpu.log` |
| Native multi-agent evaluation | All 7/7 cases passed, including actual Example Domain fetch and combined document/database/web evidence | `native-gpu-seven.json`, `native-gpu-seven.log` |
| Actual library upload, unchanged reupload and rename | Real Streamlit UploadedFile DOCX, GPU embedding, semantic retrieval; zero extra embedding calls/unchanged index on identical reupload; renamed original bytes preserved | `library-gpu-final.json`, `library-gpu-final.log` |
| Actual browser DOCX upload | Pass; IAB file chooser, Index documents, one passage Ready to explore on actual Windows Streamlit process | `upload-ui.png` |
| Actual browser rename | Saved chat changed to GPU workflow demo; library team-demo.txt changed to team-guide.txt, without a duplicate extension | `upload-ui.png` shows renamed conversation; isolated demo files verified during the run |
| Conversation confirmed deletion | Pass in AppTest; unrelated chat and original source preserved | regression log; browser deletion was not performed |
| Separate source reader and web last | Browser shows document before web, preserves evidence numbers, opens text separately with explicit download | `sources-ui.png`, `source-reader-ui.png` |
| SQLite compaction | Real synthetic database reclaimed pages; remaining row and original file unchanged | regression log |
| Cached-model removal | Scripted SDK tests reject loaded/busy/unknown models and remove only the selected ID | regression log; no real user model was deleted |
| PowerShell startup | Pass, actual launcher and HTTP 200/ok, isolated temporary workspace | `startup-final.json` |
| Plan audit / packages / syntax | Pass: 25 WBS, 17 requirements, 16 reports; pip check; compileall; PowerShell parsing; git diff --check | recorded in PR handoff |
| Hosted Windows/macOS CI | Required full checks, no model downloads | latest candidate-commit Actions run linked in PR; distinct from native checks |
| Independent human acceptance | Pending | Amer integration review; Nouman security review; Hares independent Windows QA; Ferdaws approval |

Native models: `qwen3-embedding-0.6b-cuda-gpu:1` and
`qwen2.5-1.5b-instruct-cuda-gpu:4`. The latter GPU variant was downloaded for this check;
existing CPU weights were kept. Source documents, questions and SQLite fixtures were synthetic.
No private working documents, app index or conversations were tested or published.

The browser demo used a separate disposable folder and loopback port 18505. Its seeded warranty
conversation is a UI fixture, not a generated AI answer. Actual generated model responses and
agent traces appear separately in the native JSON records. The user's existing app was untouched.
Source preview is extracted text, not an exact reproduction of the source's page layout.

The first AddDllDirectory-only diagnostic registered CUDA but failed at `cudnnCreate`;
`gpu-probe.log` retains that failure. `gpu-path-probe.log`/`gpu-probe.json` show success after
adding process PATH too. `trace-app-gpu.log` records a warm single-vector call of 0.328 seconds;
this is a diagnostic observation, not a broad performance claim. GPU registration does not
guarantee all models will fit 4 GB VRAM. Strict GPU errors remain explicit.

Earlier UI checks are retained in `initial-ui-tests.log`, `workflow-tests.log` and
`ui-dialog-final.log`: selector updates exposed real lost-dialog submission and scope-persistence
bugs. `ui-regression-restored.log` and the final complete regression show their resolution;
assertions and existing tests were retained. Prior CPU 4/7 evidence remains in the original
Windows evidence folder; this new GPU run does not rewrite its results.

The first hosted macOS run on `9030b2b` exposed a test expectation comparing an unresolved
temporary path (`/var`) with the reader's canonical path (`/private/var`). The expected path
now resolves too; content and escape-denial assertions remain unchanged. The failed run log
is retained in `macos-9030b2b.log`. No application behavior or CI check was bypassed.

Native commands used the checkout's Python 3.12 environment and `RAG_MODEL_DEVICE=gpu`:

```powershell
python agentic_evaluation.py --model qwen2.5-1.5b --answer-mode grounded --live-web --output scratch/native-gpu-seven.json
python scripts/verify_space_workflows.py --output scratch/library-gpu.json
python -m unittest discover -s tests -v
python scripts/check_streamlit_start.py --output scratch/startup.json
python scripts/audit_plan.py
python -m pip check
```

The restricted tool sandbox could not write Foundry's existing user-cache log and blocked
PowerShell script execution. The same checks ran successfully under the normal Windows token,
without changing execution policy or security settings. Completed native diagnostic/evaluation
processes needed termination after result publication; results were saved and model unloads
completed. This is disclosed process cleanup, not a failed case counted as passing.
