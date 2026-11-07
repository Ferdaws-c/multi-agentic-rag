# 03 Architectural design decisions

## 3.1 Evidence rule

No historical ADR set, approved technology comparison or complete AI development conversation was found. For each decision below: **Original decision rationale not recorded; the following is a retrospective technical assessment.** The stated purpose is inferred from current code. Alternatives are review options, not claims that developers considered them.

## 3.2 Python and Streamlit

**Selected technology and purpose:** Python 3.12 and Streamlit 1.66.1 implement UI and business calls in one process. Fast local workflow and direct access to model/data libraries.

**Alternatives and tradeoffs:** A separate web frontend and API would provide stronger deployment boundaries but add work. The current approach is simple to operate; large UI functions and rerun/session state make maintenance and concurrency harder. Escape user-derived HTML and retain integration tests. Separate services only after requirements justify the cost.

**Evidence:** `app.py:13-47`; `requirements.txt:1-7`.

## 3.3 Foundry Local runtime

**Selected technology and purpose:** Foundry SDK 2.2.1 loads native local models; there is no required Azure-hosted inference endpoint. Keep inference on the device and manage cache/load/unload through the SDK.

**Alternatives and tradeoffs:** Other local engines or cloud inference are possible; no historical comparison is available. Local privacy and no API key are advantages; native wheel, hardware and model compatibility are costs. Direct OpenAI-style client deprecation was observed in this audit. Plan migration to supported session APIs and pin/test native runtime versions.

**Evidence:** `sdk_utils.py:68-137`; `cancellable_chat.py:9-65`.

## 3.4 Default chat and embedding aliases

**Selected technology and purpose:** Qwen 2.5 1.5B default chat, optional compact/Phi models, Qwen3 embedding 0.6B. Balance local resource use with structured role decisions and retrieval.

**Alternatives and tradeoffs:** Larger models could improve some tasks with greater memory and latency; no controlled selection study was found. Aliases ease setup but do not identify immutable model artifacts. Record exact variants, checksums, license and cache requirements. Shared-model evaluation can repeat the writer's errors.

**Evidence:** `app.py:41-47`; `ingest.py:26-30`.

## 3.5 SQLite and JSON vectors

**Selected technology and purpose:** SQLite stores passages and JSON vectors; Python computes cosine and keyword scores. Self-contained local persistence without a separate database service.

**Alternatives and tradeoffs:** An approximate nearest-neighbor/vector database is a future option, not an implemented component. Easy distribution and readable schema trade off against full scans and deserialization. Same-device file access is the security boundary; there is no encryption layer. Measure retrieval cost before replacing storage.

**Evidence:** `ingest.py:181-201`; `rag_core.py:108-124`, `rag_core.py:339-406`.

## 3.6 Custom hybrid retrieval

**Selected technology and purpose:** A custom rank combines lexical, semantic and section signals. Retain exact terms, quantities and section context while supporting paraphrases.

**Alternatives and tradeoffs:** A retrieval framework or learned reranker could be evaluated later. Transparent weights and gates support debugging, but synonym lists and thresholds are domain-sensitive. Preserve adversarial/paraphrase regression cases and benchmark recall before tuning.

**Evidence:** `rag_core.py:173-185`, `rag_core.py:339-406`.

## 3.7 Custom role orchestration

**Selected technology and purpose:** Separate prompts and validated outputs define planner, specialists and evaluator; a bounded coordinator dispatches them. Support source-specific decisions and evidence-directed retries.

**Alternatives and tradeoffs:** No AutoGen, LangGraph or similar agent framework was found. A framework could reduce bespoke plumbing but adds dependencies. Bounded capabilities and traces aid auditability. Complex guard interactions and a shared small model increase maintenance and evaluation demands. Keep programmed checks distinct from model decisions.

**Evidence:** `agent_roles.py:66-133`, `agent_roles.py:542-731`; `research_workflow.py:383-791`.

## 3.8 MCP SDK integration

**Selected technology and purpose:** Official MCP server/client with in-memory transport and external stdio support. Expose consistent typed source tools and let another local host use the workspace.

