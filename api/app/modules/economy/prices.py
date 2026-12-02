"""Daily prices for the holdings on the economy page, read from IG's API with the trading page's
login. Once a day after the markets close, one request for every market a holding uses; the web
app turns them into values and gains in SEK.

A background task like the Honeygain reminder: it wakes every minute and checks once a day."""

import asyncio
import logging
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import httpx
from sqlmodel import Session, select

from app.config import get_settings
from app.db import get_engine
from app.modules.economy.models import EconomyData, MarketPrice
from app.modules.security.models import HubSetting
from app.modules.trading import watcher as ig

log = logging.getLogger(__name__)

CHECKED_KEY = "prices_checked"
# After Stockholm (17:30) and New York (22:00 Swedish time) have closed.
CHECK_HOUR = 22
WAKE_SECONDS = 60
# IG takes up to 50 markets in one request.
MAX_MARKETS = 50


class _State:
    def __init__(self) -> None:
        self.error = ""


state = _State()


def epics_in_use(session: Session) -> list[str]:
    """Every market a holding is priced in or converted to SEK with."""
    from app.modules.economy.router import Economy

    found: set[str] = set()
    for row in session.exec(select(EconomyData)).all():
        for h in Economy.model_validate_json(row.data).holdings:
            found.update(e for e in (h.epic, h.fx_epic) if e)
    return sorted(found)[:MAX_MARKETS]


def fetch_mids(client: httpx.Client, epics: list[str]) -> dict[str, float]:
    """The middle of IG's bid and offer per market; the last one when a market is closed."""
    data = ig.ig_get(
        client, "/markets", {"epics": ",".join(epics), "filter": "SNAPSHOT_ONLY"}, version="2"
    )
    mids = {}
    for m in data.get("marketDetails", []):
        epic = (m.get("instrument") or {}).get("epic")
        snap = m.get("snapshot") or {}
        bid, offer = snap.get("bid"), snap.get("offer")
        if epic in epics and bid is not None and offer is not None:
            mids[epic] = (bid + offer) / 2
    return mids


def check(client: httpx.Client, session: Session, day: date) -> int:
    """Stores today's price for every market in use, replacing an earlier one from today.
    Returns how many were stored."""
    epics = epics_in_use(session)
    if not epics:
        return 0
    # One IG session for the hub: never log in from two threads at once.
    with ig._tick_lock:
        mids = fetch_mids(client, epics)
    for epic, price in mids.items():
        session.merge(MarketPrice(day=day, epic=epic, price=price))
    session.commit()
    return len(mids)


def _today() -> date:
    return datetime.now(ZoneInfo(get_settings().timezone)).date()


def check_now(client: httpx.Client, session: Session) -> int:
    try:
        stored = check(client, session, _today())
    except ig.IgError as e:
        state.error = str(e)
        raise
    except (httpx.HTTPError, ValueError) as e:
        state.error = f"Couldn't reach IG ({type(e).__name__})."
        raise
    state.error = ""
    return stored


def tick(client: httpx.Client, now: datetime) -> None:
    """Today's check once the hour has come, unless it already ran today."""
    local = now.astimezone(ZoneInfo(get_settings().timezone))
    if local.hour < CHECK_HOUR or not ig.ig_configured():
        return
    with Session(get_engine()) as session:
        done = session.get(HubSetting, CHECKED_KEY) or HubSetting(key=CHECKED_KEY)
        if done.value == local.date().isoformat():
            return
        try:
            check(client, session, local.date())
            state.error = ""
        except (ig.IgError, httpx.HTTPError, ValueError) as e:
            log.warning("Price check for holdings failed: %s", e)
            state.error = str(e) if isinstance(e, ig.IgError) else "Couldn't reach IG."
            return  # Tried again on the next wake.
        done.value = local.date().isoformat()
        done.changed_at = now
        session.add(done)
        session.commit()


async def loop() -> None:
    while True:
        try:
            with ig.make_client() as client:
                await asyncio.to_thread(tick, client, datetime.now(UTC))
        except Exception:
            log.exception("Holdings price check failed")
        await asyncio.sleep(WAKE_SECONDS)
