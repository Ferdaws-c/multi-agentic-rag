# Evidence register


## How to verify the claims

All artifact names in the table are under docs/handover/evidence unless an output path is specified. Evidence is separated by capture/version. The final source is output/handover/source_snapshot in this workspace and source/ inside the package. Source references are relative to that application root and use one-based lines; the source map records definitions. Earlier native reports carry their own implementation_sha256 values and are not evaluations of every later working-tree change.

| Evidence ID | Supported claim | Artifact | Scope / limitation |
| --- | --- | --- | --- |
| EV-01 | Initial Git revision, dirty status and original hashes | baseline.json; git-status-before.txt; git-diff-stat.txt | Initial checkout; not final snapshot identity |
| EV-02 | Final preserved source identity and concurrent-change list | review-snapshot.json; review-source-map.json | Current report code references target this snapshot |
| EV-03 | 357 passing original-checkout regressions | unittest.log | 69.776 seconds; scripted models; code evolved during audit |
| EV-04 | 357 passing frozen-snapshot regressions | snapshot-unittest.log | 19.452 seconds; final regression baseline |
| EV-05 | 14 passing sample extractive questions | sample-extractive.txt; sample-extractive-console.log | Initial checkout and existing public sample index; no generation |
| EV-06 | Correct warranty answer; failed semantic-mode harness assertion | native-evaluation-interrupted.json; native-evaluation.log | 52.771 seconds; initial hashes; incomplete multi-case process |
| EV-07 | Native filtered SQL count pass; combined evaluation blocked | native-evaluation-remaining.json; native-evaluation-remaining.log | 62.741-second SQL pass; combined result not saved after ENOSPC |
| EV-08 | Real PDF extraction/page check | real-pdf-parser.json | Generated two-page synthetic fixture; actual pypdf |
| EV-09 | Public web fetch and initial unavailable server probe | safe-runtime-checks.json | Fetch succeeded without saving catalog; original 8501 probe refused |
| EV-10 | Isolated startup readiness | isolated-startup.json; isolated-startup.log | Copied source, no models; HTTP 200 on 18501 then own process stopped |
| EV-11 | Installed packages and dependency consistency | environment.json; pip-check.txt | Existing environment; no clean install or CVE audit |
| EV-12 | Bounded token/credential pattern scan | secret-scan.json | Zero matches; no guarantee for history/binaries/unknown patterns |
| EV-13 | History and changes relative to HEAD | git-history.txt; provenance-comparison.json | 91 commits; no complete AI/human authorship record |
| EV-14 | Final file and deliverable integrity | snapshot-validation.json; package-validation.json; checksums.sha256 | Generated during final QA; file hashes prove identity, not correctness |

## Significant source claims

| Claim | Supporting source |
|---|---|
| Format extraction and no OCR | `ingest.py:59-178` |
| Transactional index replacement | `ingest.py:501-555` |
| Full-read Python vector ranking | `rag_core.py:108-124`, `rag_core.py:339-406` |
| Distinct validated model roles | `agent_roles.py:66-133`, `agent_roles.py:542-731` |
| Bounded research, source scope, retry and recovery | `research_workflow.py:383-791` |
| Genuine MCP and stdio entry point | `space_mcp.py:17-20`, `space_mcp.py:161-367` |
| Read-only SQL enforcement | `source_connections.py:144-218` |
| Typed aggregate parameter binding | `source_connections.py:220-273` |
| Public-IP/TLS/redirect and response limits | `web_sources.py:18-58`, `web_sources.py:116-161` |
| Persistent plaintext conversations | `chat_history.py:26-67`, `chat_history.py:221-267` |
| Writer failure/citation behavior | `rag_core.py:676-843` |
| Model loading/download effects | `sdk_utils.py:68-137` |
| External host permission disclosure | `connections_ui.py:138-150` |

## External references

Official sources were consulted on 25 October 2026 for terminology and high-level practice framing. Full copyrighted standards were not audited. No standard certification or legal license opinion is implied.

- [IEEE 29148 requirements-engineering overview](https://standards.ieee.org/ieee/29148/6937/).
- [ISO/IEC 25010:2023 product-quality overview](https://www.iso.org/standard/78176.html).
- [PMI PMBOK Guide overview](https://www.pmi.org/standards/pmbok).
- [OWASP Top 10 for LLM Applications 2025](https://owasp.org/www-project-top-10-for-large-language-model-applications/assets/PDF/OWASP-Top-10-for-LLMs-v2025.pdf).
- [Official MCP Python SDK](https://py.sdk.modelcontextprotocol.io/), [client transports](https://github.com/modelcontextprotocol/python-sdk/blob/main/docs/client/transports.md).
- [Microsoft Foundry Local Python v2 SDK](https://github.com/microsoft/foundry-local/blob/main/sdk_v2/python/README.md).

## Reproduction and interpretation notes

Verification used the project Python for application tests and the bundled artifact Python for PDF creation. No application dependencies were changed. Test/source snapshots, source-only checksums and package contents are preserved separately from private data. Model loading may initialize SDK cache/catalog state outside the repository; this does not change application source. OS-enforced offline execution, broad adversarial testing and clean installation remain explicit gaps.