**Alternatives and tradeoffs:** Ordinary function calls would be simpler but would not provide protocol interoperability. Real discovery and schema validation help review; external hosts can read enabled workspace data and refresh pages. Treat the host as trusted, minimize source exposure and document granted capabilities.

**Evidence:** `space_mcp.py:17-20`, `space_mcp.py:161-367`.

## 3.9 Document parsers and chunking

**Selected technology and purpose:** pypdf, python-docx and standard-library text/CSV/JSON readers; section and page metadata. Preserve useful context and provenance with minimal infrastructure.

**Alternatives and tradeoffs:** OCR and isolated document conversion are possible extensions. Text extraction is lightweight but scans, complex layouts and hostile parser workloads remain limitations. The 25 MB input cap does not cap decompressed complexity. Add bounded isolated parsing before accepting untrusted large collections.

**Evidence:** `ingest.py:59-178`, `ingest.py:245-415`.

## 3.10 Managed database copies

**Selected technology and purpose:** Uploaded SQLite bytes become local copies; queries run read-only with an authorizer and limits. Keep originals unchanged and bound model-generated SQL.

**Alternatives and tradeoffs:** Live PostgreSQL/MySQL connections are outside current implementation. Copies simplify permissions and portability but may become stale. Typed aggregates reduce SQL mistakes; advanced SQL requires separate correctness checks. Add data freshness notices and preserve provenance.

**Evidence:** `source_connections.py:104-273`.

## 3.11 Saved HTTPS pages

**Selected technology and purpose:** Explicit public HTTPS page capture with bounded text, timestamps and lexical search. Controlled external evidence while ordinary retrieval uses saved text.

**Alternatives and tradeoffs:** General search/crawling or browser rendering would extend coverage and attack surface. Pinned DNS/TLS and strict URL checks reduce SSRF risk. Snapshots can be stale and lack JavaScript/login content. Preserve dates and make refresh effects clear.

**Evidence:** `web_sources.py:18-161`; `source_connections.py:339-377`.

## 3.12 Grounding and citations

**Selected technology and purpose:** Reject unsupported numeric/polarity/feature claims and optionally use the same chat model to review claims. Reduce incorrect generated answers and expose original evidence.

**Alternatives and tradeoffs:** A distinct verifier model and claim-level citation mapping are possible improvements. Failing closed is safer than silently substituting prose, but can reject valid answers. Same-model review is not independent assurance and does not prove coverage. Expand native quality tests and report failure rates.

**Evidence:** `rag_core.py:566-600`, `rag_core.py:676-843`; `database_evidence.py:122-162`.

## 3.13 Tests and evaluation

**Selected technology and purpose:** unittest and Streamlit AppTest, scripted clients, synthetic SQLite and live-model evaluation CLI. Repeatable boundary/failure checks without editing user data.

**Alternatives and tradeoffs:** No pytest, coverage threshold or hosted CI configuration was found. A fast regression suite is useful but does not measure native model accuracy. Separate test harness failures from product defects and retain real evaluation traces.

**Evidence:** `tests/`; `test_suite.py:164-207`; `agentic_evaluation.py:271-361`.

## 3.14 Packaging and lifecycle

**Selected technology and purpose:** Pinned local environment, shell launcher and idle model unloading. Reproduce one Mac setup and release expensive memory when idle.

**Alternatives and tradeoffs:** No container, installer or release pipeline was found. Simple operation trades off against cross-platform assumptions, model downloads and lack of an immutable model manifest. An existing lock is evidence of installed versions, not a verified clean build.

**Evidence:** `requirements-local.lock.txt`; `start.command:1-5`; `sdk_utils.py:230-343`.

## 3.15 SmolLM3 compatibility helper

**Selected technology and purpose:** A guarded optional helper patches a recognized cached model template and stores its original backup. Work around a known template incompatibility for that model family.

**Alternatives and tradeoffs:** Using a runtime/model version with native compatibility would avoid cache patching. Qwen paths do not use this fix. Cache mutation can complicate reproducibility; document supported signatures, tests and restore instructions before enabling this model family.

**Evidence:** `model_compat.py:110-156`; `sdk_utils.py:128`.
