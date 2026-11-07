# Change history

## Space workflow and GPU fixes - November 7 2026 (review candidate)

Fixed persistent conversation/document dialogs, rename forms and escaped HTML rendering.
Validated uploads before runtime setup, reset successful upload selections and reused unchanged
same-identity embeddings. Sources open in a separate local text reader with explicit downloads;
web evidence is displayed last without changing citation IDs or saved retrieval order.
Added explicit workspace compaction and confirmed cached-model removal controls.

Windows now defaults to auto device selection. Both process PATH and AddDllDirectory expose
existing CUDA/cuDNN dependencies; strict GPU mode never silently uses CPU. Actual RTX 3050
embedding/chat inference and the complete seven-case native evaluation passed. Browser DOCX
upload/indexing and rename controls were verified on synthetic data. See
[scope, evidence and handoff](SPACE_WORKFLOW_FIXES.md). Human review/acceptance remain pending.

## Windows embedding provider fix - November 7 2026 (candidate PR #3)

Corrected automatic model selection so unregistered CUDA cannot remain the active embedding
variant. A compatible registered accelerator is preferred; otherwise the same alias uses CPU.
Added safe setup errors and a bounded CPU retry for accelerated load failures. Dependencies remain
the standard SDK 2.2.1; no WinML co-installation or model-alias substitution.

Added exact embedding identity/dimension metadata, safe full migration of legacy/different-model
indices, transactional publication and a competing-writer guard. Sources and previous rows remain
intact on rebuild failure. Semantic reads validate one SQLite snapshot; MCP retains identity through
its adapter and discloses keyword fallback. Native Windows component/upload-handler and selected
agent checks passed. Browser file-picker completion and independent human acceptance remain open.
See [design and recovery](WINDOWS_EMBEDDING_FIX.md) and [evidence](evidence/windows-embedding-fix/README.md).

## Concrete research briefs October 24 2026

Added a shared product journey, owner diagram and synthetic two-source example. Each Sprint 1
brief now states its future component, inputs, outputs, named handoffs, five research questions
and specific diagrams/tables to include in the same report. Updated the seven WBS prompts and
canonical plan so role research supports a common picture of the actual intended product.

## GitHub review guide October 24 2026

Added a practical branch/push/PR guide. Code goes to member branches; main merges require
M. Amer's confirmation for the latest commit, independent review and passing checks. Amer's own
changes retain independent peer approval. Updated contributor/AI instructions and the PR checklist.

## PM research and report clarification October 24 2026

Merged reporting into all 16 member/sprint deliveries and retired the 16 standalone report tasks.
Sprint 1 now requires only research and one DOCX per member for the common project picture.
Updated its task prompts, acceptance, governance and report guidance; implementation and actual
manual product testing begin in later sprints. Four official deadlines and exam protection are unchanged.

## Foundations proposal October 24 2026

Prepared proposed charter architecture WBS requirements roadmap governance and individual assignments.
Seeded a dependency-free lexical TXT passage-retrieval slice with deterministic checks.
Actual command results and external setup state are recorded in SETUP_STATUS.md.
Full multi-agent RAG generation adapters and human acceptance remain assigned future work.
