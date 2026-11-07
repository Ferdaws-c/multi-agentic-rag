# Quality management and acceptance gates

Ready: clear WBS and requirements, owner and different reviewer, scoped inputs outputs dependencies,
estimate deadline and safe fixtures; approved contracts and permissions; capacity confirmed. Future
work stays planned backlog until ready.

Done: artifacts exist; acceptance and required real tests pass; evidence and documentation present;
correct-branch commit and independently reviewed PR where code is changed; integration reproduced
and security verified where implementation is in scope;
designated human reviewer accepts. AI cannot mark Done or certify human acceptance.

Main merge gate: no direct code pushes; use a PR with passing checks, resolved discussions,
independent approval and M. Amer's explicit confirmation for the latest commit. Amer's own changes
require Nouman or Abdelmagied's independent approval plus his integration-readiness confirmation.
New code after approval needs fresh confirmation. See [GitHub guide](GITHUB_GUIDE.md).

Gate 1 October 25: four sourced research DOCX reports explaining the product big picture,
role proposals, alternatives/recommendations, handoffs, risks and open decisions. Each report is
submitted and reviewed on its main delivery card. No code, executable demonstration, runtime
experiment or actual product testing is required for this research milestone, as clarified by the PM.
The existing setup prototype remains optional background and is not a member's completed work.
Gate 2 November 8: real integrated source-to-question-to-local-answer with resolving citations,
independent evidence and reports. Engineering/evidence target November 1; exams remain protected.
Gate 3 November 15: meaningful agents, required document/database sources, controlled approved web
capability, real citations and independent security/manual QA; protocol claims require evidence.
Gate 4 November 22: clean install and frozen candidate, verified Must requirements, final QA/security,
reviewed source, guides, reports, final SRS DOCX/PDF, traceability, limitations and PM acceptance.

Critical/high unresolved security or correctness findings block release until PM risk treatment is
explicitly recorded; do not hide or relabel them. Conditional sprint acceptance does not turn missing
features into finished features. Record actual review and retrospective in docs/reviews/SPRINT_N.md.
