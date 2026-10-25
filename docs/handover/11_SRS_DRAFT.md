# 11 Initial ISO/IEC/IEEE-aligned SRS draft


## 11.1 Status, purpose and scope

**Draft for PM and teacher review; no historical approval or final academic acceptance is implied.** This SRS expresses proposed/intended requirements derived from the supplied master prompt, current project documentation and observed constraints. The implementation column is evidence status, not stakeholder approval. All requirement approvals remain pending.

The product is a local-first single-user research workspace combining document retrieval, SQLite research and optional saved public-web evidence with local AI role decisions. It aims to make answers inspectable through original evidence. OCR, general internet search, arbitrary external MCP providers and non-SQLite sources are excluded from the observed implementation; the PM must decide whether any belong in the approved future baseline.

## 11.2 Definitions and users

RAG: retrieval of evidence followed by evidence-conditioned generation. MCP: Model Context Protocol tool/resource interface. Agent role: a separately prompted model decision context with validated outputs and limited tools. Coordinator: programmed dispatch/limits, not another AI decision-maker. Provenance: the source identity, passage/page or executed SQL/web time supporting retrieved information. Local-first: routine processing stays on the device after setup, with explicit network-dependent features documented.

Primary user: one local researcher/student. Supporting users: developer/operator and independent reviewer. The PM approves scope and accepts the baseline; a quality/security reviewer evaluates evidence. There is no implemented multi-user role or account model.

## 11.3 Operating environment and interfaces

Observed environment is Python 3.12.4/macOS arm64 with compatible Foundry, Streamlit, MCP, document parser and SQLite libraries. Chat and embedding models require local cache assets and sufficient memory/storage. The product has browser UI events, Python function contracts, SQLite schemas, MCP in-process/stdio transport and a constrained HTTPS reader. No separate app REST API or mandatory cloud endpoint is specified by current behavior.

## 11.4 Functional, interface, data, quality and security requirements

Each statement below is proposed/intended unless a later PM approval record explicitly accepts it. Verification status is scoped to this handover. Identifiers may be retained when requirements are refined; changes should be recorded rather than silently renumbered.

