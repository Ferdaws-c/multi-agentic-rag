# Work breakdown structure and dictionary

| WBS | Workstream |
|---|---|
| 1.0 | Management and sprint governance |
| 2.0 | Research and requirements |
| 3.0 | Architecture and contracts |
| 4.0 | Implementation and integration |
| 5.0 | Testing security and quality |
| 6.0 | Individual reporting and documentation |
| 7.0 | Release and user/developer handoff |

Related leaf packages share one concise member/sprint delivery card. The individual DOCX report
is included in that task and its acceptance. Separate report work packages/cards are retired.
The linked dictionary entries define objective scope inputs outputs dependencies acceptance tests
documentation handoff effort deadline priority branch and task-specific AI prompt.

| WBS | Package | Owner | Reviewer | Sprint | Hours | Internal target | Deadline |
|---|---|---|---|---|---|---|---|
| [2.1](tasks/2.1.md) | Research RAG architecture and stack options | Mohamad Amer Altesheh | Muhammad Nouman | 1 | 2.75 | 2026-10-25 | 2026-10-25 |
| [3.1](tasks/3.1.md) | Propose the architecture and interface handoffs | Mohamad Amer Altesheh | Muhammad Nouman | 1 | 1 | 2026-10-25 | 2026-10-25 |
| [2.2](tasks/2.2.md) | Research the user journey and interface options | Abdelmagied Farhouda | Mohamad Amer Altesheh | 1 | 2.75 | 2026-10-25 | 2026-10-25 |
| [2.3](tasks/2.3.md) | Research the user problem and acceptance scenarios | Hares Aslami | Ferdaws Qaem | 1 | 2.75 | 2026-10-25 | 2026-10-25 |
| [5.1](tasks/5.1.md) | Research QA and propose future acceptance checks | Hares Aslami | Muhammad Nouman | 1 | 1 | 2026-10-25 | 2026-10-25 |
| [2.4](tasks/2.4.md) | Research MCP connectors and security boundaries | Muhammad Nouman | Mohamad Amer Altesheh | 1 | 2.75 | 2026-10-25 | 2026-10-25 |
| [4.1](tasks/4.1.md) | Propose connector interfaces and safe data flow | Muhammad Nouman | Mohamad Amer Altesheh | 1 | 1 | 2026-10-25 | 2026-10-25 |
| [4.2](tasks/4.2.md) | Implement the local semantic RAG core | Mohamad Amer Altesheh | Muhammad Nouman | 2 | 7.75 | 2026-10-29 | 2026-11-08 |
| [4.3](tasks/4.3.md) | Implement document and SQLite adapters | Muhammad Nouman | Mohamad Amer Altesheh | 2 | 8.75 | 2026-10-30 | 2026-11-08 |
| [4.4](tasks/4.4.md) | Connect the real MVP interface | Abdelmagied Farhouda | Mohamad Amer Altesheh | 2 | 8.75 | 2026-10-31 | 2026-11-08 |
| [4.5](tasks/4.5.md) | Freeze the integrated MVP evidence early | Mohamad Amer Altesheh | Abdelmagied Farhouda | 2 | 3 | 2026-11-01 | 2026-11-08 |
| [5.2](tasks/5.2.md) | Independently test MVP acceptance | Hares Aslami | Muhammad Nouman | 2 | 5.75 | 2026-11-01 | 2026-11-08 |
| [4.6](tasks/4.6.md) | Coordinate purposeful specialized agents | Mohamad Amer Altesheh | Muhammad Nouman | 3 | 8.75 | 2026-11-12 | 2026-11-15 |
| [4.7](tasks/4.7.md) | Implement MCP boundary and approved web access | Muhammad Nouman | Mohamad Amer Altesheh | 3 | 7.75 | 2026-11-13 | 2026-11-15 |
| [4.8](tasks/4.8.md) | Finish source citation and recovery workflows | Abdelmagied Farhouda | Mohamad Amer Altesheh | 3 | 7.75 | 2026-11-13 | 2026-11-15 |
| [5.3](tasks/5.3.md) | Test adversarial and exploratory scenarios | Hares Aslami | Muhammad Nouman | 3 | 5.75 | 2026-11-14 | 2026-11-15 |
| [5.4](tasks/5.4.md) | Review security and reliability independently | Muhammad Nouman | Abdelmagied Farhouda | 3 | 3 | 2026-11-14 | 2026-11-15 |
| [7.1](tasks/7.1.md) | Package the candidate and developer handoff | Mohamad Amer Altesheh | Muhammad Nouman | 4 | 7.75 | 2026-11-21 | 2026-11-22 |
| [7.2](tasks/7.2.md) | Polish onboarding and prepare the demo | Abdelmagied Farhouda | Mohamad Amer Altesheh | 4 | 7.75 | 2026-11-20 | 2026-11-22 |
| [5.5](tasks/5.5.md) | Perform final independent QA | Hares Aslami | Muhammad Nouman | 4 | 6.75 | 2026-11-21 | 2026-11-22 |
| [5.6](tasks/5.6.md) | Complete security SRS and traceability | Muhammad Nouman | Mohamad Amer Altesheh | 4 | 7.75 | 2026-11-21 | 2026-11-22 |
| [1.1](tasks/1.1.md) | Sprint 1 review approval and retrospective | Ferdaws Qaem | Hares Aslami | 1 | 1 | 2026-10-25 | 2026-10-25 |
| [1.2](tasks/1.2.md) | Sprint 2 review approval and retrospective | Ferdaws Qaem | Hares Aslami | 2 | 1 | 2026-11-08 | 2026-11-08 |
| [1.3](tasks/1.3.md) | Sprint 3 review approval and retrospective | Ferdaws Qaem | Hares Aslami | 3 | 1 | 2026-11-15 | 2026-11-15 |
| [1.4](tasks/1.4.md) | Sprint 4 review approval and retrospective | Ferdaws Qaem | Hares Aslami | 4 | 1 | 2026-11-22 | 2026-11-22 |

25 leaf packages, 16 member/sprint deliveries, each including its individual DOCX report.
Sprint 1 is research only by PM instruction. Implementation starts in Sprint 2; exams stay protected.
6.0 documentation is embedded in each delivery rather than tracked as standalone reporting tasks.
