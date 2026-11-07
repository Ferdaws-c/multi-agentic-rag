# ADR 0002 - Windows-first runtime and CI

Follow-up: the PM requested GPU operation. The workflow-fix candidate now defaults to auto,
fixes process-local CUDA dependency paths and records actual successful Windows GPU inference.
See [current behavior and evidence](../SPACE_WORKFLOW_FIXES.md). The original CPU investigation
below is retained as historical context, not the current launcher default.

Platform priority: explicitly approved by Ferdaws on 7 November 2026.
Implementation status: candidate; Amer technical review and Ferdaws final approval pending.
WBS: 4.5 integration, 5.2/5.5 QA and 7.1 release handoff.

The current CI came from the foundations: Ubuntu/Python 3.11, no application dependency installation, followed by full test discovery. The latest main job fails on missing imports. Install the full locked runtime before testing.

Use Python 3.12 and a non-optional `windows-latest` matrix entry, with an Apple-silicon `macos-15` entry to retain existing macOS coverage. Neither uses `continue-on-error`; retain all regressions, the plan audit and compile checks. CI uses scripted models and must not be described as native-model acceptance.

Keep `foundry-local-sdk==2.2.1`. Official package metadata provides Windows AMD64/ARM64 and macOS arm64 wheels, with Python >=3.11,<3.15 support. The WinML package available during this review is 1.2.4, with different native dependencies; there is no WinML 2.2.1 release. Do not mix the two SDK distributions. Windows and Mac use separate locks; a clean Windows install/import check and `pip check` verify the selected variant.

The observed Windows 10 laptop cannot load its optional CUDA provider (DLL error 126). Windows setup therefore uses the standard SDK's CPU path. `RAG_MODEL_DEVICE=cpu` skips CUDA registration and selects CPU variants through the official SDK, including when a GPU embedding variant is already cached. `auto` preserves existing Mac/default selection. There is no model-response stub or weakened answer check in this path.

The new PowerShell launcher uses the checkout environment and loopback port. Keep the Mac launcher. User source content remains local; model acquisition and explicitly approved public-page fetches are the expected network operations.

The required check name is **Windows checks (Python 3.12)**. GitHub's branch protection API returned 403: this private repository's current plan requires an upgrade or public visibility for enforcement. Do not change billing/visibility or bypass review. Require the green check by team policy; technical enforcement remains a disclosed repository-plan limitation.

Record actual hosted CI, real-device installation, ingestion, SQLite, MCP, agent workflow, Streamlit and local inference in `docs/evidence/windows/`. Retain failures and distinguish automated Windows execution by Codex from Hares's independent manual acceptance.
