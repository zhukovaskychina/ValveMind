#!/usr/bin/env bash
# Serve the ValveMind VLM through vLLM's OpenAI-compatible API.
# Usage: PORT=8001 scripts/serve_vllm.sh [model-dir-or-id]
set -euo pipefail

MODEL="${1:-/root/autodl-tmp/exports/valvemind-vl-4b}"
PORT="${PORT:-8001}"
MAX_LEN="${MAX_LEN:-8192}"
GPU_UTIL="${GPU_UTIL:-0.90}"
SERVED_NAME="${SERVED_NAME:-valvemind-vl-4b}"

exec vllm serve "$MODEL" \
  --host 0.0.0.0 \
  --port "$PORT" \
  --served-model-name "$SERVED_NAME" \
  --max-model-len "$MAX_LEN" \
  --gpu-memory-utilization "$GPU_UTIL" \
  --dtype bfloat16
