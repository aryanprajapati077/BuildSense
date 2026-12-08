#!/usr/bin/env bash
# Sets up (first run) and starts BuildSense: API on :8000, web app on :5173.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d backend/.venv ]; then
  python3 -m venv backend/.venv
fi
backend/.venv/bin/pip install -q -r backend/requirements.txt
[ -d frontend/node_modules ] || (cd frontend && npm install)

backend/.venv/bin/python backend/manage.py migrate
backend/.venv/bin/python backend/manage.py seed_demo

trap 'kill 0' EXIT
backend/.venv/bin/python backend/manage.py runserver 127.0.0.1:8000 &
(cd frontend && npm run dev) &
wait
