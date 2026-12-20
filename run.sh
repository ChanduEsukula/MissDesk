#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python3 ]; then export PATH="$PWD/.venv/bin:$PATH"; fi
if [ ! -f frontend/dist/index.html ] || [ -n "$(find frontend -maxdepth 1 -type f -newer frontend/dist/index.html ! -name "*.png" -print -quit)" ] || [ frontend/public/mark.svg -nt frontend/dist/index.html ]; then
  (cd frontend && { [ -x node_modules/.bin/vite ] || npm ci; } && npm run build)
fi
if ! curl -fsS http://127.0.0.1:11440/health >/dev/null 2>&1; then
  server="${LLAMA_SERVER:-/opt/homebrew/opt/ollama/libexec/lib/ollama/llama-server}"
  model="${VISIT_MODEL:-}"
  if [ -z "$model" ]; then
    model=$(ollama show llama3.2:3b --modelfile 2>/dev/null | awk '/^FROM / {print $2}' || true)
  fi
  if [ -z "$model" ] || [ ! -f "$model" ]; then
    # Fallback: resolve Ollama blob directly from local manifest when ollama daemon is not running
    manifest="$HOME/.ollama/models/manifests/registry.ollama.ai/library/llama3.2/3b"
    if [ -f "$manifest" ]; then
      digest=$(python3 -c "import json,sys; d=json.load(open(sys.argv[1])); print(next(l['digest'] for l in d['layers'] if 'model' in l['mediaType']))" "$manifest")
      model="$HOME/.ollama/models/blobs/${digest/:/-}"
    fi
  fi
  test -f "$model" || { echo "Set VISIT_MODEL to a local Llama 3.2 3B GGUF file"; exit 1; }
  "$server" -m "$model" -ngl 99 -c 4096 --host 127.0.0.1 --port 11440 &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true' EXIT
  for i in {1..60}; do
    if curl -fsS http://127.0.0.1:11440/health >/dev/null 2>&1; then break; fi
    sleep 1
  done
  curl -fsS http://127.0.0.1:11440/health >/dev/null
fi
python3 -m uvicorn app:app --host 127.0.0.1 --port "${MISSDESK_PORT:-8765}"
