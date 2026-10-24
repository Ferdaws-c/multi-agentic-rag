# Initial research synthesis

Checked October 24, 2026 against official sources. Comparative recommendations below are our
feasibility judgments, not measurements or substitute individual research reports.

| Candidate | Sources and value | Feasibility judgment |
|---|---|---|
| Student research workspace | Research/course files reading-catalogue database public references | Recommended narrow candidate; manageable synthetic data and meaningful mixed-source questions |
| Team policy assistant | Policies equipment records standards summaries | Useful but authentic private-data permission/freshness increases scope |
| Product support assistant | Manuals parts database vendor pages | Useful but domain/version/freshness complexity increases risk |

Hares validates actual scenarios; Ferdaws approves. No interviews user counts or measured savings claimed.

| Official project | License / maintenance evidence | Pattern and tradeoff |
|---|---|---|
| [AnythingLLM](https://github.com/Mintplex-Labs/anything-llm) | MIT; [release history](https://github.com/Mintplex-Labs/anything-llm/releases) | Study local workspace/source UX; importing full app adds broad scope |
| [RAGFlow](https://github.com/infiniflow/ragflow) | Apache-2.0; repository and release channel present | Study extraction/provenance; infrastructure larger than this course project |
| [LangGraph](https://github.com/langchain-ai/langgraph) | MIT; [releases](https://github.com/langchain-ai/langgraph/releases) checked | Explicit stateful agent routing; useful candidate with abstraction/dependency cost |
| [LlamaIndex](https://github.com/run-llama/llama_index) | MIT; [releases](https://github.com/run-llama/llama_index/releases) checked | Ingestion/retrieval metadata patterns; broad integrations need selective use |
| [Haystack](https://github.com/deepset-ai/haystack) | Apache-2.0 reported; [releases](https://github.com/deepset-ai/haystack/releases) checked | Modular retrieval pipelines; alternative framework, not another layer by default |
| [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk) | MIT; [releases](https://github.com/modelcontextprotocol/python-sdk/releases) checked | Official lifecycle/tool implementation; actual wire tests required |
| [Ollama](https://github.com/ollama/ollama) | MIT runtime; model terms separate | Local adapter candidate; cloud features require explicit disabling/testing |
| [Foundry Local](https://github.com/microsoft/Foundry-Local) | SDK MIT, CLI Microsoft terms, separate model terms | Hardware-aware local candidate; verify machine support and cached artifacts |

Maintenance is a point-in-time signal, not a guarantee. Record selected exact release tag/commit
release date license file and vulnerabilities before pinning. No latest-version or benchmark claim
is inferred from a repository landing page.

[Ollama FAQ](https://docs.ollama.com/faq) documents cloud-disable options; test egress rather than
assuming locality from a product name. [Foundry Local overview](https://learn.microsoft.com/en-us/azure/foundry-local/what-is-foundry-local)
describes on-device offline inference; it does not make all Azure services offline.
[MCP specification 2025-11-25](https://modelcontextprotocol.io/specification/2025-11-25) is the pinned
starting reference; verify SDK negotiation and lifecycle compatibility before implementation claims.

Recommend one local process/API, one local UI, embedded vectors, SQLite and bounded text PDF/DOCX/TXT.
Compare lexical baseline and semantic retrieval on the same frozen corpus/questions; measure quality
latency disk RAM installation cost and failures on actual hardware. Select one main framework only.
No final stack or model is approved by this setup synthesis.
