#!/usr/bin/env bash
# Mealgrid installer — installs project dependencies, creates the SQLite schema
# and seeds the demo data, then EXITS. It never starts the web server.
#
# Runs as a normal (unprivileged) user. It installs nothing at system level:
# Python 3.11 + pip are prerequisites (see INSTALL.md), everything else comes
# from requirements.txt through pip.
set -eu
cd "$(dirname "$0")"

PYTHON="${PYTHON:-python3}"

if ! command -v "$PYTHON" >/dev/null 2>&1; then
  echo "error: $PYTHON not found. Install Python 3.11+ first (see INSTALL.md)." >&2
  exit 1
fi

# Install into the active virtualenv, else per-user, else the interpreter itself.
PIP_SCOPE=""
if [ -z "${VIRTUAL_ENV:-}" ] && [ "$(id -u)" -ne 0 ]; then
  PIP_SCOPE="--user"
fi

echo "==> Upgrading packaging tools (pip, setuptools, wheel)"
"$PYTHON" -m pip install $PIP_SCOPE --upgrade --quiet pip setuptools wheel

echo "==> Installing dependencies from requirements.txt"
"$PYTHON" -m pip install $PIP_SCOPE --quiet -r requirements.txt

if [ ! -f .env ]; then
  echo "==> Creating .env from .env.example"
  cp .env.example .env
  # generate per-install secrets (auto-added by cenius)
  _cenius_gen() { openssl rand -hex 32 2>/dev/null || (head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n'); }
  for _k in SECRET_KEY; do
    if grep -qiE "^${_k}=(<.*>|change[-_]?me.*|your[-_]secret|replace[-_]?me.*|[[:space:]]*)$" .env 2>/dev/null; then
      sed -i "s|^${_k}=.*|${_k}=$(_cenius_gen)|" .env; fi
  done
  SECRET="$("$PYTHON" -c 'import secrets; print(secrets.token_hex(32))')"
  "$PYTHON" -c "
import pathlib, sys
path = pathlib.Path('.env')
secret = sys.argv[1]
lines = [
    ('SECRET_KEY=' + secret) if line.startswith('SECRET_KEY=') else line
    for line in path.read_text().splitlines()
]
path.write_text('\n'.join(lines) + '\n')
" "$SECRET"
fi

echo "==> Creating the SQLite schema and seeding the demo household"
"$PYTHON" -m seed

echo "==> Import self-check"
"$PYTHON" -c "import main; print('    app imports cleanly:', main.app.title)"

cat <<'EOF'

Mealgrid is installed.

  Start it:      ./start.sh
  or directly:   python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
  Then open:     http://localhost:8000
  Demo sign-in:  cenius@cenius.ai / cenius

Nothing else is required — the database is created and seeded automatically on
boot too, so a re-run of this script only tops up what is missing.
EOF
