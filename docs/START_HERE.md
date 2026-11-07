# Start here

## Who handles what

- **Amer:** technical integration — RAG architecture, backend coordination, code review and integration.
- **Abdelmagied:** the application — interface, user experience and frontend/backend interaction.
- **Hares:** independent QA — acceptance checks, manual testing and defect verification.
- **Nouman:** connectors and security — document/database/web integration, MCP and safe data access.
- **Ferdaws:** project management — planning, coordination, priorities and final approval.

## Current focus

**7 November update:** Windows + Python 3.12 is our primary platform. Use the
[Windows setup guide](WINDOWS_SETUP.md), `start.ps1` and the
[actual Windows evidence](evidence/windows/README.md). An integrated MVP exists;
the research instructions below describe the historical Sprint 1 milestone.
Use the current [English professor report guidance](REPORT_TEMPLATE.md) for future reports.
The [Windows candidate PR](https://github.com/Ferdaws-c/multi-agentic-rag/pull/2) needs Amer's
latest-commit review and Ferdaws's approval. Native-model quality gaps remain open even with green CI.

### Historical Sprint 1 focus

**Read first:** [What we are building together](PROJECT_OVERVIEW.md). It shows the complete user
journey, the component owners and one shared question that all four research reports will explain.
Your linked brief below specifies what you will build later, its inputs/outputs, teammate handoffs,
research questions and the concrete diagrams/examples to include in your one report today.

**Today's focus: research and one DOCX report each, so everyone understands the big picture.**
The Sprint 1 report deadline remains Sunday October 25, 2026, 23:59 Europe/Istanbul.
No coding, working interface, connector spike, runtime experiment or manual product test is required.
The seeded retrieval prototype is optional background. Product implementation starts in Sprint 2.

| Member | Focus | First assignment |
|---|---|---|
| Mohamad Amer Altesheh | Overall RAG architecture and local stack options | [Sprint 1](assignments/S1-amer.md) |
| Abdelmagied Farhouda | User journey and interface options | [Sprint 1](assignments/S1-abdelmagied.md) |
| Hares Aslami | User problem and proposed acceptance/QA approach | [Sprint 1](assignments/S1-hares.md) |
| Muhammad Nouman | Connectors MCP and security | [Sprint 1](assignments/S1-nouman.md) |
| Ferdaws Qaem | Scope risks evidence and approval | [Gate 1](tasks/1.1.md) |

Open your current Trello delivery card, follow its short checklist and linked specific AI prompts,
work on your member branch, request the named independent reviewer and link your report privately.
AI text is not evidence of completed implementation or human testing.

**GitHub rule:** push code only to your member branch. Open a PR into `main` and wait for
M. Amer (`mhdamer06`) to confirm the latest commit before it is merged. Amer's own work also needs
independent approval. Follow the [short GitHub guide](GITHUB_GUIDE.md).

Board: Start here, This sprint, Doing, Review, Done, Later. Keep at most one delivery card Doing per
developer. Blocked work stays in its column with a red Blocked label and one-line blocker/next action.
Future delivery cards remain in Later; activate one sprint at a time. Each main card includes its
individual report checklist and acceptance. Attach or link the DOCX there; no separate report task.

Keep the report readable: explain the product flow, your area, options and recommendation,
connections to teammates, risks/open questions and verified sources. Use the compact
[research overview template](templates/RESEARCH_OVERVIEW_TEMPLATE.docx). Share all four reports
with the whole team. Additional code, tests and separate findings files are not required today.

[Roadmap](ROADMAP.md) | [WBS dictionary](WBS.md) | [Requirements](REQUIREMENTS.md) |
[Research](research/RESEARCH_BASELINE.md) | [Risk register](RISK_REGISTER.md) |
[Report instructions](REPORT_TEMPLATE.md) | [Initial SRS](srs/SRS_DRAFT.md)

The PM holds the academic roster and four named Sprint 1 report templates locally. Repository
templates use identity placeholders. Reports must be completed by each member, not invented by setup.

[Setup PR awaiting human review](https://github.com/Ferdaws-c/multi-agentic-rag/pull/1) |
[Verified setup status and limitations](SETUP_STATUS.md). The foundations are proposed until accepted.
