# Space workflow fixes - review handoff

Candidate branch: `codex/fix-space-workflows`, based on main `145470c`.
WBS: 4.2/4.3 core and ingestion, 4.4/4.8 interface and sources, 4.5 integration,
5.2/5.3/5.4 verification/security and 7.1/7.2 handoff. Related requirements include
FR-001 document ingestion, FR-002 read-only SQLite, FR-003 controlled web and FR-004 cited answers.
The PM requested these repairs; Ferdaws has no programming assignment.

| PM issue | Result |
| --- | --- |
| Document upload | Validate size/type/name before runtime setup; preserve originals and old index on failure; reset successful selection; browser DOCX indexed successfully. |
| HTML and conversation rename/delete | Trusted escaped UI uses native HTML rendering. Persistent dialogs and forms survive reruns; rename/delete isolated tests preserve unrelated chats and documents. |
| Library rename | Accept base or full filename, preserve extension, reject collisions/reserved names, support Windows case changes and roll back an index failure. |
| GPU | Default auto selection; strict gpu mode; native dependency search paths fixed. Actual GPU embedding and chat inference passed on the Windows laptop. |
| Storage | Show workspace usage; explicit SQLite compaction and confirmed cached-model removal. No automatic source or model deletion. |
| Web documents at end | Web evidence displays last in Sources. Retrieval rank, evidence IDs and saved web pages remain intact. |
| Repeated source download | Open a separate local extracted-text reader; original download starts only on explicit click. No model startup or web refresh to inspect it. |
| Future UI | Repaired controls and compact conversation menus. A complete visual redesign is deferred, as the PM described it as eventual. |
| Optimization | Reuse unchanged same-model embeddings; cache bounded UI status hashes; defer downloads and avoid EP registration merely to inspect cached models. |

## Root causes and boundaries

Dialog open buttons are transient. Calling dialogs only inside those buttons lost rename
submissions after full Streamlit reruns. A durable dialog request and stable per-item forms now
route every interaction. Markdown also interpreted some indented trusted HTML as literal code;
native HTML rendering fixes this while message Markdown and escaping remain intact.

The launcher previously forced CPU. CUDA registration also failed because Windows could not
find existing CUDA/cuDNN dependencies through both native loading mechanisms. Retaining DLL
directory handles alone registered the provider but inference still failed at `cudnnCreate`.
Adding the same trusted directories to process PATH fixed actual inference. No SDK variant,
driver, system PATH or security setting was changed. The standard SDK remains pinned at 2.2.1.
See [Windows setup](WINDOWS_SETUP.md) and the original [embedding identity fix](WINDOWS_EMBEDDING_FIX.md).

Exact embedding variant/dimension checks and transactional rebuilding remain enforced. A GPU
switch can require rebuilding derived vectors; original documents remain intact. Unsupported
hardware gets a clear setup error in strict GPU mode; auto can fall back within the same alias.

## Verification and review

See [raw records and check table](evidence/space-workflow-fixes/README.md). Scripted CI and
actual downloaded-model checks are reported separately. All verification data is synthetic;
the user's working library, database and conversations were not used. The seven-case native
GPU pass is a small known-fact evaluation, not a general model-quality guarantee. Earlier
CPU failures remain in historical evidence; their records were not rewritten.

Changes are isolated in a separate Git worktree because the shared clone was switched/reset
by another process during the task. No fixes were committed or pushed directly to main.
The source reader displays extracted text, not a pixel-identical PDF/DOCX rendering. Existing
saved citations retain historical filenames after a library rename; their stored passages
remain readable, and the original is accessible under its new Library name.

Cached-model deletion is verified with mocked SDK calls, not by removing the user's real
downloads. SQLite compaction is tested against disposable real databases. Models remain
large downloads; these controls do not make their weights smaller.

Next owners: Amer reviews integration/runtime changes; Nouman reviews boundaries, model
removal and file rollback; Abdelmagied reviews UI; Hares repeats uploads, rename/delete,
separate-source viewing and a cited GPU answer on the reviewed commit. Ferdaws approves
scope/release after evidence and review. Human acceptance and merge are pending.
