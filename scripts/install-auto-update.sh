#!/usr/bin/env bash
# Installs two systemd timers that run scripts/update-hub.sh as the owner of the hub folder, not root:
#   hub-update        every night around 05:00: pull main and rebuild with fresh base images
#   hub-update-check  every 15 minutes, 09:00-22:00 Stockholm time: rebuild only if main moved
# Both log to the journal:  journalctl -u hub-update -u hub-update-check
# Run once from the hub folder:  sudo scripts/install-auto-update.sh
# To turn them off again:        sudo systemctl disable --now hub-update.timer hub-update-check.timer
set -euo pipefail

if [[ $EUID -ne 0 ]]; then
	echo "Run with sudo: it installs a systemd timer." >&2
	exit 1
fi

HUB_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OWNER="$(stat -c %U "$HUB_DIR")"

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

cat >/etc/systemd/system/hub-update-check.service <<UNIT
[Unit]
Description=Blueberry Home: rebuild if main has new commits
Wants=network-online.target
After=network-online.target docker.service

[Service]
Type=oneshot
User=$OWNER
ExecStart=$HUB_DIR/scripts/update-hub.sh --if-changed
NoNewPrivileges=true
PrivateTmp=true
UNIT

cat >/etc/systemd/system/hub-update-check.timer <<UNIT
[Unit]
Description=Blueberry Home: check for new commits every 15 minutes in the daytime

[Timer]
OnCalendar=*-*-* 09..21:00/15:00 Europe/Stockholm
OnCalendar=*-*-* 22:00:00 Europe/Stockholm

[Install]
WantedBy=timers.target
UNIT

systemctl daemon-reload
systemctl enable --now hub-update.timer hub-update-check.timer
echo "Installed. Runs as $OWNER; see what it did with: journalctl -u hub-update -u hub-update-check"
systemctl list-timers 'hub-update*' --no-pager
