# Stakeholders responsibilities and RACI

Trello account identities remain unconfirmed; named ownership does not imply account membership. GitHub identity differs from invitation acceptance, which must be verified.

| Member | Role | Confirmed GitHub | Branch |
|---|---|---|---|
| Ferdaws Qaem | Project Manager | Ferdaws-c | codex/project-foundations |
| Mohamad Amer Altesheh | Technical Lead and RAG Integration | mhdamer06 | member/amer |
| Abdelmagied Farhouda | Application Engineering and UX | abodyhf | member/abdelmagied |
| Hares Aslami | Independent QA and Acceptance | Haris-asl | member/hares |
| Muhammad Nouman | MCP Data Integration and Security | MNoman23 | member/nouman |

| Activity | Ferdaws | Amer | Abdelmagied | Hares | Nouman |
|---|---|---|---|---|---|
| Scope schedule risk change and final acceptance | A/R | C | C | C | C |
| Architecture and RAG integration | A | R | C/reviewer | C | C/reviewer |
| Latest-commit readiness confirmation before every main merge | C/scope | A/R | C/independent review of Amer | C/QA | C/independent review of Amer |
| Frontend and UX | A | C/reviewer | R | C | C |
| Data and security implementation | A | C/reviewer | C | C | R |
| Independent manual QA | A | C | C | R | C/reviewer |
| Security evidence | A | C/reviewer | C/reviewer | C/manual | R |
| Individual reports | A/submission | R/own | R/own | R/own | R/own |
| Release packaging | A | R | C | C/QA | C/security |
| Academic submission | A/R | C | C | C | C |

A accountable, R responsible, C consulted. Exact independent reviewer is in each leaf task.
Ferdaws owns governance and approval, never coding. Instructor/university are stakeholders;
exact names and academic format are pending confirmation. Target users provide feedback with consent.

No direct code push to main. All main changes use PRs and require Amer's explicit latest-commit
confirmation. His own changes require Nouman or Abdelmagied's independent approval as well.
See [GitHub guide](GITHUB_GUIDE.md). PM scope/release approval remains with Ferdaws.
