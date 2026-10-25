# 05 Requirements and standards gap analysis


## 5.1 Evaluation basis

The attached master prompt defines expected project objectives; it is not proof those objectives were approved historically or implemented. `docs/TEACHER_REQUIREMENTS.md` records a local interpretation of the teacher's request. No signed original SRS was found. The matrix assesses bounded current behavior and identifies the gap to broader project intent.

**Status convention:** Complete = implemented and verified within the stated test scope; Partial = a useful implementation exists but coverage or intended scope is incomplete; Missing = not found in the inspected project; Unverified = evidence is insufficient. Complete never means universal correctness. Facts, retrospective assessments, and recommendations are explicitly separated.

| ID | Requirement | Status | Code evidence | Test evidence | Gap | Recommendation |
| --- | --- | --- | --- | --- | --- | --- |
| R-01 | Real-world problem | Partial | README.md; app.py:652-856 | UI and sample tests | No stakeholder validation | Approve users/problem and success criteria |
| R-02 | Multiple purposeful agents | Complete | agent_roles.py:636-731; research_workflow.py:383-677 | test_agent_roles.py; test_agentic_workflow.py | Same model, central coordinator | Evaluate wider native scenarios |
| R-03 | Retrieval-Augmented Generation | Complete | rag_core.py:339-406; rag_core.py:676-843 | test_rag_core.py; native evidence | No general accuracy guarantee | Add reviewer-owned corpus |
| R-04 | Multiple documents/formats | Complete | ingest.py:27; ingest.py:59-178 | test_ingest.py; test_chat_uploads.py | Text extraction limits; OCR absent | Declare supported layouts |
| R-05 | Structured database integration | Complete | source_connections.py:104-337 | test_database_aggregate.py; test_connections.py | SQLite copies only | Approve SQLite scope |
| R-06 | Controlled internet retrieval | Partial | web_sources.py:18-161 | test_connections.py; safe-runtime-checks.json | Saved explicit pages, no general search | Clarify intended internet scope |
| R-07 | MCP integration | Complete | space_mcp.py:161-367 | test_research.py; test_mcp_semantic.py | No arbitrary provider manager | Document host trust and access |
| R-08 | Local-first execution | Partial | sdk_utils.py:68-137; start.command:1-5 | Native smoke; offline fixtures | No network-disabled end-to-end run | Test cached operation with network blocked |
| R-09 | Source citations/provenance | Partial | rag_core.py:676-843; app.py:365-415 | test_evidence_provenance.py | No claim-level citation mapping | Add mapping/coverage acceptance checks |
| R-10 | Secure data handling | Partial | source_connections.py:144-218; web_sources.py:18-58 | SQL/SSRF/path regressions | Plaintext storage, no independent threat review | Resolve security findings |
| R-11 | Functional user interface | Complete | app.py:449-856 | test_app.py: AppTest integration | No new manual accessibility review | Have reviewer execute workflows |
| R-12 | Reliable error handling | Partial | ingest.py:501-555; research_workflow.py:666-791 | Rollback, connector and failure regressions | Some settings failures swallowed; soft time budget | Define diagnostic and failure contracts |
| R-13 | Testing | Partial | tests/; agentic_evaluation.py:271-361 | 357 regressions; 14 sample checks | No CI/coverage policy; small live set | Fix harness mismatch and expand native checks |
| R-14 | Technical documentation | Partial | README.md; LOCAL_SETUP.md; docs/handover/ | Handover validation | Legacy reports contradict current source | Approve one current document set |
| R-15 | Maintainability | Partial | Module boundaries; tests/ | Regression suite | Large UI/coordinator functions; bespoke guards | Review complexity with measured priorities |
| R-16 | Independent review evidence | Partial | evidence/ and this report | Commands, hashes and raw results | Same assistant inspected and authored; PM not signed | Run separate review and record acceptance |

## 5.2 Standards-related practice assessment

**ISO/IEC/IEEE 29148:** Requirements should be defined and managed as lifecycle information, with traceable verification and acceptance. This report's SRS is an initial retrospective draft with IDs, constraints and acceptance criteria; no stakeholder approval, historical baseline or change-control record is implied. Current gaps are the absence of approved requirements, owners, priority/approval state and accepted measurable quality targets. The assessment uses the official public description, not a clause-by-clause normative certification [IEEE 29148 overview](https://standards.ieee.org/ieee/29148/6937/).

**ISO/IEC 25010:2023:** This is a product quality model, useful for framing quality evaluation. Current observations are functional integration with tests, some failure isolation, and local operating constraints. There are no accepted measures for performance efficiency, interaction capability/accessibility, reliability/recovery, security, compatibility, maintainability, flexibility or safety. Passing the regression suite does not establish all these qualities. A nine-characteristic quality model does not itself supply this project's acceptance thresholds [ISO 25010 overview](https://www.iso.org/standard/78176.html).

**OWASP application/LLM practices:** The implementation has SQL allowlisting, URL/DNS restrictions, bounded tools and prompts that mark evidence untrusted. Threat-model coverage, malicious-document resilience, renderer egress and same-model verification remain incomplete. Prompt wording and RAG do not eliminate injection. Review tool permissions and source trust independently [OWASP LLM risks](https://owasp.org/www-project-top-10-for-large-language-model-applications/assets/PDF/OWASP-Top-10-for-LLMs-v2025.pdf).

**Lifecycle, review and configuration management:** Git contains 91 commits and prior reports, but the current major additions are untracked and nine tracked files are modified. No CI/CD workflow, review approval records, release tag for the working state or project-level license was found in the inspected files. A lock file exists without package hashes and immutable model identities. Independent reproduction and release control are therefore incomplete.

## 5.3 PMBOK management artifact assessment

PMBOK is a project-management reference, not a coding standard. The Eighth Edition is identified by PMI as a project-management guide; this audit does not infer compliance from code [PMI PMBOK overview](https://www.pmi.org/standards/pmbok).

| Artifact | Evidence in inspected repository | Assessment |
|---|---|---|
| Project scope and stakeholder acceptance | README and teacher-requirements interpretation | Partial; no signed baseline |
| WBS / work packages | No WBS file identified | Missing locally |
| Schedule / sprint plan / Trello export | No authoritative artifact inspected | Missing locally; external board Unverified |
| Risk register | This handover records new risks; no historical register found | Missing historical evidence |
| Decision records | Code and narrative docs; no approved ADR history | Partial retrospective evidence |
| Responsibilities / assignments | PM named in supplied prompt; no approved responsibility matrix | Partial; developer allocation Unverified |
| Quality and acceptance plan | Tests exist; no signed quality gate or reviewer approval | Partial |
| Change and configuration baseline | Git history plus dirty working tree | Partial |

No historical WBS, risk register or Trello changes were invented or posted. Section 10 is a proposed work list for PM approval, not a replacement historical record.
