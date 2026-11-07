# Foundations verification October 24 2026

Executed by the project setup assistant on Windows using the bundled Python runtime.
This is automated setup evidence, not Hares' independent manual QA or a product acceptance decision.

| Command | Actual result |
|---|---|
| python -m unittest discover -s tests -v | 9 tests passed, 0 skipped in the recorded local run |
| python scripts/audit_plan.py | Latest PM-amended run PASS: 25 packages, 17 requirements, 16 integrated reports, research-only Sprint 1, independent owners/reviewers, acyclic graph and protected exam schedule |
| python -m backend.retrieval_poc --source-root examples/fixtures --query "When is the final project delivery?" | evidence_found; actual schedule passage returned with paragraph 2 character locator and content hash; answer is null |

Covered behaviors: exact passage and locator, no-evidence response, stable versioned IDs, empty and
oversized questions, result limit, ignoring unsupported file types, oversized/invalid UTF8 source,
long paragraph offsets and symlink escape denial. No external services or model dependencies are
used by this limited slice. The selected directory remains an explicitly authorized trust boundary,
not a hardened concurrent-hostile-filesystem sandbox.

Not run / not implemented: semantic embedding evaluation, model inference, multi-agent orchestration,
PDF/DOCX extraction, SQLite connector, public-web connector, actual MCP interoperability, complete UI,
full product security scanning, Hares' manual acceptance and peer review. Those are assigned WBS tasks.

SRS and report templates were rendered from DOCX through the task-local official LibreOffice
renderer for visual QA. The package was downloaded from The Document Foundation and checksum verified;
it was extracted into task-local tools rather than installed system-wide. The final visual QA and
external repository/board audit are recorded in SETUP_STATUS.md.

GitHub also reported successful push and pull-request CI runs on the initial published foundation
commit 353e7f362d7b9f954a461f1e89351c78b5d28d8e. The workflow uses Python 3.11 on Ubuntu and executes
the unit tests, planning audit and compile check. Run links and publication limitations are recorded
in [setup status](../SETUP_STATUS.md); latest-commit checks remain visible in
[PR #1](https://github.com/Ferdaws-c/multi-agentic-rag/pull/1/checks).
