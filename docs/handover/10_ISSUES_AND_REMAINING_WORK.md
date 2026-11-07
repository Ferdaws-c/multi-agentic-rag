# 10 Known issues, technical debt and remaining work


## 10.1 Priorities and confidence

P0 blocks safe operation or essential delivery; P1 is a critical requirement/serious defect or baseline gate; P2 is an important improvement; P3 is optional enhancement unless the PM makes it a requirement. No proven exploitable P0 flaw was established by these safe checks. Disk exhaustion blocked evaluation persistence and may recur; it is not evidence that every normal workflow fails.

Estimates are provisional person-days for one developer familiar with the project, excluding review queues, model downloads and unavailable hardware. They are recommendations, not an approved schedule or commitments. No application fixes were made.

| Issue ID | Problem | Severity | Affected component | Suggested action | Dependencies | Estimated effort |
| --- | --- | --- | --- | --- | --- | --- |
| I-01 | Current baseline is dirty; important agent/MCP files untracked; concurrent edits observed | P1 | Configuration management | Review snapshot, commit approved changes and tag accepted baseline | PM/code reviewer | 0.5-1 day, uncertain |
| I-02 | Native document harness rejects legitimate scoped_document path | P1 | agentic_evaluation.py | Align assertion with intended behavior; keep separate hybrid semantic test | Approved retrieval contract | 0.5-1 day, uncertain |
| I-03 | Combined native case has no preserved result after ENOSPC | P1 | Runtime/evaluation | Provide safe disk/memory headroom; rerun and retain full outcome | Storage, runtime diagnostics | 0.5-2 days, uncertain |
| I-04 | Requirements and acceptance not stakeholder-approved | P1 | SRS/project management | Review scope, assign IDs/owners, approve acceptance and quality targets | PM/teacher/reviewers | 1-2 days, uncertain |
| I-05 | Untrusted parsing lacks process/resource isolation | P1 if accepting untrusted files; otherwise P2 | Ingestion | Add bounded parser workers and safe resource tests | Threat model/requirements | 2-4 days, uncertain |
| I-06 | No project license / complete dependency-model notice review | P1 before public distribution | Packaging/provenance | Confirm ownership and license; inventory model variants and notices | Project owner/legal decision | 1-2 days plus external review |
| I-07 | Direct model clients emit deprecation; duplicate native class warnings | P1/P2 | Foundry integration | Investigate supported package set; complete session API migration | SDK compatibility review | 2-4 days, uncertain |
| I-08 | No clean-machine or network-blocked acceptance run | P2 | Operations | Replay lock/model setup on clean Mac; verify cached offline workflow | Installer access, cache manifest | 1-2 days, uncertain |
| I-09 | Plaintext storage and no retention/backup/auth policy | P2 locally; P1 before shared deployment | Persistence/UI | Approve single-user boundary, retention and backup; design auth if shared | Operating scope/privacy decisions | 1-3 days, scope-dependent |
| I-10 | Prompt-injection and same-model verifier residual risks | P2 | Roles/writer | Build multilingual adversarial reviewer corpus and independent checks | Quality/security plan | 2-4 days, uncertain |
| I-11 | Markdown renderer egress policy unverified | P2 | Chat UI | Canary-test remote image/link rendering and define allowlist/sanitization | Security threat model | 0.5-1.5 days, uncertain |
| I-12 | Provenance exists without per-claim citations | P2 | Writer/source display | Add source-to-claim mapping and completeness acceptance checks | Approved citation requirement | 2-3 days, uncertain |
| I-13 | No automated CI, coverage gate or vulnerability scan | P2 | Quality/release | Add reproducible CI, package advisory review and artifact checks | Repository hosting and policy | 1-3 days, uncertain |
| I-14 | Legacy reports contain stale production/offline/platform claims | P2 | Documentation | Approve canonical current docs and archive/correct stale narrative | PM review | 0.5-1 day, uncertain |
| I-15 | Full scans, shared model lock and large coordinator/UI functions | P2 | Performance/maintainability | Measure corpus/latency and complexity before changing architecture | Performance targets/corpus | 1-3 days investigation; implementation TBD |
| I-16 | General web search, OCR, non-SQLite adapters, arbitrary MCP providers absent | P3 unless approved essential scope | Optional integrations | Decide necessity, then design independent work packages | PM scope and security approval | TBD; not a reliable estimate yet |

## 10.2 Proposed development sequence

1. Establish the reviewed working baseline and acceptance scope; preserve this snapshot and current raw results.
2. Resolve disk/runtime conditions and the evaluation contract, then collect complete native document, database, web, combined, unsupported and multilingual results against that exact version.
3. Close the distribution/privacy/security gates appropriate to the approved local-only scope.
4. Independently reproduce setup and offline operation; correct stale project reports and finalize the SRS.
5. Add CI and broader quality measures, then prioritize performance or integration expansion from evidence.

These phases can become WBS work packages and sprint cards after PM review. No Trello board was inspected or modified, no responsibilities were assigned to named developers and no historical project plan was invented.

## 10.3 Acceptance gates before a release claim

The PM should require a reviewed commit matching the manifest, accepted SRS and traceability, a successful clean-machine setup, complete real-model evidence with known failures explained, security findings accepted or mitigated, license/notice approval and independent reviewer sign-off. A successful launch, a high regression count or an attractive UI alone is insufficient.
