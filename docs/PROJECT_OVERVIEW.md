# What we are building together

We are proposing one local knowledge assistant: a user selects trusted sources, asks a question,
receives an answer grounded in retrieved evidence, and opens the citations to check it. The
proposed first use case is a student or researcher working across saved documents and a reading
catalogue. Ferdaws approves the final scope and stack after the research.

This page describes the intended product, not completed functionality. Today's deliverable is
research and one individual DOCX per developer. No coding or actual product testing is required.

## The complete user journey

1. Open the local application and select PDF, DOCX or TXT documents and an approved SQLite source.
2. See which sources are ready, still processing or rejected, then choose which may answer the question.
3. Ask a question. The application sends the question and selected source IDs to the backend.
4. A planner chooses bounded retrieval steps. Connectors read only permitted sources and return
   relevant passages or rows with exact provenance. Local retrieval finds useful evidence.
5. A verifier checks the evidence and flags missing or conflicting support. A local synthesizer
   produces an answer from that evidence; citation validation rejects references that were not retrieved.
6. The interface shows the answer, warnings and citations. Clicking a citation opens its passage,
   document location or database record. With insufficient evidence, it clearly says so.

The offline core must not depend on cloud services. Public web retrieval is an optional capability,
disabled by default and subject to approved destinations and host-enforced limits. Private passages
and queries must not be sent online without separate authorization.

```mermaid
flowchart LR
 U["User selects sources and asks a question"] --> APP["Application and citation views<br/>Abdelmagied"]
 APP --> CORE["API, retrieval, agent workflow and local answer<br/>Amer"]
 CORE --> SOURCE["Document, SQLite and optional web connectors<br/>Nouman"]
 SOURCE --> E["Evidence with exact location and source identity"]
 E --> CORE
 CORE --> ANSWER["Grounded answer or clear missing-evidence result"]
 ANSWER --> APP
 QA["Independent acceptance and failure checks<br/>Hares"] -.-> APP
 QA -.-> CORE
 QA -.-> SOURCE
```

Hares is the independent human QA owner; he is not an agent inside the software. Ferdaws manages
scope, dependencies and acceptance. Amer coordinates integration and confirms every main merge;
his own changes still need independent approval.

## One shared example for every research report

These are invented demo inputs for explaining the design, not professor instructions or implemented results:

- A saved guide contains: "Keep source citations in answers."
- A SQLite reading catalogue contains row 12: title "RAG evaluation checklist", status "unread".
- The user asks: "What does my saved guide require, and which checklist have I not read?"

The intended result is an answer explaining the citation instruction and identifying the unread
checklist, with one citation to the guide's actual location and another to catalogue row 12.
The report should sketch this result as a proposal; nobody should label it a successful test.
If a source is missing, denied or conflicting, show how the product would communicate that condition.

| Person | Their part in this example | Concrete research output in their one report |
|---|---|---|
| Amer | Coordinate the two retrieval routes, verify evidence and return the local answer with citations | Pipeline diagram, stack recommendation and proposed request/response example |
| Abdelmagied | Let the user choose both sources, ask the question and inspect both citations | Simple screen sketches and normal/error-state interaction flow |
| Hares | Define how an independent tester will decide whether the answer and both citations are correct | Five planned cases with inputs, expected behavior and responsible component |
| Nouman | Read the permitted guide and database row, attach provenance and reject unsafe access | Connector/data-flow sketch, proposed evidence record and permissions/risks table |

## How the parts meet

The interface sends question text, selected source IDs and a web-enabled flag to Amer's API.
Amer asks Nouman's connector boundary for evidence under the host permission policy. Nouman returns
evidence records, not a finished chat answer. Each record identifies the source, exact snippet or
row, locator and content version. Amer returns status, answer, citations and safe errors to the UI.
Abdelmagied displays these faithfully. Hares checks the whole route independently in later sprints.

The [API draft](contracts/API_DRAFT.md) proposes these fields and endpoints. Research should expose
missing details and recommend changes, not treat a draft as an approved or working interface.
Frontend layout belongs to Abdelmagied, backend coordination to Amer, source access/security to
Nouman, and independent acceptance decisions/evidence to Hares.

## What everyone must be able to explain after research

In your own words, explain the user problem and complete source-to-answer journey. Then identify
your future component, what it receives, what it does, what it returns, who consumes that output,
and what happens when it fails. Walk through your part of the same example above. Explain at least
one dependency on a teammate and one unresolved decision.

Research the other components only far enough to understand these connections; use your deeper
comparison and recommendations for your own responsibility. Distinguish sourced facts, design
proposals and assumptions. The research is clear when a teammate can follow both the complete
flow and your specific handoff without needing to guess.

[Amer's brief](assignments/S1-amer.md) | [Abdelmagied's brief](assignments/S1-abdelmagied.md) |
[Hares's brief](assignments/S1-hares.md) | [Nouman's brief](assignments/S1-nouman.md)
