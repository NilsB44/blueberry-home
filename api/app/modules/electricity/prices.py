"""Electricity spot prices for the hub's zone, from elprisetjustnu.se (free, no key; Nord Pool's
day-ahead prices in SEK, without VAT, taxes or grid fees). Tomorrow's are published around 13:00.

Read when a page asks, and kept in memory per day, since a day's prices never change once
published. Each evening the day's average is also stored with the holdings' prices, so the costs
page can price the Pi's power over the last month. Once tomorrow's prices are out, the cheapest
three hours in a row are pushed to the phone."""

import logging
import threading
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from pydantic import BaseModel
from sqlmodel import Session

from app.config import get_settings
from app.modules.economy.models import MarketPrice
from app.modules.network import alerts
from app.modules.security.models import HubSetting

log = logging.getLogger(__name__)

URL = "https://www.elprisetjustnu.se/api/v1/prices/{d:%Y}/{d:%m-%d}_{zone}.json"
MAX_BYTES = 200_000
WINDOW = timedelta(hours=3)
SENT_KEY = "cheap_hours_sent"


class Slot(BaseModel):
    start: datetime
    # SEK per kWh, spot only.
    sek: float


_cache: dict[tuple[date, str], list[Slot]] = {}
_lock = threading.Lock()


def make_client() -> httpx.Client:
    return httpx.Client(timeout=10, follow_redirects=False)


def clear() -> None:
    with _lock:
        _cache.clear()


def zone() -> str:
    return get_settings().electricity_zone


def series_name(z: str | None = None) -> str:
    """The name the day's average is stored under among the market prices."""
    return f"ELPRIS.{z or zone()}"


def fetch_day(client: httpx.Client, day: date, z: str | None = None) -> list[Slot]:
    """The day's prices, every 15 minutes or hour as published; [] when not published yet."""
    z = z or zone()
    with _lock:
        if (day, z) in _cache:
            return _cache[(day, z)]
    resp = client.get(URL.format(d=day, zone=z))
    if resp.status_code == 404:
        return []
    resp.raise_for_status()
    if len(resp.content) > MAX_BYTES:
        raise ValueError("The price file is too large")
    slots = [Slot(start=s["time_start"], sek=s["SEK_per_kWh"]) for s in resp.json()]
    with _lock:
        _cache[(day, z)] = slots
        # Only a few days are ever asked for; forget older ones.
        for key in [k for k in _cache if k[0] < day - timedelta(days=3)]:
            del _cache[key]
    return slots


def average(slots: list[Slot]) -> float | None:
    return sum(s.sek for s in slots) / len(slots) if slots else None


def store_average(client: httpx.Client, session: Session, day: date) -> None:
    mean = average(fetch_day(client, day))
    if mean is not None:
        session.merge(MarketPrice(day=day, epic=series_name(), price=mean))
        session.commit()


def cheapest(
    slots: list[Slot], window: timedelta = WINDOW
) -> tuple[datetime, datetime, float] | None:
    """(start, end, average SEK per kWh) of the cheapest `window` in a row; None if too few."""
    if len(slots) < 2:
        return None
    step = slots[1].start - slots[0].start
    n = max(1, round(window / step))
    if len(slots) < n:
        return None
    first = min(range(len(slots) - n + 1), key=lambda i: sum(s.sek for s in slots[i : i + n]))
    part = slots[first : first + n]
    return part[0].start, part[-1].start + step, sum(s.sek for s in part) / n


def push_cheapest(client: httpx.Client, session: Session, day: date) -> None:
    """Pushes the day's cheapest three hours once, as soon as its prices are published."""
    sent = session.get(HubSetting, SENT_KEY) or HubSetting(key=SENT_KEY)
    if sent.value == day.isoformat():
        return
    slots = fetch_day(client, day)
    found = cheapest(slots)
    if found is None:
        return
    start, end, mean = found
    tz = ZoneInfo(get_settings().timezone)
    message = (
        f"{start.astimezone(tz):%H:%M}–{end.astimezone(tz):%H:%M}, {mean * 100:.0f} öre/kWh "
        f"(the day's average: {average(slots) * 100:.0f} öre). Spot price, without fees and tax."
    )
    if alerts.push(session, "Cheapest 3 hours tomorrow", message, "zap"):
        sent.value = day.isoformat()
        session.add(sent)
        session.commit()
