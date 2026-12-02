from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter
from pydantic import BaseModel
from sqlmodel import select

from app.auth.deps import CurrentUser, DbSession
from app.config import get_settings
from app.modules.economy.models import MarketPrice
from app.modules.electricity import prices
from app.modules.electricity.prices import Slot

router = APIRouter(prefix="/api/electricity", tags=["electricity"])

MONTH = timedelta(days=30)


class Electricity(BaseModel):
    zone: str
    today: list[Slot]
    # Empty until published, around 13:00.
    tomorrow: list[Slot]
    # SEK per kWh, spot only: the stored daily averages of the last 30 days, else today's.
    month_average: float | None
    error: str = ""


@router.get("")
def get_electricity(_: CurrentUser, db: DbSession) -> Electricity:
    today = datetime.now(ZoneInfo(get_settings().timezone)).date()
    out = Electricity(zone=prices.zone(), today=[], tomorrow=[], month_average=None)
    try:
        with prices.make_client() as client:
            out.today = prices.fetch_day(client, today)
            out.tomorrow = prices.fetch_day(client, today + timedelta(days=1))
    except (httpx.HTTPError, ValueError) as e:
        out.error = f"Couldn't read the prices ({type(e).__name__})."
    out.month_average = _month_average(db, today) or prices.average(out.today)
    return out


def _month_average(db: DbSession, today: date) -> float | None:
    rows = db.exec(
        select(MarketPrice.price).where(
            MarketPrice.epic == prices.series_name(), MarketPrice.day > today - MONTH
        )
    ).all()
    return sum(rows) / len(rows) if rows else None
