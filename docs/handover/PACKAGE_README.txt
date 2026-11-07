MULTI-AGENETIC RAG / SPACE - TECHNICAL HANDOVER
Audit date: 25 October 2026

Start with Multi_Agenetic_RAG_Technical_Handover.pdf (44 pages).
source/ contains 67 preserved application, test, configuration, documentation
and synthetic sample files. It includes uncommitted/untracked working changes
that do not exist at the recorded Git HEAD.
handover/ contains the 12 Markdown reports, index, evidence register, file
manifest, diagrams, raw evidence and limited report/startup tooling.

Source Git HEAD: 170920a0483a740800071daca72c9f6aa5f477ed
The working snapshot is identified by handover/evidence/review-snapshot.json
and handover/evidence/source-checksums.sha256. Verify files in source/ from
that directory using shasum -a 256 -c ../handover/evidence/source-checksums.sha256.
PACKAGE_MANIFEST.sha256 covers all packaged payload files except itself.
The separate outer checksums.sha256 identifies this archive and the PDF.

Final snapshot regression result: 357 passing tests in 19.452 seconds.
Earlier checkout checks: 357 regressions and 14 sample extractive passes.
Native checks: correct warranty answer with failed retrieval-mode assertion;
correct filtered SQL count; combined-source result blocked by disk exhaustion.
Native artifacts carry earlier implementation hashes and are not a complete
native evaluation of the later snapshot. No universal accuracy is claimed.

Install/run guidance is section 08. The source is not an offline installer:
create a compatible Python environment and acquire licensed model artifacts.
No weights, virtual environment, private databases, connected data, raw Git
objects, credentials or unrelated caches/images are included. Historical
private document content is not redistributed. A commit log is included.
Project/model license approval and independent acceptance remain open.

To rebuild the report, place handover/ at source/docs/handover, review tooling
paths/font requirements, and generate source/output/pdf. Application operation
does not require the report-authoring tooling.

These reports document observed implementation and do not constitute independent
software approval. Acceptance requires the PM and designated reviewers.