| ID | Proposed requirement | Observed implementation | Traceability | Acceptance criterion |
| --- | --- | --- | --- | --- |
| FR-001 | The system shall ingest readable TXT, PDF, DOCX, Markdown, CSV and JSON into searchable passages. | Complete within supported text scope | ingest.py:59-178; T-01, T-07 | Use one valid fixture per format; verify original content remains retrievable. |
| FR-002 | The system shall preserve PDF page and available section/document provenance. | Complete within extraction scope | ingest.py:327-371; T-01, T-07 | A two-page fixture must return the original one-based page for each passage. |
| FR-003 | The system shall retain the prior index when a replacement cannot be read, embedded or committed. | Complete in regression scope | ingest.py:501-555; T-01 | Inject parser/embedding/SQL failure into a temporary workspace; compare original rows. |
| FR-004 | The system shall retrieve scoped document passages using the configured ranking mode and disclose semantic fallback. | Complete in regression scope | rag_core.py:339-406; space_mcp.py:229-299; T-01 | Paraphrase/keyword fixtures return evidence in scope; failed semantic client reports lexical fallback. |
| FR-005 | The system shall provide AI-answer and exact-quotation modes without relabelling failed generation as AI success. | Complete in regression scope | rag_core.py:676-843; T-01 | A rejected generated draft yields generation_unavailable; explicit quotations retain original text. |
| FR-006 | The system shall let model-backed planner/specialist/evaluator roles research and request bounded follow-ups. | Complete structurally; native breadth Partial | agent_roles.py:636-731; research_workflow.py:383-677; T-01, T-05 | Scripted workflow demonstrates retry; independent native corpus must meet approved acceptance criteria. |
| FR-007 | The system shall execute supported SQLite research against managed copies without modifying originals. | Complete in regression scope | source_connections.py:104-273; T-01, T-05 | Compare source bytes before/after count, select and denied write operations. |
| FR-008 | The system shall acquire only explicit public HTTPS pages and retain fetch time and resolved URL. | Complete for saved-page scope | web_sources.py:116-161; T-01, T-08 | Fetch approved fixture; verify provenance and rejection of private/credential URLs. |
| FR-009 | The system shall expose saved-source evidence and research status with each answer. | Partial | app.py:365-415; research_workflow.py:783-791; T-01 | Reviewer opens source passage and trace; requested facts must map to evidence. Per-claim mapping remains proposed. |
| FR-010 | The system shall persist, rename, export and delete local synthetic chat sessions. | Complete in regression scope | chat_history.py:101-285; app.py:210-252; T-01 | Create/export/delete a fixture conversation; unrelated sources remain intact. |
| FR-011 | The system shall cancel active replies and suppress publication after cancellation. | Complete in regression scope | chat_jobs.py:23-103; cancellable_chat.py:9-65; T-01 | Cancel a controlled request; UI recovers and no late answer is saved. |
| FR-012 | The system shall disclose absent evidence and failed/unavailable AI decisions. | Complete in regression scope | research_workflow.py:669-791; T-01 | Unsupported request and invalid model response do not become fabricated success. |
| INT-001 | The system shall expose typed MCP source tools and structured results. | Complete | space_mcp.py:161-357; T-01 | Discover tools with the real SDK and validate required schemas and errors. |
| INT-002 | The system shall support a local external MCP client over stdio. | Complete in fixture scope | space_mcp.py:360-367; tests/test_research.py:147-157; T-01 | Launch a temporary workspace via StdioServerParameters and query its permitted source. |
| INT-003 | The UI shall serve the configured local single-user workflow through Streamlit. | Complete in regression/startup scope | start.command:1-5; app.py:449-856; T-01, T-09 | Start a disposable copy, access health/page and execute AppTest workflows. |
| DATA-001 | The system shall maintain source filenames, hashes and query/fetch metadata sufficient to trace returned evidence. | Partial | ingest.py:181-201; source_connections.py:275-284; T-01 | Verify document hash, SQL bindings and web timestamps; complete immutable model manifest remains open. |
| DATA-002 | The project shall define retention, backup and restore rules for sources, chats and indexes. | Missing approved policy | SEC-F01; I-09 | PM approves policy; reviewer restores a synthetic backup without exposing private data. |
| NFR-001 | After required downloads, approved document/database/saved-page workflows shall operate with network disabled. | Partial; hard offline Unverified | sdk_utils.py:68-137; T-11 | Run a cached synthetic workflow under OS network blocking and record failures/egress. |
| NFR-002 | The project shall define and verify response-time, memory, disk and corpus-size targets on identified hardware. | Missing approved targets | I-03, I-15 | PM approves workload/hardware/limits; measured results meet those limits. No numerical SLA is invented here. |
| NFR-003 | The implementation shall enforce configured research round and tool-call limits. | Complete for between-step limits | research_workflow.py:414-439; research_workflow.py:702-707; T-01 | Attempts past the configured maximum stop; clarify that in-flight inference is not a hard deadline. |
| NFR-004 | The handover shall identify a reproducible source, package and model baseline. | Partial | review-snapshot.json; requirements-local.lock.txt; I-01, I-08 | Verify hashes, replay a clean install and record exact model artifact versions/licenses. |
| NFR-005 | The project shall retain automated checks and independent acceptance evidence for approved requirements. | Partial | tests/; this draft; I-04, I-13 | Map each accepted requirement to a reproducible check and designated reviewer decision. |
| SEC-001 | SQL tools shall reject writes, attachments, extension loading and unauthorized table/function access. | Complete for tested cases | source_connections.py:174-218; T-01 | Denied statements fail; original copy hash and SELECT result remain unchanged. |
| SEC-002 | Web acquisition shall reject private/local addresses, credentials, non-HTTPS/443 and unsafe redirects. | Complete for tested cases | web_sources.py:18-58; T-01 | Use safe synthetic DNS/redirect responses; no request reaches private destinations. |
| SEC-003 | Uploads shall enforce allowed types, bounded input bytes and safe local paths. | Complete at input boundary; parser isolation Partial | ingest.py:37-56; chat_uploads.py:7-47; T-01 | Reject traversal/symlink/oversize fixtures; separately measure parser-resource controls. |
| SEC-004 | Retrieved text shall not expand tool permissions or enable arbitrary code/URL execution. | Partial assurance | agent_roles.py:244-400; space_mcp.py:201-208; T-01 | Malicious source fixtures cannot bypass code-level scope/tool/SQL controls; evaluate native attacks independently. |
| SEC-005 | Distributed artifacts shall exclude actual secrets, private datasets and machine-specific credentials. | Complete for bounded package inspection | secret-scan.json; archive manifest | Inspect selected files and archive entries; verify no user DB/cache/env or raw Git objects are present. |
| SEC-006 | The project shall define trusted-host access and output-rendering/diagnostic data policies. | Missing complete policy | SEC-F04 to SEC-F06 | Approve scope and test safe canary rendering and diagnostic redaction before shared use. |

## 11.5 Data requirements

The document index stores source name, text, JSON vector, page/section/chunk and hash. Conversations store message content, evidence and research metadata. Source catalog stores enabled state and web provenance; database copies are local files. The supplied sample dataset is synthetic. Private operational data is not part of the handover archive. A retention, deletion and backup policy still needs approval; database deletion/UI operations do not establish secure erasure.

## 11.6 Constraints, assumptions and unresolved decisions

- A trusted local user and filesystem are the current operating boundary. Authentication and shared hosting would require new requirements and implementation.
- Setup/model acquisition and page refresh may require internet; a fully disconnected runtime remains to be independently verified.
- Readable PDFs are assumed; scanned documents require external OCR. SQLite ordinary tables are the supported database scope.
- Small-model role/output failures and incomplete retrieval must be treated as expected conditions, not disguised as success.
- Network, disk, memory, accessibility, model quality and recovery targets are not approved. Record them as TBD with an owner, rather than inventing benchmarks.
- Exact model variants, redistribution permissions, clean installation and independent acceptance remain open.

## 11.7 Approval and traceability process

The PM should review each requirement's necessity, priority, source, owner, acceptance method and approval state; resolve broad internet/database scope; then freeze a reviewed source version. Requirements link to tests/findings/issues in the table and to the evidence register. Proposed future tests are not reported as executed. Acceptance requires a separate reviewer decision against the approved baseline.

The structure is informed by [IEEE 29148 requirements-engineering overview](https://standards.ieee.org/ieee/29148/6937/); quality evaluation is framed by [ISO 25010 overview](https://www.iso.org/standard/78176.html). This draft does not claim a normative clause audit, certification or complete compliance.
