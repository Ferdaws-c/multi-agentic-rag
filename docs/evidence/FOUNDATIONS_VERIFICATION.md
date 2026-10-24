# Foundations verification October 24 2026

Executed by the project setup assistant on Windows using the bundled Python runtime.
This is automated setup evidence, not Hares' independent manual QA or a product acceptance decision.

| Command | Actual result |
|---|---|
| python -m unittest discover -s tests -v | 9 tests passed, 0 skipped in the recorded local run |
| python scripts/audit_plan.py | PASS: 41 packages, 17 requirements, 16 reports, independent owners/reviewers, acyclic graph and protected exam schedule |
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
