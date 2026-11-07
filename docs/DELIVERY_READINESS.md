# Current project and delivery plan

**Windows-first follow-up:** Ferdaws has made Windows the primary platform. See
[WINDOWS_SETUP.md](WINDOWS_SETUP.md), [the Windows evidence register](evidence/windows/README.md)
and [PR #2](https://github.com/Ferdaws-c/multi-agentic-rag/pull/2) for the latest platform/CI status.
The fresh Windows suite now has 376 passing scripted tests and the real browser completed warranty
and SQLite questions. The separate native seven-case suite passed 4/7; its quality failures remain
open. This supersedes the earlier platform/CI observations below without changing their historical evidence.

Review date: **7 November 2026**. Source baseline: `e89225b32dcc1d1ed2df4a27dc1e7598e0799427`.
Current changes are on `codex/team-guides-report-templates`, pending technical review and PM acceptance.

## Where we are

**An integrated Multi-Agentic RAG MVP exists. Final release acceptance is still open.**

Space uses a local model in separate planner, document/database/web researcher, evaluator and writer roles. Real MCP tools retrieve evidence. The programmed coordinator enforces scope and bounded rounds/calls; it is not another AI agent. Streamlit provides the application, Foundry Local provides inference, and SQLite stores the local index and chats. There is no separate FastAPI backend.

The implemented source scope is readable PDF, DOCX, TXT, Markdown, CSV and JSON; managed SQLite copies; and explicitly connected public HTTPS snapshots. OCR, arbitrary internet search, other database engines, multi-user hosting and arbitrary external MCP provider management are not implemented. Their necessity must be resolved against the accepted scope, not assumed from the word “RAG.” The project is not restricted to a student-only audience; confirm actual users and needs with stakeholder evidence.

```mermaid
flowchart LR
 Q[Question] --> P[AI planner]
 P --> R[AI source researchers]
 R --> M[MCP: documents, SQLite, saved pages]
 M --> E[AI evaluator]
 E -->|Enough evidence| W[Writer]
 W --> A[Answer and source evidence]
 E -->|More research within limits| C[Programmed coordinator]
 C --> R
```

## What the evidence establishes

The review inventory covers **115 tracked documentation files**, including **67 parsed JSON records**, the handover, evaluation archive, logs and diagrams. [Documentation inventory](review/2026-11-07/documentation-inventory.json) preserves names, hashes, document headings and evaluation summaries. It is an inventory and evidence review, not a replay of every archived run or independent human acceptance.

- The old handover records **357 Mac regression passes**. `VALIDATION.md` records an earlier **326**. These are different historical runs.
- The preserved complete seven-case live-model report records **5/7**, with both combined-source cases failing. Other focused reports later show a **1/1** actual-web combined demonstration and **2/2** focused combined checks.
- The natural-language report's **8/8** is explicitly an aggregate of focused reruns, not one complete uninterrupted suite.
- The teacher demonstration's recorded implementation hashes differ from this checkout for several modules even after normalizing CRLF line endings. The evaluation index's statement that those hashes match “current source” must not be repeated as present-day validation.
- A fresh Windows baseline here ran **359 tests with 120 error entries**, predominantly locked SQLite cleanup. The review branch fixes deterministic connection closure in runtime/evaluation code and fixtures. A further budget-exit race was found and fixed by draining already-started tool calls before closing the MCP session.
- New lifecycle, early-return and concurrent-budget regressions accompany those fixes. The latest machine-readable [verification record](review/2026-11-07/verification.json) is the authority for the final rerun and tested file hashes. Historical failures are retained alongside it.
- The evaluator harness now accepts a completed `scoped_document` read as a legitimate document retrieval path and retains the reported mode. It no longer labels that path “semantic.” Separate native semantic-quality acceptance remains open.

Scripted tests verify contracts and guards. They do not establish real-model accuracy, clean-device installation, fully disconnected operation, independent QA or standards certification.

## Deliver a standards-aligned project

Use a single evidence chain: **user need -> approved requirement -> design module -> implementation -> executed test -> reviewer decision -> release**.

| Course reference | What we must deliver | Current gap |
| --- | --- | --- |
| ISO/IEC/IEEE 29148:2018 | Approved, clear SRS and requirement/design/test traceability | Retrospective draft exists; scope, priority, acceptance thresholds and approval still need reconciliation |
| IEEE 1016-2009 | Context, composition/logical and information/data views with interfaces | Architecture narrative exists; final SDD needs a data/ER view, stakeholder concerns and approved boundaries |
| ISO/IEC 25010:2023 | Selected quality characteristics, concrete measures, agreed targets and measured results | No accepted hardware/workload/quality targets or complete current measurements |
| ISO/IEC/IEEE 12207:2026 | Evidence of requirements, implementation, verification, validation, configuration and delivery | Reviewed baseline, change records and acceptance/release evidence remain incomplete |
| IEEE 1012 course reference | V&V plan, repeatable results, defect/retest evidence and independent validation | Automated checks exist; independent manual acceptance and current complete native-model evidence remain open |

The published ISO references above were checked against the official catalog. IEEE 1016-2009 is **inactive-reserved**, retained because the professor explicitly requests its SDD structure. Confirm the course's intended 1012 edition and any additional domain standard before claiming clause conformance. The public descriptions do not provide a complete normative clause audit.

The [28-requirement working register](review/2026-11-07/requirements-traceability.csv) preserves the handover SRS IDs, descriptions, existing references, acceptance checks and proposed delivery owners. All stakeholder approvals remain pending. These IDs belong to `docs/handover/11_SRS_DRAFT.md`; earlier foundation documents can use the same IDs for different statements. Reconcile them with an explicit crosswalk before approving one canonical SRS; never silently merge or renumber them.

## Remaining work, by existing responsibility

These are closure inputs for the members' existing sprint cards, not new deadline commitments. Preserve Nov 2-8 exam protection and the official Nov 8 / 15 / 22 milestones. Engineering starts again Nov 9; do not pretend missing work met an earlier milestone.

| Closure work | Owner / reviewer | Evidence required to close |
| --- | --- | --- |
| Requirements and scope | Ferdaws coordinates; Amer + Hares check | Approved users/scope, reconciled requirement IDs, priority, owner and measurable acceptance; explicit decision on saved pages / SQLite / OCR exclusions |
| Technical baseline and integration | Amer; peer review by Nouman / Abdelmagied | Review these fixes at the latest commit; reproducible tests, clean branch and reviewed PR; no direct main push |
| Real-model evaluation | Amer; Hares independently checks | Completed seven-case grounded run on the accepted code/model; retain every failure, all requested facts, mode, receipts, model IDs and elapsed times; separate semantic retrieval test |
| Source-to-claim support | Amer + Abdelmagied; Hares | Decide accepted citation contract; if per-claim attribution is required, implement and test it. Current Sources panel alone does not provide enforced per-claim mapping |
| UI and clean setup | Abdelmagied; Hares | Follow TEAM_LOCAL_SETUP on another device; record packages/models/hardware, all sample workflows, errors/cancel/export/delete and keyboard/accessibility checks |
| Security and privacy | Nouman; Hares + Amer | Threat model; malicious-source tests; parser CPU/memory/time/decompressed limits; safe renderer canary; trusted MCP-host scope; diagnostic redaction and retention/backup/restore policy |
| Runtime and dependencies | Nouman + Amer; Hares | Exact package/model/native artifact identities and notices, dependency advisory review; investigate SDK deprecations / native warnings without blind upgrades |
| Offline, recovery and quality | Hares; Nouman supports | Cached workflows with OS-enforced network blocking; synthetic backup/restore; agreed corpus/hardware latency, memory/disk, supported-answer and failure measures |
| Automation and release | Amer + Nouman; Hares | CI configuration and a real successful hosted run, reviewed tagged candidate, manifest/checksums and no private runtime data in deliverables |
| Professor submission | Ferdaws consolidates | English progress + final reports with all required sections; actual contributions/effort; private IDs only in academic copy; professor repo access and approved demo/video; final acceptance record |

For each quality target, record the workload, hardware, model, metric, threshold, actual result and evidence. Proposed gates include zero unaccepted critical defects, no permitted write through read-only tools, valid evidence for every accepted answer claim and all agreed critical scenarios passing. These require PM/reviewer agreement; they are not newly measured results.

## Resolve every handover issue without losing history

| Original issue | Current disposition |
| --- | --- |
| I-01 dirty/untracked baseline | Original snapshot is now committed in the cloned baseline. This review branch still needs approval and a release identity |
| I-02 retrieval-mode assertion | Repaired in review branch with tests; fresh live-model rerun pending |
| I-03 interrupted / disk-blocked native run | Preserve incomplete records; provide headroom and complete the current full run |
| I-04 unapproved requirements | Open; PM scope/targets and requirements crosswalk required |
| I-05 parser resource isolation | Open; input byte cap alone is insufficient |
| I-06 licence / model notices | Owner decision and exact artifact review open before public distribution; do not invent a licence |
| I-07 SDK warning / deprecated client | Open; compatibility evidence and reviewed migration required |
| I-08 clean setup / hard offline | Open; guides and regression passes are insufficient |
| I-09 plaintext / retention / backup | Open; document single-user boundary and verify approved policy |
| I-10 injection / same-model review | Open; code boundaries exist, broader native attacks and separate review required |
| I-11 Markdown renderer egress | Open; harmless canary check and output policy required |
| I-12 per-claim provenance | Open; resolve acceptance contract, then implement if required |
| I-13 CI / coverage / dependency scan | Open; run and retain actual hosted checks and advisory evidence; agree a justified coverage policy |
| I-14 stale documentation | Current guide/index/report templates added; historical reports retained as historical evidence |
| I-15 scale / complex modules | Open; measure first, then make targeted improvements |
| I-16 broader integrations | Scope decision pending; avoid adding features without an accepted need |

No independent approvals, complete compliance or release acceptance are asserted here. Human review and hardware/model-dependent checks cannot be replaced by document edits.

## Final package

Prepare a reviewed source commit/tag; package and exact model manifest; install/user guide; SRS and traceability; SDD diagrams; quality and test records with failures; security/limitations and licence decisions; demo/video; and the completed professor report. Keep private sources, chats, credentials, model weights and academic IDs out of shared code packages. Ferdaws records acceptance after Amer's technical confirmation and independent QA/security review.

Official references: [29148](https://www.iso.org/standard/72089.html), [12207](https://www.iso.org/standard/90219.html), [25010](https://www.iso.org/standard/78176.html), [1016 status](https://standards.ieee.org/ieee/1016/4502/).
