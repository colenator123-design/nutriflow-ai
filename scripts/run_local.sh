#!/usr/bin/env bash
set -euo pipefail

export OLLAMA_URL="${OLLAMA_URL:-http://127.0.0.1:11434}"
export OLLAMA_MODEL="${OLLAMA_MODEL:-qwen3:1.7b}"
export OLLAMA_EMBED_MODEL="${OLLAMA_EMBED_MODEL:-qwen3-embedding:0.6b}"

exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

