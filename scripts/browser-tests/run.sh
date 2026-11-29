#!/usr/bin/env bash
# Hermetic browser-E2E run: fresh DB, fixture, dev server, Playwright.
set -euo pipefail
cd "$(dirname "$0")/../../"   # repo root

DB=chaviprom_browser
PORT=8765
export DJANGO_DATABASE_NAME=$DB

echo "== preparing dedicated database ($DB) =="
venv/bin/python scripts/browser-tests/prepare_db.py
venv/bin/python manage.py migrate --no-input

echo "== bootstrapping fixture =="
venv/bin/python manage.py e2e_browser_fixture \
  --base-url "http://127.0.0.1:$PORT" \
  --json-out scripts/browser-tests/fixture.json

echo "== starting dev server =="
venv/bin/python manage.py runserver "127.0.0.1:$PORT" --noreload \
  > /tmp/chavi_browser_server.log 2>&1 &
SERVER_PID=$!
trap 'kill $SERVER_PID 2>/dev/null || true' EXIT

for _ in $(seq 1 60); do
  if curl -s -o /dev/null "http://127.0.0.1:$PORT/"; then break; fi
  sleep 0.5
done

echo "== running playwright =="
status=0
( cd scripts/browser-tests && npx playwright test ) || status=$?
kill $SERVER_PID 2>/dev/null || true
trap - EXIT
exit $status
