# ADR 0001 Proposed local modular architecture

Status Proposed. Owner Amer; independent reviewer Nouman; PM decision pending.
Context: four developers, four sprints, protected exams, multi-source and multi-agent requirements.
Propose local Python API one local UI runtime/model adapter embedded vectors read-only SQLite and
stdio MCP where feasible. Select exact components after research and reference-hardware experiment.
Alternatives: lightweight Python UI reduces tooling but may limit polish; React/Vite adds flexible UX
but packaging/tests; desktop packaging adds platform effort. Explicit state routing is a framework
fallback. LlamaIndex/Haystack replace components only if justified; do not combine all frameworks.
No paid budget or cloud processing authorized. Measure RAM disk VRAM latency and model terms.
Risks: hardware support dependency drift citation support and host/tool boundaries.
Integration: typed versioned source/evidence/answer/error schema and negative contract tests.
Security: host enforces root read-only network and tools; model output cannot grant access.
Verify clean install offline demo frozen QA negative boundaries and independent peer review.
