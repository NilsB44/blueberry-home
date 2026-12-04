"""A daily phone reminder to open Honeygain's lucky pot.

Clicking the pot from the Pi would break Honeygain's terms (no bots) and risk the whole balance
for about 50 credits a day, so the hub only reminds you, through ntfy. The topic and hour are set
on the earn apps page; with no topic set, it does nothing."""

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


class EarnSettings(BaseModel):
    """Changed on the earn apps page; stored as JSON in HubSetting."""

    reminder: bool = True
    # From this hour, in the hub's timezone; sent later the same day if the Pi was off.
    reminder_hour: int = Field(default=19, ge=0, le=23)
    # An ntfy topic URL, e.g. https://ntfy.sh/some-long-random-name. Empty: no reminder.
    ntfy_url: str = Field(default="", max_length=200, pattern=r"^(https?://[^\s]+)?$")


def load_settings(session: Session) -> EarnSettings:
    """The hub has one ntfy topic for every push, stored with the trading settings: this page and
    the trading page both show and change it. A topic saved here before that is the fallback."""
    row = session.get(HubSetting, SETTINGS_KEY)
    settings = EarnSettings()
    if row is not None and row.value:
        try:
            settings = EarnSettings.model_validate_json(row.value)
        except ValueError:
            log.warning("Earn settings are unreadable; using the defaults")
    settings.ntfy_url = trading.load_settings(session).ntfy_url or settings.ntfy_url
    return settings


def save_settings(session: Session, settings: EarnSettings, user_id: int | None) -> None:
    shared = trading.load_settings(session)
    if shared.ntfy_url != settings.ntfy_url:
        shared.ntfy_url = settings.ntfy_url
        trading.save_settings(session, shared, user_id)
    row = session.get(HubSetting, SETTINGS_KEY) or HubSetting(key=SETTINGS_KEY)
    row.value = settings.model_dump_json()
    row.changed_at = datetime.now(UTC)
    row.changed_by = user_id
    session.add(row)
    session.commit()


def push(client: httpx.Client, ntfy_url: str, message: str) -> None:
    headers = {"Title": "Honeygain lucky pot", "Tags": "honey_pot", "Click": DASHBOARD}
    client.post(ntfy_url, content=message.encode(), headers=headers).raise_for_status()


def tick(client: httpx.Client, now: datetime) -> None:
    """Sends today's reminder once the hour has come, unless it already went out today."""
    local = now.astimezone(ZoneInfo(get_settings().timezone))
    with Session(get_engine()) as session:
        settings = load_settings(session)
        if not settings.reminder or not settings.ntfy_url or local.hour < settings.reminder_hour:
            return
        sent = session.get(HubSetting, SENT_KEY) or HubSetting(key=SENT_KEY)
        if sent.value == local.date().isoformat():
            return
        try:
            push(client, settings.ntfy_url, "Open today's lucky pot.")
        except httpx.HTTPError as e:
            log.warning("Couldn't send the Honeygain reminder: %s", e)
            return  # Tried again on the next wake.
        sent.value = local.date().isoformat()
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
