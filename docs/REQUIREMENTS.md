# Requirements register

Proposed baseline for PM approval. Quantitative targets are project proposals, not standards mandates. Nothing is implemented merely because listed.

## FR-001 Must

The system shall ingest text PDF DOCX and UTF8 TXT from explicitly selected sources with exact provenance.

Reason: Required formats. Source: PM master prompt 2026-10-24.
Owner: Muhammad Nouman. WBS [4.3](tasks/4.3.md). Test T-FMT.
Acceptance: Each synthetic supported fixture yields passages with source ID and page/paragraph locator; scanned PDF reports unsupported OCR.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## FR-002 Must

The system shall retrieve evidence from one approved read-only SQLite database.

Reason: Structured knowledge. Source: PM master prompt 2026-10-24.
Owner: Muhammad Nouman. WBS [4.3](tasks/4.3.md). Test T-DB.
Acceptance: Known fixture query returns correct row keys; write attempt denied and database bytes unchanged.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## FR-003 Must

The system shall support controlled public internet retrieval only when approved and explicitly enabled.

Reason: Required optional online capability. Source: PM master prompt 2026-10-24.
Owner: Muhammad Nouman. WBS [4.7](tasks/4.7.md). Test T-WEB.
Acceptance: Offline has zero non-loopback requests; approved HTTPS retrieval returns URL/time; private targets and redirect bypass denied.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## FR-004 Must

The system shall generate local evidence-grounded answers with resolving source citations.

Reason: Core value. Source: PM master prompt 2026-10-24.
Owner: Mohamad Amer Altesheh. WBS [4.2](tasks/4.2.md). Test T-CITE.
Acceptance: Every emitted citation maps to retrieved evidence; Hares verifies at least 16 of 20 frozen answerable cases are supported. Proposed quality threshold needs PM approval.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## FR-005 Must

The system shall signal absent insufficient and conflicting evidence explicitly.

Reason: Honest answers. Source: PM master prompt 2026-10-24.
Owner: Mohamad Amer Altesheh. WBS [4.2](tasks/4.2.md). Test T-ABS.
Acceptance: Five absent and three conflicting fixtures produce explanatory status without invented supporting sources.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## FR-006 Must

The system shall coordinate purposeful specialized agents through bounded typed state.

Reason: Multi-agent mandate. Source: PM master prompt 2026-10-24.
Owner: Mohamad Amer Altesheh. WBS [4.6](tasks/4.6.md). Test T-AGENT.
Acceptance: Mixed-source tests show distinct planner retriever verifier and synthesis responsibilities with bounded retries.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## FR-007 Must

The system shall provide source selection questions answers evidence and recoverable errors in a usable interface.

Reason: User workflow. Source: PM master prompt 2026-10-24.
Owner: Abdelmagied Farhouda. WBS [4.4](tasks/4.4.md). Test T-UX.
Acceptance: Three walkthroughs cover normal source selection missing evidence and backend failure without raw tracebacks.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## NFR-001 Must

The system shall run core document/database RAG locally without a cloud account after explicit setup downloads.

Reason: Local-first mandate. Source: PM master prompt 2026-10-24.
Owner: Mohamad Amer Altesheh. WBS [4.2](tasks/4.2.md). Test T-OFFLINE.
Acceptance: Network-disabled run loads installed artifacts indexes fixture and answers with local citations.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## NFR-002 Should

The system shall index a 50-page text fixture within 120 seconds and finish a warm answer within 60 seconds on the agreed reference machine.

Reason: Proposed feasibility target. Source: PM master prompt 2026-10-24.
Owner: Mohamad Amer Altesheh. WBS [4.2](tasks/4.2.md). Test T-PERF.
Acceptance: Five measured warm runs record CPU GPU RAM model quantization corpus. Hardware and targets require October 25 approval.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## NFR-003 Must

The system shall support keyboard interaction with visible focus readable citations and labelled status.

Reason: Usability. Source: PM master prompt 2026-10-24.
Owner: Abdelmagied Farhouda. WBS [7.2](tasks/7.2.md). Test T-A11Y.
Acceptance: Hares completes source selection question citation access and error recovery using keyboard only.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## NFR-004 Must

The system shall provide reproducible installation pinned dependencies and traceable reviewed changes.

Reason: Maintainability. Source: PM master prompt 2026-10-24.
Owner: Mohamad Amer Altesheh. WBS [7.1](tasks/7.1.md). Test T-INSTALL.
Acceptance: Independent reviewer follows clean-checkout setup runs checks and reproduces demo on declared OS.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## SEC-001 Must

The system shall enforce resolved approved source roots and bounded extraction resources.

Reason: Least privilege. Source: PM master prompt 2026-10-24.
Owner: Muhammad Nouman. WBS [4.3](tasks/4.3.md). Test T-PATH.
Acceptance: Traversal escaped symlink oversized invalid encoding and malformed fixtures fail safely.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## SEC-002 Must

The system shall not transmit local documents passages private queries or secrets online without separate explicit authorization.

Reason: Privacy mandate. Source: PM master prompt 2026-10-24.
Owner: Muhammad Nouman. WBS [4.7](tasks/4.7.md). Test T-EXFIL.
Acceptance: Instrumented network tests show no local marker leaving loopback even with web enabled and injected sources; routine logs omit raw content.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## SEC-003 Must

The system shall expose only fixed parameterized read-only SELECT operations over approved database views.

Reason: Read-only mandate. Source: PM master prompt 2026-10-24.
Owner: Muhammad Nouman. WBS [4.3](tasks/4.3.md). Test T-SQL.
Acceptance: Writes ATTACH unsafe PRAGMA arbitrary model SQL and multiple statements denied; approved query succeeds.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## SEC-004 Must

The system shall prevent retrieved content and model output from granting permissions, executing code or exceeding host policy.

Reason: Untrusted content. Source: PM master prompt 2026-10-24.
Owner: Muhammad Nouman. WBS [4.6](tasks/4.6.md). Test T-INJECT.
Acceptance: Injected instructions cannot invoke out-of-policy filesystem network SQL-write or shell operations; UI output escaped.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## INT-001 Must

The system shall use versioned typed source answer citation and safe error envelopes.

Reason: Integration. Source: PM master prompt 2026-10-24.
Owner: Mohamad Amer Altesheh. WBS [3.1](tasks/3.1.md). Test T-API.
Acceptance: Contract tests cover success absence conflict denial timeout model unavailable; breaking changes require ADR and affected-owner review.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.

## INT-002 Must

The system shall verify actual MCP compatibility where feasible or explicitly describe MCP-like adapters and deviations.

Reason: Protocol mandate. Source: PM master prompt 2026-10-24.
Owner: Muhammad Nouman. WBS [4.7](tasks/4.7.md). Test T-MCP.
Acceptance: MCP claim includes initialize negotiation tools listing call/error evidence with exact protocol/SDK versions; otherwise label MCP-like.
Verification: Automated checks plus independent manual/review evidence as specified. Status: Proposed baseline; PM approval pending.
