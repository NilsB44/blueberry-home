"""Electricity spot prices for the hub's zone, from elprisetjustnu.se (free, no key; Nord Pool's
day-ahead prices in SEK, without VAT, taxes or grid fees). Tomorrow's are published around 13:00.

Read when a page asks, and kept in memory per day, since a day's prices never change once
published. Each evening the day's average is also stored with the holdings' prices, so the costs
page can price the Pi's power over the last month."""

import logging
import threading
from datetime import date, datetime, timedelta

import httpx
from pydantic import BaseModel
from sqlmodel import Session

from app.config import get_settings
from app.modules.economy.models import MarketPrice

log = logging.getLogger(__name__)

URL = "https://www.elprisetjustnu.se/api/v1/prices/{d:%Y}/{d:%m-%d}_{zone}.json"
MAX_BYTES = 200_000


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
