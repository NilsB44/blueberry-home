#!/usr/bin/env bash
# Pulls the latest version from GitHub and rebuilds the hub with fresh base images, so it
# picks up both new features and upstream security fixes. Run from anywhere on the Pi.
# Runs nightly, and when the owner presses "Update now" on the Network page (scripts/install-auto-update.sh).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

git pull --ff-only
# One line per new version, listed on the Network page: "<time> <commit> <subject>".
# A rebuild of the same commit (nightly, or "Update now" with nothing new) adds no line.
LOG=data/api/deploys.log
mkdir -p data/api
commit="$(git log -1 --format='%h')"
read -r last_at last_commit _ <<<"$(tail -n 1 "$LOG" 2>/dev/null)" || true
installed="$(date -Iseconds)"
[[ "${last_commit:-}" == "$commit" ]] && installed="$last_at"
# Shown at the bottom of the hub's home page: the commit and when it was first installed.
export HUB_VERSION="$commit · $(TZ=Europe/Stockholm date -d "$installed" '+%Y-%m-%d %H:%M')"
docker compose build --pull
docker compose up -d
docker image prune -f
[[ "${last_commit:-}" == "$commit" ]] || echo "$installed $(git log -1 --format='%h %s')" >>"$LOG"
# The log's time is when an update last finished, so the Network page knows "Update now" is done.
touch "$LOG"
echo "Blueberry Home is up to date: $(git log -1 --format='%h %s')"
