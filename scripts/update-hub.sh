#!/usr/bin/env bash
# Pulls the latest version from GitHub and rebuilds the hub. Base images and packages are pinned
# in the repository, so the Pi builds exactly what CI tested; updates (security fixes included)
# arrive as Dependabot pull requests. Run from anywhere on the Pi.
# Runs nightly, and when the owner presses "Update now" on the Network page (scripts/install-auto-update.sh).
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

# Any step that fails leaves this note, which the hub pushes to the owner's phone once
# (app/modules/network/alerts.py). A successful update removes it.
failed() { mkdir -p data/api && date -Iseconds >data/api/update-failed; }
trap failed ERR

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
# Keep what runs now as :previous, so a build that never turns healthy can be rolled back.
for image in hub-api hub-web; do
	docker image inspect "$image" >/dev/null 2>&1 && docker tag "$image" "$image:previous"
done
docker compose build --pull
if ! docker compose up -d --wait --wait-timeout 180; then
	echo "The new version isn't healthy; going back to the previous one. API log:" >&2
	docker compose logs --tail=40 api >&2 || true
	for image in hub-api hub-web; do
		docker image inspect "$image:previous" >/dev/null 2>&1 && docker tag "$image:previous" "$image"
	done
	docker compose up -d --wait --wait-timeout 180 || true
	failed
	# Ends a pressed "Update now" on the Network page; no new version line, since none went in.
	touch "$LOG"
	exit 1
fi
rm -f data/api/update-failed
docker image prune -f
[[ "${last_commit:-}" == "$commit" ]] || echo "$installed $(git log -1 --format='%h %s')" >>"$LOG"
# The log's time is when an update last finished, so the Network page knows "Update now" is done.
touch "$LOG"
echo "Blueberry Home is up to date: $(git log -1 --format='%h %s')"
