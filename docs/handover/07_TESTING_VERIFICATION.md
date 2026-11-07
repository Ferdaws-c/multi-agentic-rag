# 07 Testing and verification report


## 7.1 Environment and execution policy

Tests were run on 25 October 2026 using the project's `.venv/bin/python`: CPython 3.12.4, macOS 26.5.1 arm64, Foundry Local 2.2.1, Streamlit 1.66.1 and MCP 2.3.0. `evidence/environment.json` records installed package versions. The application working tree was not clean and changed concurrently. Initial hashes identify the first checks; review-snapshot.json identifies the frozen final source tested separately. No packages/frameworks were installed by this audit.

Existing `tests/` contains 27 modules and 357 test methods. Most use scripted/mocked model responses, temporary files, real temporary SQLite and the real MCP SDK. AppTest runs the UI with redirected data paths and mocked native inference. Passing these tests establishes the exercised contracts and failure paths; it does not establish local model reasoning quality. The supplied old validation document's 326-test total is historical, not this run's count.

## 7.2 New verification matrix

| Test ID | Component | Expected result | Actual result | Result | Evidence |
|---|---|---|---|---|---|
| T-01 | Full existing regression suite | All discovered tests pass using temporary fixtures | Initial checkout: 357 tests / 69.776 seconds; final frozen snapshot: 357 tests / 19.452 seconds; both OK | Pass | `evidence/unittest.log`; `evidence/snapshot-unittest.log` |
| T-02 | Public sample extractive evaluation | Correct evidence for sample corpus | 14/14 passed; 0.03 seconds average per question | Pass | `evidence/sample-extractive.txt` and console log |
| T-03 | Installed dependency consistency | No declared dependency conflicts | No broken requirements found | Pass | `evidence/pip-check.txt` |
| T-04 | Native warranty / retrieval-mode assertion | Correct generated 3-year warranty plus hybrid mode | Correct generated warranty; tool reported scoped_document; harness hybrid assertion failed | Fail, harness assumption | `evidence/native-evaluation-interrupted.json` |
| T-05 | Native filtered SQLite count | COUNT products WHERE stock > 30 = 2, supported generated answer | Correct answer, one round, 62.741 seconds | Pass | `evidence/native-evaluation-remaining.json` |
| T-06 | Native combined document/database/web research | Correct three-source generated answer and saved evaluation | Reached writer; saving report failed with ENOSPC; no preserved final case result | Blocked | `evidence/native-evaluation-remaining.log` |
| T-07 | Real PDF parser | Extract both synthetic pages with correct page numbers | Two pages extracted with expected text, no warnings | Pass | `evidence/real-pdf-parser.json` |
| T-08 | Public HTTPS reader | Read a bounded Example Domain page without saving user data | HTTPS fetch succeeded; title Example Domain, 156 body chars | Pass, bounded fetch | `evidence/safe-runtime-checks.json` |
| T-09 | Isolated server startup | Loopback Streamlit readiness and clean shutdown | Copied source server on port 18501 returned HTTP 200 / ok | Pass, HTTP only | `evidence/isolated-startup.json`, startup log |
| T-10 | Source token-pattern scan | Identify common literal credentials without exposing values | Zero pattern matches | Pass, limited scan | `evidence/secret-scan.json` |
| T-11 | Fully disconnected end-to-end use | Cached local document/chat workflow completes with OS network blocked | No network-blocked experiment performed | Not Run | Code path and fixture tests only |
| T-12 | Clean-computer install, all OS/hardware | Reproduce dependencies/models and workflows | Existing environment used; no clean install | Not Run | Installation guide labels this limit |
| T-13 | Dependency CVEs, parser fuzzing, destructive security tests | Independent vulnerability/resource assessment | Not executed | Not Run | Security review documents limits |
| T-14 | Reviewer acceptance/accessibility | Independent person verifies workflows and evidence | No reviewer approval obtained | Not Run | Manual plan below |

