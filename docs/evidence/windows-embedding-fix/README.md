# Windows embedding fix evidence - 7 November 2026

Branch `codex/fix-windows-embedding-provider`, based on the Windows-first PR #2 candidate.
Operator: Codex on Ferdaws's actual Windows laptop. Independent human acceptance is pending.
See [root cause, design and recovery](../../WINDOWS_EMBEDDING_FIX.md).

| Check | Actual result | Record |
| --- | --- | --- |
| Installed SDK and native providers | Standard SDK 2.2.1 only; CUDA and WebGPU unregistered; cached CUDA catalog default reproduced | `before-runtime.json` |
| Actual auto-mode component check | Pass after MCP identity propagation fix; six file formats, CPU embeddings, hybrid retrieval, MCP in-process/stdio, read-only SQLite | `native-auto-components.json` |
| Final core component check | Pass with explicit CPU mode; actual downloaded model, six formats, hybrid MCP, denied write, unchanged database hash | `native-final-components.json` |
| Actual Streamlit upload object and attachment handler | Pass in auto mode; DOCX read/embedded, legacy index fully rebuilt, original and uploaded bytes preserved, new fact retrieved semantically | `windows-upload.json` |
| Actual local multi-agent workflow | Pass, 1/1 selected SQL-count case; local planner/researcher/evaluator/writer and MCP returned count 2 | `native-agent-sql.json` |
| Complete local scripted regression suite | 394 tests passed; then additional GPU-release and CLI cases passed within 37 targeted checks | `regression.log`, `targeted.log`; final CI includes all 396 tests |
| Governance audit, pip check, compilation | Pass | Recorded in the fix PR handoff |
| Final Windows/macOS CI | See latest-commit jobs and final run link in the fix PR | Full suite retained; CI does not download or run LLMs |
| Browser file-picker upload | **Not completed** | Extension file-URL permission blocked setting files; native CUA then stopped because it could not verify the Windows browser URL safely. No security settings were changed. |
| Actual GPU inference | **Not validated** | CUDA native DLL registration fails with error 126 on this machine; registered-provider GPU choice and broken-load CPU fallback have automated tests. |
| Hares independent Windows acceptance | Pending | Manually repeat Library upload/refresh and chat attachment upload on the reviewed commit. |

Model: `qwen3-embedding-0.6b-generic-cpu:1`, 1024-dimensional native embeddings.
Chat integration check: `qwen2.5-1.5b-instruct-generic-cpu:4`.
No model responses were mocked in native checks. All documents/databases were disposable
synthetic fixtures; the user's working app, original index and private files were not used.

Provenance: each raw native record retains its tested source hashes. Auto/upload checks precede
the final error-only guards for a partially loaded GPU that cannot unload and CLI setup display. The later explicit-CPU
component check covers the final application source, and the new error guard has a targeted test.
The native-agent record also includes the new index module's hash. No earlier record was relabelled
as a later run. `mcp-intermediate-failure.json` retains the discovered identity-adapter failure;
it was corrected without relaxing the hybrid-retrieval assertion.

The complete pre-existing seven-case native quality evaluation was **not rerun** for this targeted
fix. Its previously recorded 4/7 result and three open failures remain unchanged. The selected
SQL case here is a regression check, not a new general AI accuracy score.

Review/approval: Amer technical confirmation, Nouman runtime/index review, Hares independent QA
and Ferdaws final approval remain pending. Nothing was pushed directly to main or merged.
