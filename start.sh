#!/usr/bin/env bash
# Boot Mealgrid. Installs nothing: run ./install.sh first.
# Binds 0.0.0.0 and honours $PORT (uvicorn's conventional port is 8000).
set -eu
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"
PORT="${PORT:-8000}"

echo "Mealgrid listening on 0.0.0.0:${PORT}"
exec "$PYTHON" -m uvicorn main:app --host 0.0.0.0 --port "$PORT"
