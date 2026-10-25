# 06 Security assessment

## 6.1 Scope and method

This is a source-based assessment with safe local regression checks and a public example-page fetch. It is not a penetration test, malware analysis or security certification. No external target was attacked, real secrets were printed, private data exported or destructive parser/load test executed. Severity assumes a trusted local single user unless stated otherwise.

A bounded source/document pattern scan found zero matching private keys or common literal token patterns (`evidence/secret-scan.json`). This does not prove that no secrets exist in history, binary files, datasets or unknown token formats. No cloud credential is required by the observed application path.

## 6.2 SEC-F01: Local UI and persistence

**Severity:** Medium; High if exposed to other users. **Evidence:** `start.command:5`; `app.py:36-39`; `chat_history.py:26-67`; `source_connections.py:63-77`.

**Finding:** No application login, per-user authorization, encryption layer or retention controls were found. Chat content, retrieved evidence, SQL receipts and web snapshots are stored locally in plaintext.

**Potential impact:** Another account/process with filesystem access or a remotely exposed instance could obtain private sources and conversations. Loopback binding limits the normal network exposure but is not a multi-user security boundary.

**Verification:** Confirmed design limitation by source inspection; no unauthorized access attempted.

**Recommended mitigation:** Keep single-user loopback operation; document file ownership, disk encryption, backup and deletion policies. Add an authentication/authorization design before shared deployment.

## 6.3 SEC-F02: Document ingestion

**Severity:** Medium. **Evidence:** `app.py:478-480`; `ingest.py:66-178`, `ingest.py:327-415`.

**Finding:** The 25 MB upload limit constrains input bytes; parsers run in the application process without an explicit CPU, decompressed-size, page-count or memory sandbox. DOCX is ZIP-based and PDFs/JSON can have expensive structures.

**Potential impact:** A malicious or pathological file may exhaust memory/CPU or stall the local process. This is a plausible resource-exhaustion risk, not a demonstrated exploit.

**Verification:** Static evidence; destructive stress/fuzz tests not run.

**Recommended mitigation:** Parse in a bounded worker with time/memory and expanded-content limits; add a quarantine/failure path and targeted safe parser tests.

## 6.4 SEC-F03: Untrusted retrieval and shared-model answer checks

**Severity:** Medium. **Evidence:** `agent_roles.py:66-133`, `agent_roles.py:548-561`; `rag_core.py:676-843`, `rag_core.py:676-843`.

**Finding:** Source text and catalog labels enter model prompts. Prompts state that evidence is untrusted, and tool/SQL/URL guards constrain actions. Claim review may reuse the same local model as the writer.

**Potential impact:** Malicious evidence may steer content or source selection; correlated writer/reviewer errors can pass a misleading answer. Read-only tools reduce destructive capability but do not prove answer integrity.

**Verification:** Boundary tests passed; no comprehensive native adversarial benchmark or independent security sign-off.

**Recommended mitigation:** Maintain non-model capability checks, expand multilingual injection tests and require users to inspect evidence for consequential decisions. Evaluate independent verification methods.

## 6.5 SEC-F04: External MCP host access

**Severity:** Medium. **Evidence:** `space_mcp.py:161-209`, `space_mcp.py:345-367`; `connections_ui.py:138-150`.

**Finding:** A configured stdio host can query the workspace's enabled data and invoke web_refresh directly. The app's natural-language freshness gate is not a server-wide authorization policy.

**Potential impact:** A trusted host can read private evidence and initiate public network GETs. Any host-side cloud transfer is outside this app's controls.

**Verification:** Confirmed capability boundary; no cloud host was connected during the audit.

**Recommended mitigation:** Explain host trust and data sharing; configure only necessary sources/workspaces. If required, add server-level refresh and per-host access controls.

## 6.6 SEC-F05: Message rendering and possible browser egress

**Severity:** Medium. **Evidence:** `app.py:728`; `rag_core.py:676-843`.

**Finding:** Chat messages are rendered as Markdown without a project-level link/image allowlist. HTML helpers escape user values, but that does not establish a policy for remote Markdown resources.

