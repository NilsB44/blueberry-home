"""Earn apps: how the bandwidth-sharing apps on the Pi are doing.

The hub can't see systemd or Docker (it gets no access to them, on purpose), so this only reads
the JSON that scripts/pi-earn-status.py writes on the Pi every 5 minutes. Earnings live on each
app's own dashboard and aren't available here.
"""

from datetime import UTC, datetime, timedelta

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ValidationError

from app.auth.deps import DbSession, OwnerUser
from app.config import get_settings
from app.modules.earn import reminder
from app.modules.earn.reminder import EarnSettings

router = APIRouter(prefix="/api/earn", tags=["earn"])

STALE_AFTER = timedelta(minutes=20)


class App(BaseModel):
    installed: bool
    running: bool
    state: str
    # Why it isn't working although it may say "running", e.g. a refused login. Empty if fine.
    problem: str = ""
    today_bytes: int | None = None
    total_bytes: int | None = None
    counted_since: str | None = None
    log: list[str] = []


class Report(BaseModel):
    generated_at: datetime
    apps: dict[str, App]


class Status(BaseModel):
    # None until the Pi's timer has written its first report (bandwidth-sharing/setup.sh).
    generated_at: datetime | None = None
    stale: bool = True
    apps: dict[str, App] = {}
    error: str = ""


@router.get("")
def status(_: OwnerUser) -> Status:
    return read_status()


def read_status() -> Status:
    path = get_settings().earn_status_path
    if not path.exists():
        return Status()
    try:
        report = Report.model_validate_json(path.read_bytes())
    except (OSError, ValidationError) as e:
        return Status(error=f"The Pi's status file couldn't be read: {str(e)[:200]}")
    at = (
        report.generated_at
        if report.generated_at.tzinfo
        else report.generated_at.replace(tzinfo=UTC)
    )
    return Status(generated_at=at, stale=datetime.now(UTC) - at > STALE_AFTER, apps=report.apps)


@router.get("/settings")
def get_earn_settings(_: OwnerUser, db: DbSession) -> EarnSettings:
    return reminder.load_settings(db)


@router.put("/settings")
def put_earn_settings(body: EarnSettings, user: OwnerUser, db: DbSession) -> EarnSettings:
    reminder.save_settings(db, body, user.id)
    return body


@router.post("/test-reminder")
def test_reminder(_: OwnerUser, db: DbSession) -> dict[str, str]:
    url = reminder.load_settings(db).ntfy_url
    if not url:
        raise HTTPException(400, "Set an ntfy topic first.")
    try:
        with httpx.Client(timeout=10) as client:
            reminder.push(client, url, "A test: the daily reminder will look like this.")
    except httpx.HTTPError as e:
        raise HTTPException(502, f"Couldn't reach ntfy ({type(e).__name__}).") from e
    return {"status": "sent"}
