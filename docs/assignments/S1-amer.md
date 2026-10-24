# Sprint 1 research brief for Mohamad Amer Altesheh

**Research goal:** understand the whole product and make a concrete proposal for your own component.
Read [the shared product picture and example](../PROJECT_OVERVIEW.md) first, then use this brief.
Today is research and **one DOCX report only**. The component below is what you are preparing to build
in later sprints; no coding, benchmark, working demo or actual product test is required today.

Deadline: October 25, 2026, 23:59 Europe/Istanbul. Branch: `member/amer`.
Report reviewer: Muhammad Nouman. Ferdaws verifies submission and decides scope.

## What you will be responsible for

The backend and integration pipeline that turns a selected-source question into a grounded local answer with citations.

- Application API and request/status/error contracts shared with Abdelmagied
- Local retrieval, chunking/embedding/index choices and model-runtime adapter
- Meaningful planner, retriever, verifier and answer-synthesizer coordination with bounded execution
- Integration of Nouman's evidence records and a consistent answer/citation response

## Your inputs

- Question, selected source IDs and web flag from Abdelmagied's interface
- Authorized evidence records and safe connector errors from Nouman
- Acceptance cases and defects from Hares; scope decisions from Ferdaws

## Your outputs and who uses them

- Proposed question response: status, answer or null, citations, warnings and safe errors for Abdelmagied
- An integrated runnable version and traceable evidence for later independent QA by Hares

These are proposed contracts for the future product, not completed features. Coordinate questions
using [the API draft](../contracts/API_DRAFT.md); Amer coordinates interface agreement.

## Questions your research must answer

1. How will the full question → retrieval → verification → local answer → citation flow work?
2. Which two feasible stack approaches fit offline operation and the unconfirmed hardware, and which do you recommend?
3. How will each agent differ, what may it call, and when must the workflow stop or report insufficient evidence?
4. What exact information must Nouman return, and what exact response will Abdelmagied display?
5. How will the shared two-source example be handled if one source is missing or the evidence conflicts?

Use primary sources and compare feasible alternatives for your area. Separate verified facts,
recommendations and unconfirmed assumptions. Do not research every teammate's stack in the same depth.

## Your part of the shared example

Show how the planner retrieves from both the guide and catalogue, keeps the two evidence locations, checks support and returns an answer with two real evidence references. Explain the missing-source alternative.

Use the same synthetic guide/catalogue example from the product overview. It is a design walkthrough,
not an executed test or an academic requirement. Label it Proposed. Explain a failure outcome too.

## What belongs in your one report

Start with the complete product flow in your own words, then answer the five questions above.
Include these small diagrams/tables inside the same DOCX:

- One pipeline/agent diagram with named component owners
- A compact comparison of at least two feasible stack approaches, including hardware assumptions
- A proposed request/response example plus a short interface handoff table

Finish with named teammate dependencies, risks/open decisions, references and your independently
checked AI use. [Report guidance](../REPORT_TEMPLATE.md) and
[compact DOCX template](../templates/RESEARCH_OVERVIEW_TEMPLATE.docx).

The report is ready for review when a teammate can identify the complete journey and point to your
component's input, processing, output, recipient and failure behavior. The reviewer checks sources,
clarity and feasible recommendations; an AI-generated explanation alone is not acceptance.

Attach or link the DOCX to [your existing main card](https://trello.com/c/5ElJaqR8). No separate report task.
Relevant WBS topics: 2.1, 3.1. Their prompts remain linked below.

- [2.1 Research RAG architecture and stack options](../tasks/2.1.md)
- [3.1 Propose the architecture and interface handoffs](../tasks/3.1.md)

## Copy-ready research prompt

Help Mohamad Amer Altesheh research Multi-Agenetic RAG. Read AGENTS.md, docs/PROJECT_OVERVIEW.md,
docs/assignments/S1-amer.md and the linked WBS topics. My future component is: The backend and integration pipeline that turns a selected-source question into a grounded local answer with citations.
Keep the full product journey visible, but focus deep research on my responsibility.
Answer these questions with verified primary sources: How will the full question → retrieval → verification → local answer → citation flow work?; Which two feasible stack approaches fit offline operation and the unconfirmed hardware, and which do you recommend?; How will each agent differ, what may it call, and when must the workflow stop or report insufficient evidence?; What exact information must Nouman return, and what exact response will Abdelmagied display?; How will the shared two-source example be handled if one source is missing or the evidence conflicts?
Show my inputs, processing, outputs, named teammate handoffs and a failure path for the common
guide-and-reading-catalogue example. Include: One pipeline/agent diagram with named component owners; A compact comparison of at least two feasible stack approaches, including hardware assumptions; A proposed request/response example plus a short interface handoff table.
Prepare content for one readable DOCX that I can explain in my own words. Distinguish proposals,
facts and assumptions, explain alternatives and open questions, and record AI use/source checks.
Do not implement code, run product tests or invent benchmarks, user interviews, completed reports
or approvals. No private data upload is authorized. I submit on my existing card by October 25,
23:59 Istanbul. Main code merges require Amer's latest-commit confirmation plus independent review.

Sprint 2 engineering/report drafts target November 1; official delivery November 8.
Protect examinations November 2–8. Mandatory Sprint 3 starts November 9.
