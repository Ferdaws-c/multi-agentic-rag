# Evaluation records

The current [teacher demonstration](../teacher-demonstration.json) passed one
focused combined live-source case with accepted generated prose, three research
rounds, evaluator-directed follow-ups, and 10 actual model decision steps in
135.208 seconds. Its implementation hashes match the current source files.
This is a one-case result, not an all-pass seven-case record.

The comprehensive evaluation record is
[agentic-final-evaluation.json](../agentic-final-evaluation.json). The CLI writes
incremental checkpoints during a run. Check for `state: complete`, all requested
cases, and matching implementation metadata, then inspect the evidence, actual
model/tool steps, and stop reasons before presenting its outcome. An in-progress
checkpoint is a partial record.

The completed [focused combined-source validation](../agentic-combined-validation.json)
records two passing case checks with Qwen 2.5 Research 1.5B in grounded mode.
Both answers used accepted generated prose and retained document, database, and
web evidence. `combined_sources` completed in one round; `combined_live_sources`
used three rounds with evaluator-directed follow-ups. These observations belong
to the implementation hashes in that report and cover those two questions;
assess the seven-case run separately. Grounding support checks and this focused
record do not establish general accuracy or complete coverage of arbitrary
questions.

The [paired evaluator fact-coverage diagnostic](evaluator-fact-coverage-check.json)
records 1/4 checks passing with actual Qwen 2.5 Research 1.5B calls. It supplies
controlled passages directly to the evaluator, including matching and wrong-topic
web passages; it does not exercise end-to-end retrieval or answer writing.

The original [SmolLM3 runtime attempt](smollm3-evaluator-fact-coverage-check.json)
failed before generation in all four cases because the runtime did not support
the model chat template's `replace` method. This records a compatibility failure,
not a measure of model answer quality. The completed [compatibility-adjusted
evaluator trial](smollm3-compatible-evaluator-check.json) passed 2/4 controlled
checks; both wrong-topic-evidence checks failed. SmolLM3 was not promoted, its
trial cache was removed, and the app's selected model and Qwen default are unchanged.
The separate [SmolLM3 fact-review format trial](smollm3-fact-review.json) also
passed 2/4 controlled evaluator-only checks; neither trial was promoted.

The [archive](archive/) preserves historical native trials and diagnostics.
Their contents were retained unchanged when moved here. They may describe older
models, prompts, validation rules, or incomplete runs; they are evidence of the
development process rather than a statement of current correctness. Recorded
commands can still contain their original output paths.

| Historical records | Purpose and limits |
| --- | --- |
| [Role smoke check](archive/agent_roles_native_smoke.json) | Focused native role decisions; separate from end-to-end source retrieval and evaluation |
| [Initial Qwen trial](archive/agentic-live-qwen.json), [refined trial](archive/agentic-live-refined.json), [Research model trial](archive/agentic-live-research.json) | Earlier model and workflow investigations before the final implementation |
| [Before recovery](archive/agentic-before-recovery.json), [before source validation](archive/agentic-source-routing-before-validation.json), [source-validation trial](archive/agentic-required-source-validation-trial.json) | Historical recovery and requested-source coverage investigations |
| [Focused SQL native check](archive/agentic-sql-native-verified.json) | A restricted SQL investigation; it does not establish the result of every final evaluation case |
| [Initial Phi timeout](archive/agentic-phi-initial-timeout.json) | An incomplete slow-model trial, retained as a limitation rather than completed validation |
| [Short planner diagnostic](archive/planner-short-output-diagnostic.json) | Native planner output and timing on synthetic questions; no complete retrieval-and-answer workflow |
| [Structured-output enum diagnostic](archive/structured-output-enum-diagnostic.json) | Native output-shape investigation on a small synthetic prompt; no source-retrieval quality measurement |
| [Initial ordered-output trial](archive/agentic-ordered-output-initial.json), [prefix-scope native trial](archive/agentic-prefix-scopes-native.json) | Historical structured-output ordering and requested-source coverage investigations |
| [Before short specialists](archive/agentic-before-short-specialists.json) | Earlier workflow trial before short, fact-focused specialist queries |
| [Before text-query cleanup](archive/agentic-before-text-query-cleanup.json) | Historical workflow trial before the MCP tool's programmed retrieval-query cleanup |
| [Before body-phrase ranking](archive/agentic-before-body-phrase-ranking.json) | Completed seven-case trial with 5/7 case checks passing; both combined-source cases failed, before further retrieval/evaluator changes |
| [Reason-first Qwen trial](archive/agentic-reason-first-qwen.json) | Historical seven-case Qwen 2.5 Research 1.5B run with 5/7 checks passing; both combined-source cases failed on that earlier implementation |
| [First named-page teacher case](archive/teacher-named-web-scope-first-pass.json) | One completed `combined_live_sources` check passed with generated prose in 71.183 seconds; later title-parser changes require their own run, and this is not a seven-case result |
| [Ordered evaluator diagnostic](archive/ordered-evaluator-native-diagnostic.json), [short specialist trial](archive/short-specialists-native-trial.json), [web evaluator prompt trials](archive/web-evaluator-prompt-trials.json) | Focused native prompt and decision-shape investigations; separate from the final combined live-source evaluation |
| [Evaluator format summary](archive/evaluator-format-summary.json) | Controlled native evaluator-only investigation with Qwen 2.5 Research 1.5B; four completed format variants each failed at least one of four paired checks, and one additional variant was incomplete |
| [Plain short format](archive/evaluator-format-probe-plain_short.json), [unconstrained format](archive/evaluator-format-probe-plain_unconstrained.json), [facts-first format](archive/evaluator-format-probe-facts_first.json), [fact flags format](archive/evaluator-format-probe-facts_first_flags.json), [fact source-kinds format](archive/evaluator-format-probe-facts_first_kinds.json) | Unchanged detailed format trials corresponding to that summary; `facts_first_flags` includes an unfinished case and is not a completed four-case run. They investigated alternatives to an earlier reason-first format; the current evaluator has restored sufficient-first output |

These records use small known-fact examples or synthetic fixtures. Only a report
that explicitly identifies an actual network fetch demonstrates that fetch;
the shipping snapshot in the fixture corpus is labelled synthetic. Native model
runs are distinct from the scripted clients used by the offline regression suite.
The current CLI enables five fixture cases by default and two actual-page cases
with `--live-web`, including `combined_live_sources`. A completed seven-case
record is needed to assess that full run; archived partial trials do not establish
its outcome.

Use the records to explain observed behavior, failures, fixes, and provenance.
Their case checks do not estimate general answer accuracy or guarantee a teacher's
grade. Follow the [teacher walkthrough](../TEACHER_DEMO.md) to reproduce a run
with isolated data and keep its full execution record.