The final snapshot regression command ran with its working directory set to output/handover/source_snapshot and the original absolute .venv Python executable. It imported the preserved source, not the changing original checkout. Earlier sample/native results are separately versioned evidence.

The first native process was interrupted by the conversation interruption after the warranty checkpoint. Its JSON remains labelled running; it is not a completed multi-case result. A second process preserved the SQL pass before its report write failed because the filesystem returned `OSError: [Errno 28] No space left on device`. The combined result was not recovered and is not counted as a pass or a factual-answer failure. Two successful individual answers do not support a combined-case success rate.

The warranty case took 52.771 seconds and used the full-small-document path, a legitimate optimization in `space_mcp.py:251-260`. The evaluator's semantic-only expectation (`agentic_evaluation.py:134-206`) is inconsistent with that current path. Its failed check must be repaired in a separate development task while retaining a separate real semantic-search test. It was not changed here.

Native chat ID observed: `qwen2.5-1.5b-instruct-generic-cpu:4`. The evaluation embedded its disposable document with the real cached embedding model, used a real synthetic SQLite database, and supplied an explicitly synthetic saved-web snapshot; it did not fetch a live shipping site. The public HTTPS fetch in T-08 is separate. The saved check `contains_example_domain=false` in T-08 refers to the extracted body not containing the page title; the title is recorded separately and the fetch succeeded.

An initial probe of an earlier existing server on port 8501 found connection refused. This is recorded in safe-runtime-checks.json. The new isolated startup in T-09 passed; the initial probe alone is not treated as an application startup defect.

## 7.3 Commands actually executed

Commands ran from the application repository root; `PYTHONDONTWRITEBYTECODE=1` was used for application verification processes where practical. Logs were redirected into docs/handover/evidence.

```sh
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python test_suite.py --mode extractive --output docs/handover/evidence/sample-extractive.txt
.venv/bin/python -m pip check
.venv/bin/python agentic_evaluation.py --case doc_warranty --case sql_filtered_count --case combined_sources --answer-mode grounded --time-budget 180 --output docs/handover/evidence/native-evaluation.json
.venv/bin/python agentic_evaluation.py --case sql_filtered_count --case combined_sources --answer-mode grounded --time-budget 180 --output docs/handover/evidence/native-evaluation-remaining.json
<original-project>/.venv/bin/python -m unittest discover -s tests -v  # cwd: frozen source snapshot
.venv/bin/python tmp/pdfs/runtime_verification.py
```

The startup script copied source into a temporary directory, launched Streamlit on 127.0.0.1:18501, polled `/_stcore/health`, then terminated only its own subprocess. T-07 used a generated two-page PDF and the actual `ingest._pdf_pages` reader without writing an index. T-08 called `web_sources.fetch_page('https://example.com/')` without adding it to the user's source catalog. Evidence-generating scripts are included under handover tooling or described in the evidence register.

## 7.4 Coverage and what remains to test

Regression modules cover ingestion rollback/schema migration, upload naming/path handling, cosine/lexical ranking, numeric/negation grounding, missing evidence, SQL authorizer and limits, database filters/aggregates, source scoping, MCP schemas/in-process/stdio, follow-up loops, provenance identity, settings, chat persistence, UI navigation and cancellation. PDF reader regressions mock pypdf; T-07 adds actual extraction. DOCX regression creates an actual Word document. SQLite/MCP tests use real local implementations while model decisions are scripted.

Tests are not an API endpoint coverage report: no separate application API exists. AppTest provides frontend/backend integration coverage without a real browser or native model. No code coverage percentage, load capacity, general answer-accuracy percentage or universal security guarantee was measured.

An independent team member should: install on a clean machine; record exact model variants; add one real PDF/DOCX/CSV/JSON; check page/section citations; change a document and verify rollback on invalid input; run SQL aggregates and ranking/filter questions; add/refresh/disable a web source; test multilingual paraphrases and malicious-source instructions; check unsupported questions; cancel during real inference; export/delete a synthetic conversation; test cached operation with networking disabled; and document accessible keyboard/screen-reader workflows. Use synthetic data until privacy and retention rules are accepted.
