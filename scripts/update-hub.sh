#!/usr/bin/env bash
# Pulls the latest version from GitHub and rebuilds the hub with fresh base images, so it
# picks up both new features and upstream security fixes. Run from anywhere on the Pi.
# With --if-changed it only fetches, and stops there when main hasn't moved (the daytime check).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ "${1:-}" == "--if-changed" ]]; then
	git fetch --quiet
	if [[ "$(git rev-parse HEAD)" == "$(git rev-parse '@{u}')" ]]; then
		exit 0
	fi
fi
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
