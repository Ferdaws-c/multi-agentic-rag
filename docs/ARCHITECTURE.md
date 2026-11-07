# Architecture proposal

Status: proposed. Only backend/retrieval_poc.py is implemented in the foundations.

Start with [the plain-language product picture](PROJECT_OVERVIEW.md) for the user journey, owner
map and shared example. The research briefs turn this proposal into concrete questions for each owner.

~~~mermaid
flowchart LR
 UI["Local interface"] --> API["Typed application API"]
 API --> P["Planner"]
 P --> POLICY["Host permission policy"]
 POLICY --> R["Source retrievers"]
 R --> D["Approved documents"]
 R --> DB["Read-only SQLite views"]
 R --> W["Opt-in public HTTPS"]
 D --> E["Evidence with provenance"]
 DB --> E
 W --> E
 E --> V["Evidence verifier"]
 V --> S["Local answer synthesizer"]
 S --> C["Citation validation"]
 C --> UI
~~~

Recommend one local Python API plus one local web UI. Evaluate FastAPI with React/Vite against a
lighter Python UI; avoid unnecessary microservices. Use a runtime adapter around one selected local
generation model, one local embedding model and embedded vector storage. SQLite is the proposed
first structured source. Official MCP Python SDK over stdio is preferred where feasible.

Compare LangGraph for explicit typed orchestration with a small explicit-state fallback. LlamaIndex
or Haystack may replace retrieval components if justified; do not stack all frameworks. Choose the
UI model runtime embeddings and vector store only after research and PM scope/hardware review.

Roles have distinct responsibilities: planner selects bounded routes, retrievers collect allowed
evidence, verifier checks provenance and contradictions, synthesizer answers from approved evidence.
Host code enforces tool source network and query permissions independently of model instructions.
Bound tool calls, retries, context, timeouts and cancellation. Log safe node transitions, not hidden
model reasoning or raw sensitive documents.

Evidence records include source ID type title hash/version, exact snippet, stable evidence ID and
locator: page, paragraph, database view/key, or public URL with retrieval time. Reject generated
citation IDs absent from actual retrieval. Valid IDs alone do not prove semantic answer support;
independent evaluation remains mandatory.

Local documents embeddings and default logs remain local. After explicit initial artifact downloads,
core works offline. Web is disabled by default; approved public requests cannot receive local passages
or private queries. Enforce scheme host DNS private-address redirect response-size and time limits.
Treat web/source instructions as untrusted. No unrestricted shell SQL or filesystem tools.

Ollama and Foundry Local are candidates. Verify actual hardware installed weights separate model
licenses local-only configuration and network behavior. Azure platform branding is not proof every
feature runs offline. Planned boundaries: backend/agents, backend/connectors, backend/services,
frontend, tests, examples and scripts; folder READMEs identify unimplemented components.
