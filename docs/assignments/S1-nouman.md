# Sprint 1 research brief for Muhammad Nouman

**Research goal:** understand the whole product and make a concrete proposal for your own component.
Read [the shared product picture and example](../PROJECT_OVERVIEW.md) first, then use this brief.
Today is research and **one DOCX report only**. The component below is what you are preparing to build
in later sprints; no coding, benchmark, working demo or actual product test is required today.

Deadline: October 25, 2026, 23:59 Europe/Istanbul. Branch: `member/nouman`.
Report reviewer: Mohamad Amer Altesheh. Ferdaws verifies submission and decides scope.

## What you will be responsible for

The connector and security boundary that safely turns permitted documents, database records and approved web resources into traceable evidence.

- PDF/DOCX/TXT extraction and a read-only SQLite adapter behind a consistent connector contract
- Stable source identity, exact location/snippet and provenance metadata returned to Amer
- Actual MCP interoperability where feasible, or explicitly documented MCP-like adapters
- Host-enforced file/database/tool/network limits, validation, safe failures and web disabled by default

## Your inputs

- Explicitly selected/authorized source roots or IDs, retrieval query and limits from Amer's backend
- Approved data formats, source metadata and UI error needs coordinated with Amer and Abdelmagied
- Threat/acceptance cases from Hares and source/network decisions approved by Ferdaws

## Your outputs and who uses them

- Evidence records for Amer: source identity/type, exact snippet or row, locator and version/hash
- Safe structured errors and source states via Amer's API; proposed security cases for Hares

These are proposed contracts for the future product, not completed features. Coordinate questions
using [the API draft](../contracts/API_DRAFT.md); Amer coordinates interface agreement.

## Questions your research must answer

1. How will each required source type produce useful evidence with an exact page, paragraph, database row or public URL?
2. What common evidence schema and limits will Amer receive, and how can he request/read evidence safely?
3. Which MCP protocol features could actually be implemented, and how would an MCP-like fallback be described honestly?
4. How will the host reject escaped file paths, unsafe SQL, source instructions and unauthorized external requests?
5. Which parser/adapter approaches do you recommend over alternatives, and which offline, license or malformed-input limits remain?

Use primary sources and compare feasible alternatives for your area. Separate verified facts,
recommendations and unconfirmed assumptions. Do not research every teammate's stack in the same depth.

## Your part of the shared example

Sketch the guide passage and catalogue row 12 as two evidence records with distinct locators. Explain read-only database access and what happens if Amer requests an unapproved path or web destination.

Use the same synthetic guide/catalogue example from the product overview. It is a design walkthrough,
not an executed test or an academic requirement. Label it Proposed. Explain a failure outcome too.

## What belongs in your one report

Start with the complete product flow in your own words, then answer the five questions above.
Include these small diagrams/tables inside the same DOCX:

- One source-to-evidence diagram covering documents, SQLite and optional web
- A proposed evidence record and connector input/output/error handoff to Amer
- A compact source/library comparison and threat → proposed control → later check table

Finish with named teammate dependencies, risks/open decisions, references and your independently
checked AI use. [Report guidance](../REPORT_TEMPLATE.md) and
[compact DOCX template](../templates/RESEARCH_OVERVIEW_TEMPLATE.docx).

The report is ready for review when a teammate can identify the complete journey and point to your
component's input, processing, output, recipient and failure behavior. The reviewer checks sources,
clarity and feasible recommendations; an AI-generated explanation alone is not acceptance.

Attach or link the DOCX to [your existing main card](https://trello.com/c/ApcJgdUj). No separate report task.
Relevant WBS topics: 2.4, 4.1. Their prompts remain linked below.

- [2.4 Research MCP connectors and security boundaries](../tasks/2.4.md)
- [4.1 Propose connector interfaces and safe data flow](../tasks/4.1.md)

## Copy-ready research prompt

Help Muhammad Nouman research Multi-Agenetic RAG. Read AGENTS.md, docs/PROJECT_OVERVIEW.md,
docs/assignments/S1-nouman.md and the linked WBS topics. My future component is: The connector and security boundary that safely turns permitted documents, database records and approved web resources into traceable evidence.
Keep the full product journey visible, but focus deep research on my responsibility.
Answer these questions with verified primary sources: How will each required source type produce useful evidence with an exact page, paragraph, database row or public URL?; What common evidence schema and limits will Amer receive, and how can he request/read evidence safely?; Which MCP protocol features could actually be implemented, and how would an MCP-like fallback be described honestly?; How will the host reject escaped file paths, unsafe SQL, source instructions and unauthorized external requests?; Which parser/adapter approaches do you recommend over alternatives, and which offline, license or malformed-input limits remain?
Show my inputs, processing, outputs, named teammate handoffs and a failure path for the common
guide-and-reading-catalogue example. Include: One source-to-evidence diagram covering documents, SQLite and optional web; A proposed evidence record and connector input/output/error handoff to Amer; A compact source/library comparison and threat → proposed control → later check table.
Prepare content for one readable DOCX that I can explain in my own words. Distinguish proposals,
facts and assumptions, explain alternatives and open questions, and record AI use/source checks.
Do not implement code, run product tests or invent benchmarks, user interviews, completed reports
or approvals. No private data upload is authorized. I submit on my existing card by October 25,
23:59 Istanbul. Main code merges require Amer's latest-commit confirmation plus independent review.

Sprint 2 engineering/report drafts target November 1; official delivery November 8.
Protect examinations November 2–8. Mandatory Sprint 3 starts November 9.
