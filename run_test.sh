#!/bin/bash
# Author: Jaime Alfredo Bonilla Perez — jaimebp@gmail.com
set -e

VENV=/tmp/agente-venv
CHROMA_PORT=8001
PROXY_PORT=8000

cleanup() {
    echo "=== Cleaning up ==="
    kill $CHROMA_PID 2>/dev/null || true
    kill $UVICORN_PID 2>/dev/null || true
    wait 2>/dev/null || true
}
trap cleanup EXIT

echo "=== Starting Chroma ==="
rm -rf /tmp/chroma-test-data
$VENV/bin/chroma run --path /tmp/chroma-test-data --port $CHROMA_PORT &
CHROMA_PID=$!
echo "Chroma PID: $CHROMA_PID"
sleep 4

echo "=== Starting Proxy ==="
CHROMA_HOST=localhost CHROMA_PORT=$CHROMA_PORT OLLAMA_BASE_URL=http://localhost:11434/v1 \
  $VENV/bin/uvicorn app.main:app --host 0.0.0.0 --port $PROXY_PORT &
UVICORN_PID=$!
echo "Uvicorn PID: $UVICORN_PID"
sleep 3

echo "=== GET /v1/models ==="
curl -s http://localhost:$PROXY_PORT/v1/models
echo ""

echo "=== Ingest LangChain Agent Tutorial ==="
curl -s -X POST http://localhost:$PROXY_PORT/v1/ingest \
  -F "model=langchain-agents" \
  -F "file=@data/docs/15-Agent/01-Agent.ipynb"
echo ""

echo "=== Chat: How to build a ReAct agent? ==="
curl -s http://localhost:$PROXY_PORT/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"langchain-agents","messages":[{"role":"user","content":"How to build a ReAct agent?"}],"stream":false}'
echo ""

echo "=== Done ==="
