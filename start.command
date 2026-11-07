#!/bin/zsh
set -e
cd -- "${0:A:h}"
export RAG_CHAT_MODEL="${RAG_CHAT_MODEL:-qwen2.5-1.5b}"
exec .venv/bin/python -m streamlit run app.py --server.address=127.0.0.1 --server.port=8501 --browser.gatherUsageStats=false "$@"
