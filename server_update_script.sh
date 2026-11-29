#!/bin/bash
#
# Production update script for chavi-prom.
# Fails fast: any failed step stops the script (no silent stale-code restarts).

set -euo pipefail

TARGET_DIR=/var/www/chavi-prom

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*"; }
trap 'log "FAILED at line $LINENO — check the output above."' ERR

cd "$TARGET_DIR"
log "Changed to target directory"

# --- Pre-flight checks ------------------------------------------------------
log "Checking for local modifications..."
if ! git diff --quiet || ! git diff --cached --quiet; then
    log "ERROR: local modifications detected. Stash or revert them, then re-run:"
    git status --short
    exit 1
fi

# Untracked files that git wants to overwrite would block the pull.
# 'staticfiles/' is tracked in the repo now; a stray local copy must not exist.
if git ls-files --others --exclude-standard | grep -qx 'staticfiles'; then
    log "ERROR: untracked 'staticfiles/' directory exists and would block the pull. Remove it:"
    log "  rm -rf $TARGET_DIR/staticfiles"
    exit 1
fi

# --- Pull from repository ---------------------------------------------------
log "Current branch: $(git branch --show-current) | HEAD: $(git rev-parse --short HEAD)"
if [ "$(git branch --show-current)" != "main" ]; then
    log "ERROR: not on 'main' branch. Run: git checkout main"
    exit 1
fi

git fetch origin
BEHIND=$(git rev-list --count HEAD..origin/main)
log "Local HEAD is $BEHIND commit(s) behind origin/main"
if [ "$BEHIND" -eq 0 ]; then
    log "Already up to date — nothing to pull."
else
    git pull --ff-only origin main
fi
log "HEAD after pull: $(git rev-parse --short HEAD) ($(git log -1 --pretty=%s))"

# --- Python dependencies ----------------------------------------------------
source /var/www/chavi-prom/venv/bin/activate
log "Activated virtual environment"

log "Installing dependencies"
pip install -r requirements.txt

# --- Database migrations ----------------------------------------------------
log "Migrating database"
python manage.py migrate

# --- Frontend build ---------------------------------------------------------
log "Running NPM build for Tailwind CSS"
npm run tailwind:build

# --- Static files -----------------------------------------------------------
log "Collecting static files"
python manage.py collectstatic --noinput

# --- Restart application ----------------------------------------------------
log "Restarting Gunicorn (via supervisor)"
sudo supervisorctl restart all
sudo supervisorctl status

# --- Server package updates -------------------------------------------------
# Kept last so a package failure never blocks the app update above.
log "Updating server packages"
sudo apt update
sudo apt upgrade -y

log "Update completed at $(date '+%Y-%m-%d %H:%M:%S')"
