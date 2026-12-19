#!/bin/bash
set -eu
cd "$(dirname "$0")"
if ! curl -fsS http://127.0.0.1:11440/health >/dev/null 2>&1; then
  server="${LLAMA_SERVER:-/opt/homebrew/opt/ollama/libexec/lib/ollama/llama-server}"
  model="${VISIT_MODEL:-}"
  if [ -z "$model" ]; then
    model=$(ollama show llama3.2:3b --modelfile | awk '/^FROM / {print $2}')
  fi
  test -f "$model" || { echo "Set VISIT_MODEL to a local Llama 3.2 3B GGUF file"; exit 1; }
  "$server" -m "$model" --device none -ngl 0 --no-op-offload -c 2048 --host 127.0.0.1 --port 11440 &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true' EXIT
  for i in {1..60}; do
    if curl -fsS http://127.0.0.1:11440/health >/dev/null 2>&1; then break; fi
    sleep 1
  done
  curl -fsS http://127.0.0.1:11440/health >/dev/null
fi
python3 -m uvicorn app:app --host 127.0.0.1 --port 8765
