# Multi-Agenetic RAG

Local-first evidence-based question answering across documents, read-only structured data and
explicitly enabled approved public internet sources.

**Current state:** proposed project foundations and an executable lexical TXT passage-retrieval
proof of concept. Semantic embeddings, local answer generation, specialized agents, PDF/DOCX,
database and web integration are planned work, not implemented capabilities.

[Start here](docs/START_HERE.md) | [Trello](https://trello.com/b/GAIEsUmr/multi-agenetic-rag) |
[GitHub guide](docs/GITHUB_GUIDE.md) |
[WBS](docs/WBS.md) | [Roadmap](docs/ROADMAP.md) | [Requirements](docs/REQUIREMENTS.md)

## Run the retrieval proof of concept

Python 3.11+; no third-party package, model download, cloud service or account is required for this
lexical spike. Run from the repository root:

~~~sh
python -m backend.retrieval_poc --source-root examples/fixtures --query "When is the final project delivery?"
python -m unittest discover -s tests -v
python scripts/audit_plan.py
~~~

The command returns matching passages and paragraph locators, not a generated RAG answer.
Lexical overlap is not a calibrated confidence score. The selected directory is a user-authorized
trust boundary; do not use this spike as a hardened parser for hostile or concurrently changing files.

Ferdaws Qaem owns management and approval, never coding. Amer owns RAG/integration, Abdelmagied
application UX, Hares independent QA, Nouman connectors/security. The proposed foundations are
staged on codex/project-foundations and inherited by member branches; human review precedes main merge.

Deadlines Europe/Istanbul: October 25, November 8, November 15, November 22, 2026. Substantive Sprint 2
work targets October 26 to November 1; November 2 to 8 is protected examination time. Sprint 3 starts
November 9. Read AGENTS.md and CONTRIBUTING.md before working.

Do not commit secrets, private corpora, models or student IDs. No redistribution license for the
student project has been approved; third-party components retain their own licenses.
