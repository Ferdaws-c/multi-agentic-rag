# Sprint 1 research brief for Abdelmagied Farhouda

**Research goal:** understand the whole product and make a concrete proposal for your own component.
Read [the shared product picture and example](../PROJECT_OVERVIEW.md) first, then use this brief.
Today is research and **one DOCX report only**. The component below is what you are preparing to build
in later sprints; no coding, benchmark, working demo or actual product test is required today.

Deadline: October 25, 2026, 23:59 Europe/Istanbul. Branch: `member/abdelmagied`.
Report reviewer: Mohamad Amer Altesheh. Ferdaws verifies submission and decides scope.

## What you will be responsible for

The application users open to manage sources, ask questions, read answers and inspect citations.

- Source selection/status controls and question/answer interaction
- Readable citations and evidence details that link to the original location
- Loading, cancellation, no-evidence, denied-source and recovery experiences
- Local/offline settings with optional web clearly disabled by default; integration with Amer's real API

## Your inputs

- Source IDs, indexing states, answer/status/citations and safe errors from Amer's API
- Supported formats, limits and permission behavior agreed with Nouman through the shared API
- User stories, usability expectations and accessibility checks from Hares

## Your outputs and who uses them

- Question text, selected source IDs, cancellation and explicit web choice sent to Amer's API
- A usable display of answers, source locations and recoverable errors for the user and Hares' later tests

These are proposed contracts for the future product, not completed features. Coordinate questions
using [the API draft](../contracts/API_DRAFT.md); Amer coordinates interface agreement.

## Questions your research must answer

1. What does the user see from first launch to choosing sources, asking a question and checking its evidence?
2. Which local interface approach is feasible, and why is it preferable to at least one alternative?
3. Which fields/statuses do you need from Amer to render sources, answers and citation details?
4. What does the screen show while processing, when evidence is absent, or when a source is denied or a model is unavailable?
5. How will keyboard use, source removal, offline mode and explicit web opt-in remain understandable?

Use primary sources and compare feasible alternatives for your area. Separate verified facts,
recommendations and unconfirmed assumptions. Do not research every teammate's stack in the same depth.

## Your part of the shared example

Sketch selection of the guide and reading catalogue, the example question, an answer with two clickable citations, and the evidence details each click shows. Include a missing-source or no-evidence screen.

Use the same synthetic guide/catalogue example from the product overview. It is a design walkthrough,
not an executed test or an academic requirement. Label it Proposed. Explain a failure outcome too.

## What belongs in your one report

Start with the complete product flow in your own words, then answer the five questions above.
Include these small diagrams/tables inside the same DOCX:

- Simple sketches of the source/question view, answer/citation detail and settings/error states
- One interaction sequence showing the UI request and the response fields it uses
- A compact interface-option comparison and list of API questions for Amer/Nouman

Finish with named teammate dependencies, risks/open decisions, references and your independently
checked AI use. [Report guidance](../REPORT_TEMPLATE.md) and
[compact DOCX template](../templates/RESEARCH_OVERVIEW_TEMPLATE.docx).

The report is ready for review when a teammate can identify the complete journey and point to your
component's input, processing, output, recipient and failure behavior. The reviewer checks sources,
clarity and feasible recommendations; an AI-generated explanation alone is not acceptance.

Attach or link the DOCX to [your existing main card](https://trello.com/c/V3nEjNhf). No separate report task.
Relevant WBS topics: 2.2. Their prompts remain linked below.

- [2.2 Research the user journey and interface options](../tasks/2.2.md)

## Copy-ready research prompt

Help Abdelmagied Farhouda research Multi-Agenetic RAG. Read AGENTS.md, docs/PROJECT_OVERVIEW.md,
docs/assignments/S1-abdelmagied.md and the linked WBS topics. My future component is: The application users open to manage sources, ask questions, read answers and inspect citations.
Keep the full product journey visible, but focus deep research on my responsibility.
Answer these questions with verified primary sources: What does the user see from first launch to choosing sources, asking a question and checking its evidence?; Which local interface approach is feasible, and why is it preferable to at least one alternative?; Which fields/statuses do you need from Amer to render sources, answers and citation details?; What does the screen show while processing, when evidence is absent, or when a source is denied or a model is unavailable?; How will keyboard use, source removal, offline mode and explicit web opt-in remain understandable?
Show my inputs, processing, outputs, named teammate handoffs and a failure path for the common
guide-and-reading-catalogue example. Include: Simple sketches of the source/question view, answer/citation detail and settings/error states; One interaction sequence showing the UI request and the response fields it uses; A compact interface-option comparison and list of API questions for Amer/Nouman.
Prepare content for one readable DOCX that I can explain in my own words. Distinguish proposals,
facts and assumptions, explain alternatives and open questions, and record AI use/source checks.
Do not implement code, run product tests or invent benchmarks, user interviews, completed reports
or approvals. No private data upload is authorized. I submit on my existing card by October 25,
23:59 Istanbul. Main code merges require Amer's latest-commit confirmation plus independent review.

Sprint 2 engineering/report drafts target November 1; official delivery November 8.
Protect examinations November 2–8. Mandatory Sprint 3 starts November 9.
