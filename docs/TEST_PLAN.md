# Test strategy and initial matrix

Planned product checks below are not executed results. Use synthetic authorized fixtures only.
Seeded TXT spike unit tests are separate from full semantic/agent product evaluation.

PM clarification: Sprint 1 is QA research and proposed cases only, included in the individual
research DOCX on the main task card. Actual independent product-test execution begins in later
sprints. No code, prototype demonstration or manual product test is required today.

Freeze 20 answerable synthetic questions, five missing-evidence cases and three conflicting-source
cases before evaluation. Separate development and evaluation sets. Every emitted citation must map
to actual retrieved evidence. Proposed support target is 16/20; Hares verifies semantic support.
Hardware/performance and quality thresholds need PM approval; never silently adjust cases to improve results.

Manual record: test ID requirement version commit runtime model hardware reproduction expected
actual evidence Pass/Fail/Blocked/Not Run severity owner resolution and retest. AI may draft tests;
Hares performs actual manual interactions. Sanitized evidence must not leak private sources.

Test families: T-FMT formats/provenance; T-DB database results; T-WEB approved public source and
offline denial; T-CITE citation/support; T-ABS absent/conflict; T-AGENT bounded roles; T-UX workflow;
T-OFFLINE; T-PERF; T-A11Y; T-INSTALL; T-PATH; T-EXFIL; T-SQL; T-INJECT; T-API; T-MCP.
Exact requirement acceptance is in REQUIREMENTS.md and TRACEABILITY.md.

Security negatives: indirect injection, spoofed citations, escaped roots/symlinks, malformed oversized
documents, unsafe SQL writes/ATTACH/PRAGMA, unauthorized tools, SSRF redirects/private IPv4/IPv6,
private marker exfiltration, unbounded retries and sensitive logs. Test local synthetic targets only.
Install/reliability: clean declared OS, missing model, failed extraction, cancellation, timeout and
safe restart. CI covers deterministic small tests; model tests and manual acceptance need separate evidence.

Defect template: Test ID; Requirement; Version/environment; Steps; Expected; Actual; Sanitized evidence;
Severity; Owner; Fix PR; Retest version and outcome.
