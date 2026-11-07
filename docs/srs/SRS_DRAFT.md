# Software requirements specification draft

Version 0.1, 2026-10-24. Proposed baseline; PM approval pending.

Official names are in TEAM_AND_RACI.md. Academic IDs are held in the private local copy.

## 1 Introduction

This proposed requirements specification defines a local-first knowledge assistant for students working across documents, a small structured catalogue and approved public reference sources. Ferdaws must approve the problem, scope and quantitative targets. Audience: project team, reviewers, instructor and target users. RAG means retrieval-augmented generation; MCP means Model Context Protocol; evidence is a retrieved passage or row with provenance.

## 2 Overall description

The proposed product is a single-user local application. The workflow selects approved sources, plans a bounded query, retrieves evidence, verifies provenance/conflicts, generates locally and displays resolving citations. After explicit setup downloads, the core must operate without cloud accounts. The UI, model runtime, embedding model and vector store remain subject to feasibility research and approval. Windows is a candidate reference OS; supported environments must be declared after the hardware decision.

## 3 Functional requirements

### FR-001 Must

Ingest text PDF DOCX and UTF8 TXT from explicitly selected sources with exact provenance.

Acceptance: Each synthetic supported fixture yields passages with source ID and page/paragraph locator; scanned PDF reports unsupported OCR.

### FR-002 Must

Retrieve evidence from one approved read-only SQLite database.

Acceptance: Known fixture query returns correct row keys; write attempt denied and database bytes unchanged.

### FR-003 Must

Support controlled public internet retrieval only when approved and explicitly enabled.

Acceptance: Offline has zero non-loopback requests; approved HTTPS retrieval returns URL/time; private targets and redirect bypass denied.

### FR-004 Must

Generate local evidence-grounded answers with resolving source citations.

Acceptance: Every emitted citation maps to retrieved evidence; Hares verifies at least 16 of 20 frozen answerable cases are supported. Proposed quality threshold needs PM approval.

### FR-005 Must

Signal absent insufficient and conflicting evidence explicitly.

Acceptance: Five absent and three conflicting fixtures produce explanatory status without invented supporting sources.

### FR-006 Must

Coordinate purposeful specialized agents through bounded typed state.

Acceptance: Mixed-source tests show distinct planner retriever verifier and synthesis responsibilities with bounded retries.

### FR-007 Must

Provide source selection questions answers evidence and recoverable errors in a usable interface.

Acceptance: Three walkthroughs cover normal source selection missing evidence and backend failure without raw tracebacks.

## 4 Interface requirements

### INT-001 Must

Use versioned typed source answer citation and safe error envelopes.

Acceptance: Contract tests cover success absence conflict denial timeout model unavailable; breaking changes require ADR and affected-owner review.

### INT-002 Must

Verify actual MCP compatibility where feasible or explicitly describe MCP-like adapters and deviations.

Acceptance: MCP claim includes initialize negotiation tools listing call/error evidence with exact protocol/SDK versions; otherwise label MCP-like.

## 5 Non functional requirements

### NFR-001 Must

Run core document/database RAG locally without a cloud account after explicit setup downloads.

Acceptance: Network-disabled run loads installed artifacts indexes fixture and answers with local citations.

### NFR-002 Should

Index a 50-page text fixture within 120 seconds and finish a warm answer within 60 seconds on the agreed reference machine.

Acceptance: Five measured warm runs record CPU GPU RAM model quantization corpus. Hardware and targets require October 25 approval.

### NFR-003 Must

Support keyboard interaction with visible focus readable citations and labelled status.

Acceptance: Hares completes source selection question citation access and error recovery using keyboard only.

### NFR-004 Must

Provide reproducible installation pinned dependencies and traceable reviewed changes.

Acceptance: Independent reviewer follows clean-checkout setup runs checks and reproduces demo on declared OS.

## 7 Security requirements

### SEC-001 Must

Enforce resolved approved source roots and bounded extraction resources.

Acceptance: Traversal escaped symlink oversized invalid encoding and malformed fixtures fail safely.

### SEC-002 Must

Do not transmit local documents passages private queries or secrets online without separate explicit authorization.

Acceptance: Instrumented network tests show no local marker leaving loopback even with web enabled and injected sources; routine logs omit raw content.

### SEC-003 Must

Expose only fixed parameterized read-only SELECT operations over approved database views.

Acceptance: Writes ATTACH unsafe PRAGMA arbitrary model SQL and multiple statements denied; approved query succeeds.

### SEC-004 Must

Prevent retrieved content and model output from granting permissions, executing code or exceeding host policy.

Acceptance: Injected instructions cannot invoke out-of-policy filesystem network SQL-write or shell operations; UI output escaped.

## 6 Data requirements

Source ID/type/title/hash/version, exact page/paragraph/row/URL locator, snippet, evidence ID and retrieval time for web. Local retention and deletion documented; no unauthorized upload.

## 8 Constraints and assumptions

Four supplied sprint dates and protected examinations apply. Hardware capacity models and academic format pending confirmation.

## 9 Verification and acceptance

Independent automated/manual/security evidence and explicit PM approval required. Full product evidence pending.

## 10 Requirements traceability

See ../TRACEABILITY.md for requirement to design code tests evidence and release mappings.

## 11 Appendices and references

- [PMI PMBOK Guide Eighth Edition](https://www.pmi.org/standards/pmbok)
- [ISO IEC IEEE 29148 2018](https://www.iso.org/standard/72089.html)
- [ISO IEC 25010 2023](https://www.iso.org/standard/78176.html)
- [OWASP LLM Top 10 2025](https://genai.owasp.org/llm-top-10/)
- [MCP reference specification 2025 11 25](https://modelcontextprotocol.io/specification/2025-11-25)