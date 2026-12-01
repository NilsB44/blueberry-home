#!/usr/bin/env bash
# Pulls the latest version from GitHub and rebuilds the hub with fresh base images, so it
# picks up both new features and upstream security fixes. Run from anywhere on the Pi.
# Runs nightly, and when the owner presses "Update now" on the Network page (scripts/install-auto-update.sh).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

git pull --ff-only
# Shown at the bottom of the hub's home page: the commit and when this build was installed.
export HUB_VERSION="$(git log -1 --format='%h') · $(TZ=Europe/Stockholm date '+%Y-%m-%d %H:%M')"
docker compose build --pull
docker compose up -d
docker image prune -f
# One line per install, listed on the Network page: "<time> <commit> <subject>".
mkdir -p data/api
echo "$(date -Iseconds) $(git log -1 --format='%h %s')" >>data/api/deploys.log
echo "Blueberry Home is up to date: $(git log -1 --format='%h %s')"
