#!/usr/bin/env sh
set -eu

API_HOST="${GRAPH_RAG_API_HOST:-0.0.0.0}"
API_PORT="${GRAPH_RAG_API_PORT:-8001}"
MCP_HOST="${MCP_HOST:-0.0.0.0}"
MCP_PORT="${MCP_PORT:-8766}"
MCP_TRANSPORT="${MCP_TRANSPORT:-streamable-http}"

export PYTHONPATH="${PYTHONPATH:-/app/src}"

python -m uvicorn graph_rag.api_main:app --host "$API_HOST" --port "$API_PORT" &
API_PID=$!

MCP_TRANSPORT="$MCP_TRANSPORT" MCP_HOST="$MCP_HOST" MCP_PORT="$MCP_PORT" python src/mcp/server_main.py &
MCP_PID=$!

cleanup() {
  kill "$API_PID" "$MCP_PID" 2>/dev/null || true
}

trap cleanup INT TERM

while kill -0 "$API_PID" 2>/dev/null && kill -0 "$MCP_PID" 2>/dev/null; do
  sleep 1
done

wait "$API_PID" 2>/dev/null || true
wait "$MCP_PID" 2>/dev/null || true
cleanup
exit 1

