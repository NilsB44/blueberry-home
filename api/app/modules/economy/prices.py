"""Daily prices for the holdings on the economy page, read from IG's API with the trading page's
login, and from Yahoo Finance for a holding IG doesn't have (stored as "yahoo:" and its symbol).
At set times each day, one IG request for every market a holding uses; the web app turns them
into values and gains in SEK. A holding can also ask for an ntfy push when its
price moves a lot, which shows among the trading page's alerts too.

A background task like the Honeygain reminder: it wakes every minute and checks at set times."""

import asyncio
import json
import logging
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

import httpx
from sqlmodel import Session, select

from app.config import get_settings
from app.db import get_engine
from app.modules.economy import yahoo
from app.modules.economy.models import EconomyData, MarketPrice
from app.modules.electricity import prices as electricity
from app.modules.security.models import HubSetting
from app.modules.trading import watcher as ig
from app.modules.trading.models import TradingAlert

log = logging.getLogger(__name__)

CHECKED_KEY = "prices_checked"
# The day each holding's move alert last went out, by holding name.
MOVED_KEY = "prices_move_alerted"
# Swedish time: after Stockholm opens, after New York opens, and after each closes (17:30 and
# 22:00). Each check replaces the day's price, so a closed market keeps its last one.
CHECK_TIMES = (time(9, 30), time(16, 0), time(17, 45), time(22, 15))
WAKE_SECONDS = 60
# IG takes up to 50 markets in one request.
MAX_MARKETS = 50
# Before a Yahoo Finance symbol where a price is stored in place of an IG market.
YAHOO = "yahoo:"


class _State:
    def __init__(self) -> None:
        self.error = ""


state = _State()


def holdings(session: Session) -> list:
    from app.modules.economy.router import Economy

    rows = session.exec(select(EconomyData)).all()
    return [h for row in rows for h in Economy.model_validate_json(row.data).holdings]


def key(h) -> str:
    """Where a holding's price is stored: its IG market, else its Yahoo symbol; "" for neither."""
    return h.epic or (YAHOO + h.yahoo if h.yahoo else "")


def epics_in_use(session: Session) -> list[str]:
    """Every market a holding is priced in or converted to SEK with."""
    found = {e for h in holdings(session) for e in (key(h), h.fx_epic) if e}
    return sorted(found)[:MAX_MARKETS]


def _price_on(session: Session, epic: str, day: date) -> float | None:
    """The market's price on the day, or the last one before it."""
    row = session.exec(
        select(MarketPrice)
        .where(MarketPrice.epic == epic, MarketPrice.day <= day)
        .order_by(MarketPrice.day.desc())
    ).first()
    return row.price if row else None


def _fmt(x: float) -> str:
    return f"{x:,.2f}".rstrip("0").rstrip(".").replace(",", " ")


def check_moves(client: httpx.Client, session: Session, day: date) -> list[TradingAlert]:
    """An alert for each holding whose price moved at least its alert_pct within its
    alert_days, unless one already went out within those days."""
    row = session.get(HubSetting, MOVED_KEY) or HubSetting(key=MOVED_KEY)
    alerted = json.loads(row.value) if row.value else {}
    settings = ig.load_settings(session)
    sent = []
    for h in holdings(session):
        if not h.alert_pct:
            continue
        last = alerted.get(h.name)
        if last and day - date.fromisoformat(last) < timedelta(days=h.alert_days):
            continue
        now = _price_on(session, key(h), day)
        then = _price_on(session, key(h), day - timedelta(days=h.alert_days))
        if not now or not then:
            continue
        change = (now - then) / then * 100
        if abs(change) < h.alert_pct:
            continue
        way = "up" if change > 0 else "down"
        alert = TradingAlert(
            kind="move",
            instrument=h.name[:20],
            price=now,
            title=f"{h.name} {way} {abs(change):.1f}%"[:100],
            message=(
                f"{h.name} is {way} {abs(change):.1f}% in {h.alert_days} days: "
                f"{_fmt(now)}, was {_fmt(then)}."
            )[:500],
        )
        sent.append(ig.send_alert(client, session, settings, alert))
        alerted[h.name] = day.isoformat()
    row.value = json.dumps(alerted)
    row.changed_at = datetime.now(UTC)
    session.add(row)
    session.commit()
    return sent


def last_close(client: httpx.Client, epic: str) -> float | None:
    """The middle of the latest daily close, for a market whose snapshot has no bid and offer
    (some do while closed). One point of IG's weekly allowance for historical prices."""
    try:
        data = ig.ig_get(client, f"/prices/{epic}", {"resolution": "DAY", "max": "1"}, version="3")
    except ig.IgError as e:
        log.warning("No daily close from IG for %s: %s", epic, e)
        return None
    for bar in reversed(data.get("prices", [])):
        close = bar.get("closePrice") or {}
        bid, ask = close.get("bid"), close.get("ask")
        if bid is not None and ask is not None:
            return (bid + ask) / 2
    return None


