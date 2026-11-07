# Team report instructions

Use clear English, short explanations and evidence of your own work. Attach one DOCX to your existing task card; the report stays part of your main task.

## Which template?

- **Progress report:** [English bi-weekly template](templates/IKU_Biweekly_Progress_Report_Template_EN.docx).
- **Final submission:** [English final project template](templates/IKU_Final_Project_Delivery_Template_EN.docx).
- **Individual member input:** use the five progress headings below. Ferdaws combines the inputs into the official team report. You do not need to write the entire team's final report.

The professor's bi-weekly reporting period and our sprint dates are different fields. Write actual start/end dates and the sprint covered; do not change deadlines or pretend a weekly sprint lasted two weeks.

## Your five headings

1. **Period summary:** 3-5 sentences: goal, actual result, progress since last report, remaining limit.
2. **Completed work and standards:** WBS ID; actual output; relevant standard / verified clause; link to commit, PR, test or document section.
3. **Your contribution and effort:** what you personally did, how it connects to the whole system, handoff and recorded hours. Do not invent percentages or credit others' work as yours.
4. **Risks and actions:** actual problem, impact, how found, evidence, action and owner. Clearly say whether the fix is proposed, implemented or retested.
5. **Next two weeks:** next output, dependency, completion check, owner and target date. Relate it to the next official milestone.

Example structure for one work item: **WBS [ID] -> changed [file / document] -> supports [requirement] -> verified by [test + result] -> handed to [person].** Replace placeholders with actual evidence.

## What each person supplies

| Member | Main contribution | Final-report inputs |
| --- | --- | --- |
| Amer | Technical integration, agents and RAG | Actual architecture / interfaces, SRS alignment, integration results |
| Abdelmagied | Application and UX | User workflows, UI changes, diagrams/screenshots, user guide |
| Hares | Independent QA | Reviewer-owned cases, actual results, defects and retests, acceptance recommendation |
| Nouman | Connectors and security | MCP / SQLite / web boundaries, security controls, attack cases, dependency/model inventory |
| Ferdaws | Project management | Scope, WBS, schedule, risks, contribution reconciliation and acceptance decisions |

## Final submission structure

Keep the professor's sections and subheadings:

1. **Project and lifecycle:** problem, users, scope, selected standards and justified tailoring.
2. **SRS:** stakeholder needs, measurable FR/NFR and requirement -> design -> test traceability.
3. **SDD:** context diagram; component/logical diagram and interfaces; data/ER view and privacy rules.
4. **Quality and tests:** quality characteristic + measure + target + actual result; test records; any selected domain-standard checklist.
5. **Configuration and delivery:** branches/reviews/actual CI, install/run guide and lessons learned.

Also fill the cover, responsibility statement and revision history. Supply a repository link with professor access and an approved demo/video link. Choose no project licence or extra domain standard by guesswork.

## Evidence rules

- Use **Pass, Fail, Blocked, Not Run** only for checks with clear scope. An AI statement is not test evidence or a human approval.
- For each result record **commit, environment/model, date, input, expected output, actual output and evidence location**.
- A target is a planned threshold; a measurement is an actual result. Keep them separate.
- Cite the **standard edition and checked clause**. If not verified, write `clause mapping pending`. A checklist is not certification.
- State AI assistance and what a human checked. Hares performs and records his own manual QA.
- Add student IDs only in the private academic submission copy. Shared templates keep placeholders.
- Keep original submissions and failures. Do not rewrite Sprint 1 research as implemented software.

Use `S[number]_[Name]_Progress_Report.docx` for member inputs. Ferdaws prepares the consolidated report in the relevant sprint folder.
