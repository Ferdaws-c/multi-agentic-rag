# Validation record

The recorded [teacher demonstration](teacher-demonstration.json) passed **1/1
focused live-AI case** with Qwen 2.5 Research 1.5B. It combined a synthetic warranty
document, a real query of a synthetic SQLite database, and an actual fetched
Example Domain page through MCP. The generated answer correctly reported a
3-year warranty, three products, and the page's use for documentation examples.
The report identifies the implementation tested at the time. Later UI,
cancellation, and retrieval changes have their own regression checks below;
that native report is not a fresh evaluation of those changes.

The run completed in **135.208 seconds across three research rounds**, with
10 actual model decision steps. The evaluator requested more research in rounds
one and two, the system coordinator dispatched those follow-ups, and the third
evaluation accepted the evidence (`sufficient_evidence`). Document retrieval was
hybrid; all three source types and the real `https://example.com/` provenance
were retained. Named-page scope is a separately labelled programmed constraint,
not an AI decision.

This focused pass does not establish a seven-case pass or universal accuracy.
The older [completed seven-case run](evaluations/archive/agentic-reason-first-qwen.json)
passed **5/7 checks**, with both combined-source cases failing on that earlier
implementation. It remains historical evidence rather than the current focused
demonstration's result.

## Completed offline checks

The full regression suite completed with **326 tests passing in 21.471 seconds**:

```sh
.venv/bin/python -m unittest discover -s tests
```

These tests verify orchestration, tool validation, source boundaries, failure
handling, evidence integrity, and UI integration. Model responses are scripted
or mocked, so this is separate from native-model quality evidence.

Reply cancellation checks use real background threads and verify native-request
cancellation registration, immediate UI recovery, suppression of late answers,
and one-time publication of completed answers. A browser check with actual local
inference confirmed one bottom composer, no welcome-screen remnants during
research, a usable Stop button, and `Stopped.` with the input enabled afterwards.

## Historical investigations

Earlier focused runs and evaluator-only diagnostics are indexed in the
[evaluation records](evaluations/README.md), with their original reports and
implementation hashes. Reason-first output-format trials are historical; the
current evaluator uses sufficient-first output with a bounded brief reason.
The compatibility-adjusted SmolLM3 evaluator and separate fact-review trials each
passed 2/4 controlled checks. SmolLM3 was not promoted, its trial cache was removed,
and the app's selected model and Qwen default are unchanged.

## Comprehensive native scope

The seven-case run checks warranty retrieval, a filtered SQL count, saved-page
shipping facts, synthetic three-source coordination, an unsupported future-price
question, actual Example Domain page purpose, and combined document/database/
actual-page research. Five cases use synthetic fixtures; `--live-web` enables
the two actual-page cases. The shipping fixture is explicitly synthetic.

Per-case latency measures research and answer writing. Model initialization,
fixture embedding/indexing, and the initial page fetch occur before that timer.
The default 180-second research budget is checked between calls, not enforced as
a hard response deadline. The CLI still checks that budget between calls. The UI
Stop button separately cancels its active native chat Request, ends further
research, and suppresses late results. A model load or source operation already
in progress may need to finish before its worker releases resources.

These are small known-fact checks, not a general accuracy estimate or a grade
guarantee. Grounding checks assess support rather than complete coverage of every
requested detail. Inspect the original evidence through **Sources**; generated
prose has no enforced per-claim inline citation mapping. See the
[teacher walkthrough](TEACHER_DEMO.md) for reproduction commands and the
[evaluation archive](evaluations/README.md) for historical trials.
