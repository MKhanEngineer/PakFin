#!/usr/bin/env bash
set -u

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

API_PORT=8000
WEB_PORT=3000
API_URL="http://localhost:$API_PORT/api/health"
WEB_URL="http://localhost:$WEB_PORT"

API_PID=""
WEB_PID=""
API_LOG=""
WEB_LOG=""
CLEANING_UP=0

log() {
  printf '[PakFin] %s\n' "$1"
}

port_pids() {
  local port="$1"
  lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true
}

free_port() {
  local port="$1"
  local pids
  pids="$(port_pids "$port")"
  if [ -z "$pids" ]; then
    return 0
  fi
  log "Port $port is in use by stale process(es): $(echo "$pids" | tr '\n' ' '). Stopping them..."
  local pid
  for pid in $pids; do
    kill -TERM "$pid" 2>/dev/null || true
  done
  local i
  for i in $(seq 1 20); do
    sleep 0.25
    [ -z "$(port_pids "$port")" ] && return 0
  done
  pids="$(port_pids "$port")"
  for pid in $pids; do
    kill -KILL "$pid" 2>/dev/null || true
  done
  sleep 0.5
  if [ -n "$(port_pids "$port")" ]; then
    log "Failed to free port $port."
    return 1
  fi
}

stop_process_group() {
  local pid="$1"
  [ -z "$pid" ] && return 0
  if kill -0 "$pid" 2>/dev/null; then
    kill -TERM -- "-$pid" 2>/dev/null || kill -TERM "$pid" 2>/dev/null || true
  else
    kill -TERM -- "-$pid" 2>/dev/null || true
  fi
  local i
  for i in $(seq 1 20); do
    kill -0 "$pid" 2>/dev/null || return 0
    sleep 0.25
  done
  kill -KILL -- "-$pid" 2>/dev/null || kill -KILL "$pid" 2>/dev/null || true
}

cleanup() {
  if [ "$CLEANING_UP" -eq 1 ]; then
    return 0
  fi
  CLEANING_UP=1
  trap - INT TERM EXIT
  log "Shutting down PakFin..."
  stop_process_group "$WEB_PID"
  stop_process_group "$API_PID"
  [ -n "$API_LOG" ] && rm -f "$API_LOG"
  [ -n "$WEB_LOG" ] && rm -f "$WEB_LOG"
  log "Stopped."
}

on_signal() {
  cleanup
  exit 0
}

trap on_signal INT TERM
trap cleanup EXIT

wait_for_api() {
  local i body
  for i in $(seq 1 90); do
    if ! kill -0 "$API_PID" 2>/dev/null; then
      log "API process exited before becoming healthy."
      [ -n "$API_LOG" ] && tail -n 30 "$API_LOG"
      return 1
    fi
    body="$(curl -fsS --max-time 2 "$API_URL" 2>/dev/null || true)"
    if printf '%s' "$body" | grep -Eq '"status"[[:space:]]*:[[:space:]]*"ok"'; then
      return 0
    fi
    sleep 1
  done
  log "Timed out waiting for API health at $API_URL."
  [ -n "$API_LOG" ] && tail -n 30 "$API_LOG"
  return 1
}

wait_for_web() {
  local i
  for i in $(seq 1 90); do
    if ! kill -0 "$WEB_PID" 2>/dev/null; then
      log "Frontend process exited before becoming ready."
      [ -n "$WEB_LOG" ] && tail -n 30 "$WEB_LOG"
      return 1
    fi
    if curl -fsS --max-time 2 -o /dev/null "$WEB_URL" 2>/dev/null; then
      return 0
    fi
    sleep 1
  done
  log "Timed out waiting for frontend at $WEB_URL."
  [ -n "$WEB_LOG" ] && tail -n 30 "$WEB_LOG"
  return 1
}

free_port "$API_PORT" || exit 1
free_port "$WEB_PORT" || exit 1

if [ ! -f "$ROOT_DIR/frontend/.next/BUILD_ID" ]; then
  log "No production build found; running npm run build in frontend/..."
  if ! (cd "$ROOT_DIR/frontend" && npm run build); then
    log "Frontend build failed."
    exit 1
  fi
fi

API_LOG="$(mktemp /tmp/pakfin_api.XXXXXX.log)"
WEB_LOG="$(mktemp /tmp/pakfin_web.XXXXXX.log)"

log "Starting FastAPI on port $API_PORT..."
setsid env PYTHONPATH=src "$ROOT_DIR/.venv/bin/python" -m uvicorn api:app --host 0.0.0.0 --port "$API_PORT" >"$API_LOG" 2>&1 &
API_PID=$!

if ! wait_for_api; then
  log "API failed to start."
  exit 1
fi
log "API is healthy."

log "Starting Next.js production server on port $WEB_PORT..."
setsid bash -c 'cd "$1" && exec env PORT="$2" npm run start' _ "$ROOT_DIR/frontend" "$WEB_PORT" >"$WEB_LOG" 2>&1 &
WEB_PID=$!

if ! wait_for_web; then
  log "Frontend failed to start."
  exit 1
fi

printf '\n'
printf 'PakFin is ready -> http://localhost:3000 (API: http://localhost:8000/api/health)\n'
printf 'Press Ctrl+C to stop both servers.\n\n'

while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  sleep 1
done

if ! kill -0 "$API_PID" 2>/dev/null; then
  log "API server stopped unexpectedly."
  [ -n "$API_LOG" ] && tail -n 30 "$API_LOG"
fi
if ! kill -0 "$WEB_PID" 2>/dev/null; then
  log "Frontend server stopped unexpectedly."
  [ -n "$WEB_LOG" ] && tail -n 30 "$WEB_LOG"
fi
exit 1
