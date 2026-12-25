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
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.config import get_settings
from app.modules.earn import reminder
from app.modules.earn.router import read_status
from app.modules.network import health
from app.modules.security.models import HubSetting

log = logging.getLogger(__name__)

SENT_KEY = "alerts_sent"
LIMITS_KEY = "alert_limits"


class Limits(BaseModel):
    """When the Pi's temperature and disks are pushed; changed under The Pi on the network page."""

    hot_c: int = Field(default=health.TEMP_HOT_C, ge=50, le=95)
    disk_pct: int = Field(default=round(health.DISK_WARN * 100), ge=50, le=99)


def load_limits(session: Session) -> Limits:
    row = session.get(HubSetting, LIMITS_KEY)
    try:
        return Limits.model_validate_json(row.value) if row and row.value else Limits()
    except ValueError:
        log.warning("Alert limits are unreadable; using the defaults")
        return Limits()


def save_limits(session: Session, limits: Limits, user_id: int | None) -> None:
    row = session.get(HubSetting, LIMITS_KEY) or HubSetting(key=LIMITS_KEY)
    row.value = limits.model_dump_json()
    row.changed_at = datetime.now(UTC)
    row.changed_by = user_id
    session.add(row)
    session.commit()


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


def problems(limits: Limits) -> dict[str, str]:
    """What's wrong right now: a short id for each problem, and the message for the phone."""
    found: dict[str, str] = {}
    pi = health.read()
    if pi.temperature_c is not None and pi.temperature_c >= limits.hot_c:
        found["hot"] = f"The Pi is running hot at {pi.temperature_c:.0f} °C. Check the fan."
    if "under-voltage" in pi.throttled_now:
        found["power"] = "The Pi's power supply is too weak. Use the official 27 W one."
    for d in pi.disks:
        if d.total_bytes and 1 - d.free_bytes / d.total_bytes > limits.disk_pct / 100:
            found[f"disk:{d.label}"] = f"{d.label}: the disk is over {limits.disk_pct}% full."

    if (get_settings().deploy_log_path.parent / "update-failed").exists():
        found["update"] = (
            "The hub's update failed, so it still runs the version before. "
            "See why on the Pi: journalctl -u hub-update -n 80"
        )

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
    now = problems(load_limits(session))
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
