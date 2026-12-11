#!/usr/bin/env bash
set -euo pipefail

CONFIG="${1:-configs/ms_swift_lora.yaml}"
MODE="${2:-full}"
NAME="valvemind-${MODE}-$(date +%Y%m%d-%H%M%S)"
LOG="/root/runs/${NAME}.log"
mkdir -p /root/runs

STARTED_AT="$(date -Iseconds)"
echo "started_at=${STARTED_AT}" | tee "${LOG}"
echo "config=${CONFIG}" | tee -a "${LOG}"

# ms-swift 4.x expands the YAML when it is the first positional argument.
nohup swift sft "${CONFIG}" ${EXTRA_ARGS:-} > "${LOG}" 2>&1 &
PID=$!
echo "pid=${PID}" | tee -a "${LOG}"

sleep 30
if ! kill -0 "${PID}" 2>/dev/null; then
  echo "training process died within 30s; check ${LOG}" >&2
  exit 1
fi
# A 4B model takes minutes to load before the first step line appears.
for _ in $(seq 1 30); do
  if grep -qE "step|loss|it/s|epoch" "${LOG}"; then
    echo "training started; tail -f ${LOG}"
    exit 0
  fi
  if ! kill -0 "${PID}" 2>/dev/null; then
    echo "training process died during warm-up; check ${LOG}" >&2
    exit 1
  fi
  sleep 10
done
echo "still loading after 5 min (no progress line yet); tail -f ${LOG}" >&2
exit 1
