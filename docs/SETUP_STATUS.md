# Project setup status

Prepared October 24, 2026. Scope/stack choices remain proposed; human acceptance is pending.

**GitHub review policy:** code is pushed only to member branches. Every main merge uses a PR and
requires M. Amer (mhdamer06)'s explicit confirmation for the latest commit, passing checks and
independent review. Amer's own work also requires Nouman or Abdelmagied's independent approval.
The [GitHub guide](GITHUB_GUIDE.md), contributor/AI rules and PR checklist record this mandatory
workflow. The current technical enforcement limitation below still applies.

**Current PM amendment:** reporting is included in each main delivery task and its acceptance.
The 16 standalone report tasks/cards are retired. There are now 25 WBS packages, 16 member/sprint
delivery cards and four PM gate cards plus the start guide. This sprint has four active research
cards; Later has 12 future delivery cards. Each developer submits one DOCX on their main card.

Today's research milestone is for shared understanding of the product big picture, role proposals,
options/recommendations, handoffs, risks and questions. No implementation, runnable shell/spike,
benchmark or manual product test is required. This overrides the earlier Sprint 1 executable gate.
Implementation and actual independent product QA remain required from Sprint 2. Dates are unchanged.
Use the compact [research overview template](templates/RESEARCH_OVERVIEW_TEMPLATE.docx); earlier
long named templates remain available privately but are superseded for this research milestone.

The [shared product picture](PROJECT_OVERVIEW.md) now defines one end-to-end user journey, a
component-owner diagram and one synthetic guide/catalogue example used by all reports. Each of
the four Sprint 1 briefs specifies the future component, inputs/outputs, named handoffs, five
research questions and concrete diagram/table/example artifacts inside the existing one DOCX.
Seven WBS prompts and the canonical plan reference these briefs. The existing cards/checklists
were clarified rather than adding tasks. Proposals remain unimplemented; dates and scope are unchanged.

Read-back after the amendment confirmed 21 open cards: Start here 5, This sprint 4, Later 12,
and Doing/Review/Done empty. All 16 main delivery descriptions include report submission and
acceptance. No standalone report card remains open. The former 16 report cards are archived,
with a redirect to their main task so any historical activity remains recoverable. All 17 checklist
items on the four research cards were rewritten for research/report review, removing execution
requirements. The compact DOCX template rendered as one clean page and was visually inspected.

The dedicated Trello board is private and uses six lists: Start here, This sprint, Doing,
Review, Done and Later. Related WBS packages share concise delivery cards. Every report is included in its main card;
four PM review cards record the official sprint milestones. Detailed instructions and copy-ready
prompts are linked from the cards to this foundations branch. Exact mappings are in planning/trello-links.json.

The repository was restored to private visibility as required. The GitHub connector currently returns
404 for the private repository; authenticated Git and the signed-in browser provide the setup route.
This is not a claim that the connector has private-repository access.

A main branch protection configuration was saved with PR review, one approval, stale-review dismissal,
latest-push approval, conversation resolution and no administrator bypass. GitHub explicitly states
these rules are NOT ENFORCED on this private repository under the current plan. No upgrade was
purchased. Independent review and checks therefore remain manual team rules until the plan permits
technical enforcement. The saved rule now also selects Foundations checks and requires an up-to-date
branch. GitHub confirmed that the settings were saved; this does not remove the enforcement limitation.

The setup uses codex/project-foundations for [PR #1](https://github.com/Ferdaws-c/multi-agentic-rag/pull/1).
It is open and unmerged; main stays at the initial README commit. Member branches inherit the proposed
foundations so contributors can begin reviewing and studying them.

GitHub invitations for abodyhf, Haris-asl, mhdamer06 and MNoman23 were rechecked and all four remain
pending. The reviewer picker has no available reviewers yet; request reviews after invitations are
accepted. Trello developer membership/account assignment is pending
confirmed profiles; the PM said these will be supplied later. Cards explicitly name the owner and
reviewer without inventing Trello accounts.

Private academic copies are in the ignored private-academic directory: official roster, four blank
named research templates and full initial SRS DOCX/PDF. Repository copies contain no student IDs.
Confidential personal management observations are excluded from repository and Trello content.

Immediate human decisions: confirm primary use case/scope and architecture after research, provide
reference hardware/capacity, confirm academic institution/course/template and approve public-web domains.
No private-document online processing has been approved. Full product implementation, reports,
manual QA, final release and academic submission are future team deliveries, not completed setup.

## Initial publication audit before the PM amendment

The counts below record the initial setup, before reporting was merged and the research scope clarified.
The current counts and scope are stated above; the historical prototype evidence is not a team task.

- Repository: https://github.com/Ferdaws-c/multi-agentic-rag (private, confirmed in Settings).
- Trello: https://trello.com/b/GAIEsUmr/multi-agenetic-rag (private, confirmed in the board UI).
- Initial foundation commit: 353e7f362d7b9f954a461f1e89351c78b5d28d8e, published on
  codex/project-foundations and all four member branches. Follow-up status corrections are in PR #1.
- Verified remote branches: main, codex/project-foundations, member/amer, member/abdelmagied,
  member/hares and member/nouman. No force push or merge into main was performed.
- Main remains 39046dbfaf55653fe9d925d7a6520b08bed1907e pending human review.
- GitHub displayed two successful CI / Foundations checks on the initial foundation commit:
  [pull-request run](https://github.com/Ferdaws-c/multi-agentic-rag/actions/runs/40096712310) and
  [push run](https://github.com/Ferdaws-c/multi-agentic-rag/actions/runs/40096622511).
  Each completed in seven seconds. Subsequent runs are visible in the PR checks.
- Trello read-back: 37 cards, 36 correct due dates, 72 sprint/report/priority label attachments,
  16 delivery checklists and 61 unchecked items. All 16 checklists were individually read back.
  No card is marked complete and no human acceptance or submitted report was fabricated.
- Active work: four delivery cards and four research-report cards in This sprint. Later contains
  24 future cards; Start here contains the guide and four milestone gates. Doing, Review and Done
  start empty. Every one of the 41 WBS packages maps to a real card.
- Canonical planning audit: 41 work packages, 17 requirements, 16 individual reports, independent
  owners/reviewers, acyclic dependencies and the protected examination schedule passed.
- Privacy/local-link audit: all 119 tracked candidates scanned, no academic identifiers or
  confidential management observations in repository content, and no missing relative Markdown links.
  All Trello titles/descriptions were scanned with the same privacy exclusions and passed.
- Document QA: seven DOCX documents rendered to 29 pages. All distinct rendered page images were
  inspected at original resolution; identical images were checked by hash. Both SRS PDFs contain
  seven pages. The final requirement wording was regenerated and changed pages were reinspected.
- The local academic ZIP contains four named blank research templates, the full SRS DOCX/PDF and
  the private roster. Those files are ignored by Git and were not uploaded to GitHub or Trello.

## Immediate handoff

WBS 1.1 / 3.1 setup is available for review. Each developer researches their area and submits one
readable DOCX on their main card by October 25, 23:59 Europe/Istanbul. The whole team reads the four
reports; independent reviewers check sources, clarity, feasibility, handoffs and risks. No member
is required to code, demonstrate the prototype or execute manual product tests for this milestone.
Ferdaws accepts or rejects scope/stack recommendations and the research gate. Amer and Nouman
independently review the setup's proposed technical boundaries when the setup PR is reviewed.
The initial TXT retrieval slice has no answer generation; semantic RAG, agents, full connectors,
interface, release and final academic submission remain future work. Hardware/model feasibility,
the short research window and the unenforced GitHub rule are the immediate risks.
