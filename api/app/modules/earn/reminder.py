"""A daily phone reminder to open Honeygain's lucky pot.

Clicking the pot from the Pi would break Honeygain's terms (no bots) and risk the whole balance
for about 50 credits a day, so the hub only reminds you. It uses the ntfy topic from the trading
settings page; with no topic set, it does nothing."""

import asyncio
import logging
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import httpx
from sqlmodel import Session

from app.config import get_settings
from app.db import get_engine
from app.modules.security.models import HubSetting
from app.modules.trading.watcher import load_settings

log = logging.getLogger(__name__)

SENT_KEY = "honeygain_reminded"
DASHBOARD = "https://dashboard.honeygain.com/"
WAKE_SECONDS = 60


def tick(client: httpx.Client, now: datetime) -> None:
    """Sends today's reminder once the hour has come, unless it already went out today."""
    settings = get_settings()
    local = now.astimezone(ZoneInfo(settings.timezone))
    if local.hour < settings.honeygain_reminder_hour:
        return
    with Session(get_engine()) as session:
        ntfy_url = load_settings(session).ntfy_url
        sent = session.get(HubSetting, SENT_KEY) or HubSetting(key=SENT_KEY)
        if not ntfy_url or sent.value == local.date().isoformat():
            return
        headers = {"Title": "Honeygain lucky pot", "Tags": "honey_pot", "Click": DASHBOARD}
        try:
            client.post(
                ntfy_url, content=b"Open today's lucky pot.", headers=headers
            ).raise_for_status()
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
