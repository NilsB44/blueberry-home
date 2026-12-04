"""A phone reminder, twice a day, to open Honeygain's lucky pot.

The pot opens again 12 hours after the last one (as long as the device shared some traffic, which
the Pi always does). Honeygain has no API to tell when you opened it, so the hub reminds you at a
set hour and 12 hours later, through ntfy. A reminder that would fall in the night (23:00 to
08:00) comes at 08:00 instead. Clicking the pot from the Pi would break Honeygain's terms (no
bots) and risk the whole balance, so the hub only reminds you. The topic and hour are set on the
earn apps page; with no topic set, it does nothing."""

import asyncio
import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel, Field
from sqlmodel import Session

from app.config import get_settings
from app.db import get_engine
from app.modules.security.models import HubSetting
from app.modules.trading import watcher as trading

log = logging.getLogger(__name__)

SETTINGS_KEY = "earn"
SENT_KEY = "honeygain_reminded"
DASHBOARD = "https://dashboard.honeygain.com/"
WAKE_SECONDS = 60
# No reminders while you sleep, from this hour until WAKE_HOUR.
SLEEP_HOUR = 23
WAKE_HOUR = 8


class EarnSettings(BaseModel):
    """Changed on the earn apps page; stored as JSON in HubSetting."""

    reminder: bool = True
    # At this hour and 12 hours later, in the hub's timezone; sent later if the Pi was off.
    reminder_hour: int = Field(default=20, ge=0, le=23)
    # An ntfy topic URL, e.g. https://ntfy.sh/some-long-random-name. Empty: no reminder.
    ntfy_url: str = Field(default="", max_length=200, pattern=r"^(https?://[^\s]+)?$")


def load_settings(session: Session) -> EarnSettings:
    row = session.get(HubSetting, SETTINGS_KEY)
    if row is None or not row.value:
        # Until saved here, use the topic already set up for trading alerts.
        return EarnSettings(ntfy_url=trading.load_settings(session).ntfy_url)
    try:
        return EarnSettings.model_validate_json(row.value)
    except ValueError:
        log.warning("Earn settings are unreadable; using the defaults")
        return EarnSettings()


def save_settings(session: Session, settings: EarnSettings, user_id: int | None) -> None:
    row = session.get(HubSetting, SETTINGS_KEY) or HubSetting(key=SETTINGS_KEY)
    row.value = settings.model_dump_json()
    row.changed_at = datetime.now(UTC)
    row.changed_by = user_id
    session.add(row)
    session.commit()


def push(client: httpx.Client, ntfy_url: str, message: str) -> None:
    headers = {"Title": "Honeygain lucky pot", "Tags": "honey_pot", "Click": DASHBOARD}
    client.post(ntfy_url, content=message.encode(), headers=headers).raise_for_status()


def awake(hour: int) -> int:
    """Moves an hour in the night to the morning."""
    return WAKE_HOUR if hour >= SLEEP_HOUR or hour < WAKE_HOUR else hour


def due(local: datetime, reminder_hour: int) -> str:
    """The latest reminder that has come today, like "2026-12-04 08", or "" at night or before it."""
    if awake(local.hour) != local.hour:
        return ""
    hours = {awake(reminder_hour), awake((reminder_hour + 12) % 24)}
    passed = [h for h in hours if h <= local.hour]
    return f"{local.date().isoformat()} {max(passed):02d}" if passed else ""


def tick(client: httpx.Client, now: datetime) -> None:
    """Sends the latest reminder once its hour has come, unless it already went out."""
    local = now.astimezone(ZoneInfo(get_settings().timezone))
    with Session(get_engine()) as session:
        settings = load_settings(session)
        if not settings.reminder or not settings.ntfy_url:
            return
        slot = due(local, settings.reminder_hour)
        sent = session.get(HubSetting, SENT_KEY) or HubSetting(key=SENT_KEY)
        if not slot or sent.value == slot:
            return
        try:
            push(client, settings.ntfy_url, "The lucky pot is ready to open.")
        except httpx.HTTPError as e:
            log.warning("Couldn't send the Honeygain reminder: %s", e)
            return  # Tried again on the next wake.
        sent.value = slot
        sent.changed_at = now
        session.add(sent)
        session.commit()


async def loop() -> None:
    while True:
        try:
            with httpx.Client(timeout=10) as client:
                await asyncio.to_thread(tick, client, datetime.now(UTC))
        except Exception:
            log.exception("Honeygain reminder failed")
        await asyncio.sleep(WAKE_SECONDS)
