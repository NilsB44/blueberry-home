"""Phone alerts when something on the hub breaks, pushed to the ntfy topic on the earn apps page
(which starts out as the trading page's). With no topic set, nothing is sent.

The network monitor calls check() every minute. Each problem is pushed once, when it starts, and
again only after it has cleared; what was pushed is kept in a setting, so the nightly update's
restart doesn't repeat it. The internet being back is pushed by the monitor itself, since nothing
can reach the phone through a connection that is down."""

import json
import logging
from datetime import UTC, datetime

import httpx
from sqlmodel import Session

from app.modules.earn import reminder
from app.modules.earn.router import read_status
from app.modules.network import health
from app.modules.security.models import HubSetting

log = logging.getLogger(__name__)

SENT_KEY = "alerts_sent"


def push(session: Session, title: str, message: str, tags: str = "warning") -> bool:
    """True once ntfy has it; False with no topic set or when ntfy couldn't be reached."""
    url = reminder.load_settings(session).ntfy_url
    if not url:
        return False
    headers = {"Title": title.encode("ascii", "replace").decode(), "Tags": tags}
    try:
        with httpx.Client(timeout=10) as client:
            client.post(url, content=message.encode(), headers=headers).raise_for_status()
    except httpx.HTTPError as e:
        log.warning("Couldn't send an alert: %s", e)
        return False
    return True


def problems() -> dict[str, str]:
    """What's wrong right now: a short id for each problem, and the message for the phone."""
    found: dict[str, str] = {}
    pi = health.read()
    if pi.temperature_c is not None and pi.temperature_c >= health.TEMP_HOT_C:
        found["hot"] = f"The Pi is running hot at {pi.temperature_c:.0f} °C. Check the fan."
    if "under-voltage" in pi.throttled_now:
        found["power"] = "The Pi's power supply is too weak. Use the official 27 W one."
    for d in pi.disks:
        if d.total_bytes and d.free_bytes / d.total_bytes < 1 - health.DISK_WARN:
            found[f"disk:{d.label}"] = f"{d.label}: the disk is over {health.DISK_WARN:.0%} full."

    earn = read_status()
    if earn.generated_at is not None and earn.stale:
        found["earn-status"] = "The earn apps' status hasn't been updated for 20 minutes."
    elif not earn.stale:
        for name, app in earn.apps.items():
            if app.installed and (not app.running or app.problem):
                found[f"earn:{name}"] = f"{name} has stopped: {app.problem or app.state}."
    return found


def check(session: Session) -> None:
    """Pushes each problem that is new since the last check."""
    row = session.get(HubSetting, SENT_KEY) or HubSetting(key=SENT_KEY)
    try:
        sent = set(json.loads(row.value or "[]"))
    except ValueError:
        sent = set()
    now = problems()
    # A problem that has cleared may be pushed again; one that couldn't be sent is tried again.
    keep = {key for key in sent if key in now}
    for key, message in now.items():
        if key not in sent and push(session, "Hub needs a look", message):
            keep.add(key)
    if keep != sent:
        row.value = json.dumps(sorted(keep))
        row.changed_at = datetime.now(UTC)
        session.add(row)
        session.commit()