**Potential impact:** Injected or model-generated image/link markup could cause browser requests or misleading navigation, depending on Streamlit renderer behavior. Browser exfiltration was not demonstrated.

**Verification:** Potential risk from static data flow; actual renderer egress behavior Unverified.

**Recommended mitigation:** Verify rendering with safe canary URLs; consider stripping remote images and validating links before display. Do not equate HTML escaping with a complete output policy.

## 6.7 SEC-F06: Errors and diagnostic traces

**Severity:** Low. **Evidence:** `space_mcp.py:193-199`; `source_connections.py:208-209`; `research_workflow.py:457-462`, `research_workflow.py:669-671`; `app.py:524-525`.

**Finding:** Detailed database/parser/model errors and tool arguments can appear in UI warnings and persisted research metadata. No general secret-redaction/logging policy was found.

**Potential impact:** Sensitive schema names, paths, SQL bindings or data fragments can be revealed to anyone who can view/export chats or logs.

**Verification:** Confirmed exposure paths; actual user data was not copied into this report.

**Recommended mitigation:** Separate user-facing errors from restricted diagnostics and redact sensitive arguments before persistence/export where required.

## 6.8 SEC-F07: Dependencies, native libraries and release process

**Severity:** Medium assurance gap. **Evidence:** `requirements.txt:1-7`; `requirements-local.lock.txt`; `sdk_utils.py:96-137`.

**Finding:** Pinned package versions exist, but no vulnerability scan evidence, hash-locked supply chain, project SBOM or clean release reproduction was found. Native evaluation emitted duplicate Objective-C class and deprecated-client warnings.

**Potential impact:** Unassessed dependency vulnerabilities and native compatibility problems can affect reliability/security. No particular CVE or exploitable library defect is established.

**Verification:** pip check passed; vulnerability database scan and binary analysis Not Run. Runtime warnings observed in native log.

**Recommended mitigation:** Perform dependency advisory review/SBOM, validate artifact hashes and investigate runtime warnings. Migrate deprecated direct clients before upgrading incompatible runtimes.

## 6.9 Existing controls and residual risks

| Area | Observed control and evidence | Verification / residual gap |
|---|---|---|
| Credentials | Local SDK path; no required Azure key; scan result in evidence | Pattern scan only; no history/entropy audit |
| Path traversal | Filename validation, symlink rejection, root containment | Ingestion/upload boundary regressions passed; hostile filesystem race audit not performed |
| Uploads | Extension list, nonempty data, 25 MB cap, chat limit of 10 files | No full parser sandbox; see SEC-F02 |
| SQL | Read-only URI, query_only, trusted_schema off, authorizer, function whitelist | Write/attach/extension/multistatement tests passed; query correctness remains model-dependent |
| Query resource use | Two-second progress handler, <=50 rows, <=32 result columns, cell truncation | Real SQLite budget tests passed; no large malicious-database fuzzing |
| SSRF / internet | HTTPS 443, no URL credentials, global-IP DNS check, pinned address/TLS, redirect revalidation | Private-address/redirect regressions passed; no broad SSRF bypass claim |
| Web content | No cookies, JavaScript, crawling or login; <=1.5 MB response, <=180k saved chars | Snapshot freshness and extraction fidelity remain limitations |
| Agent tools | Role allowlists, enabled-source checks, validated IDs and bounded rounds/calls | Prompts do not establish isolation; shared process and external host trust remain |
| Data exfiltration | No arbitrary URL or shell tool in role action set | Renderer/host/downloader egress not comprehensively audited |
| Logging / errors | Generation errors expose exception types; some tool errors include details | No complete data classification/redaction/retention policy |
| Defaults | Loopback launcher; telemetry setting disabled when SDK option exists | Direct alternate launch may change exposure; all SDK network activity not packet-captured |

Recommended order: confirm operating scope and host trust, reproduce the renderer/ingestion risks safely, establish data and dependency policies, then close findings through a separately authorized implementation task. No mitigations were applied to application code during this handover.
