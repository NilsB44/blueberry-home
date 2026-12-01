#!/usr/bin/env bash
# Installs the hub's auto-update. It runs scripts/update-hub.sh as the owner of the hub folder,
# not root, and logs to the journal:
#   hub-update.timer  every night around 05:00: pull main and rebuild with fresh base images
#   hub-update.path   right away when the owner presses "Update now" on the Network page. The API
#                     only writes data/api/update-requested; it gets no Docker or host access.
#   journalctl -u hub-update        # what the last runs did
# Run once from the hub folder:  sudo scripts/install-auto-update.sh
# To turn it off again:          sudo systemctl disable --now hub-update.timer hub-update.path
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
	echo "Run with sudo: it installs a systemd timer." >&2
	exit 1
fi

HUB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OWNER="$(stat -c %U "$HUB_DIR")"

# The 15-minute daytime check from an earlier version: once a day is enough now.
systemctl disable --now hub-update-check.timer 2>/dev/null || true
rm -f /etc/systemd/system/hub-update-check.timer /etc/systemd/system/hub-update-check.service

cat >/etc/systemd/system/hub-update.service <<UNIT
[Unit]
Description=Blueberry Home: pull the latest main and rebuild
Wants=network-online.target
After=network-online.target docker.service

[Service]
Type=oneshot
User=$OWNER
ExecStart=$HUB_DIR/scripts/update-hub.sh
NoNewPrivileges=true
PrivateTmp=true
UNIT

cat >/etc/systemd/system/hub-update.timer <<UNIT
[Unit]
Description=Blueberry Home: update the hub every night

[Timer]
OnCalendar=*-*-* 05:00:00
# Spreads the start over half an hour so it doesn't hit GitHub and Docker Hub on the dot.
RandomizedDelaySec=30min
# Catch up after the Pi was off at that time.
Persistent=true

[Install]
WantedBy=timers.target
UNIT

# The file's content is ignored: writing it can only start this same update, never anything else.
# A press while an update runs is folded into that run; the API allows one press per 10 minutes.
[[ -d "$HUB_DIR/data/api" ]] || install -d -o "$OWNER" "$HUB_DIR/data/api"
cat >/etc/systemd/system/hub-update.path <<UNIT
[Unit]
Description=Blueberry Home: update the hub when the owner asks for it

[Path]
PathChanged=$HUB_DIR/data/api/update-requested
Unit=hub-update.service

[Install]
WantedBy=paths.target
UNIT

systemctl daemon-reload
systemctl enable --now hub-update.timer hub-update.path
echo "Installed. Runs as $OWNER; see what it did with: journalctl -u hub-update"
systemctl list-timers hub-update.timer --no-pager