def last_traded(snap: dict) -> float | None:
    """The last price, worked out from the day's change, for a closed share whose snapshot has
    no bid and offer and whose price history the account may not read (IG answers
    unauthorised.access.to.equity.exception without a share data subscription).
    The change is from the previous close: last = previous close + change."""
    change, pct = snap.get("netChange"), snap.get("percentageChange")
    if change is not None and pct:
        return change + change * 100 / pct
    high, low = snap.get("high"), snap.get("low")
    return (high + low) / 2 if high is not None and low is not None else None


def fetch_mids(client: httpx.Client, epics: list[str]) -> tuple[dict[str, float], list[str]]:
    """The middle of IG's bid and offer per market (the last one when a market is closed), and
    in words why IG gave none for the others."""
    data = ig.ig_get(
        client, "/markets", {"epics": ",".join(epics), "filter": "SNAPSHOT_ONLY"}, version="2"
    )
    mids, why = {}, {}
    for m in data.get("marketDetails", []):
        epic = (m.get("instrument") or {}).get("epic")
        snap = m.get("snapshot") or {}
        bid, offer = snap.get("bid"), snap.get("offer")
        if epic not in epics:
            continue
        if bid is not None and offer is not None:
            mids[epic] = (bid + offer) / 2
        elif (close := last_close(client, epic) or last_traded(snap)) is not None:
            mids[epic] = close
        else:
            status = snap.get("marketStatus") or "unknown"
            why[epic] = f"IG has no price for {epic} (market {status})"
            log.warning("No price from IG for %s: %s", epic, m)
    missing = [why.get(e, f"IG didn't answer for {e}") for e in epics if e not in mids]
    if missing and len(why) < len(missing):
        log.warning("IG answered %s for %s", data, epics)
    return mids, missing


def check(client: httpx.Client, session: Session, day: date) -> int:
    """Stores today's price for every market in use, replacing an earlier one from today.
    Returns how many were stored."""
    keys = epics_in_use(session)
    if not keys:
        state.error = ""
        return 0
    symbols = [k.removeprefix(YAHOO) for k in keys if k.startswith(YAHOO)]
    epics = [k for k in keys if not k.startswith(YAHOO)]
    found, missing = yahoo.prices(symbols) if symbols else ({}, [])
    mids = {YAHOO + s: p for s, p in found.items()}
    # Stored first, so they are kept even when IG then fails.
    for k, price in mids.items():
        session.merge(MarketPrice(day=day, epic=k, price=price))
    session.commit()
    state.error = "; ".join(missing)
    if epics:
        # One IG session for the hub: never log in from two threads at once.
        with ig._tick_lock:
            ig_mids, ig_missing = fetch_mids(client, epics)
        mids |= ig_mids
        missing += ig_missing
    for epic, price in mids.items():
        session.merge(MarketPrice(day=day, epic=epic, price=price))
    session.commit()
    check_moves(client, session, day)
    # The markets that did answer are kept; the error names the ones that didn't.
    state.error = "; ".join(missing)
    return len(mids)


def _today() -> date:
    return datetime.now(ZoneInfo(get_settings().timezone)).date()


def check_now(client: httpx.Client, session: Session) -> int:
    try:
        log.info("Checking holdings' prices now")
        return check(client, session, _today())
    except ig.IgError as e:
        state.error = str(e)
        raise
    except (httpx.HTTPError, ValueError) as e:
        state.error = f"Couldn't reach IG ({type(e).__name__})."
        raise


def tick(client: httpx.Client, now: datetime) -> None:
    """The latest check time that has come, unless it already ran: the day's average
    electricity price, then the holdings' prices."""
    local = now.astimezone(ZoneInfo(get_settings().timezone))
    passed = [t for t in CHECK_TIMES if t <= local.time()]
    if not passed:
        return
    slot = f"{local.date().isoformat()} {passed[-1]:%H:%M}"
    with Session(get_engine()) as session:
        done = session.get(HubSetting, CHECKED_KEY) or HubSetting(key=CHECKED_KEY)
        if done.value == slot:
            return
        try:
            electricity.store_average(client, session, local.date())
            electricity.push_cheapest(client, session, local.date() + timedelta(days=1))
        except (httpx.HTTPError, ValueError) as e:
            log.warning("Couldn't store the electricity price: %s", e)
        try:
            check(client, session, local.date())
        except (ig.IgError, httpx.HTTPError, ValueError) as e:
            log.warning("Price check for holdings failed: %s", e)
            state.error = str(e) if isinstance(e, ig.IgError) else "Couldn't reach IG."
            if ig.ig_configured():
                return  # Tried again on the next wake.
        done.value = slot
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
