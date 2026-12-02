from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlmodel import Session, select

from app import db as db_module
from app.modules.economy import prices as evening
from app.modules.economy.models import MarketPrice
from app.modules.electricity import prices


def day_file(start: str, *sek: float) -> list[dict]:
    return [
        {
            "SEK_per_kWh": p,
            "EUR_per_kWh": p / 11,
            "EXR": 11,
            "time_start": f"{start}T{h:02}:00:00+01:00",
        }
        for h, p in enumerate(sek)
    ]


class FakeElpris:
    def __init__(self) -> None:
        self.days: dict[str, list[dict]] = {}
        self.requests: list[str] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request.url.path)
        name = request.url.path.rsplit("/", 2)
        key = f"{name[-2]}-{name[-1].removesuffix('_SE3.json')}"
        if key not in self.days:
            return httpx.Response(404)
        return httpx.Response(200, json=self.days[key])


@pytest.fixture
def elpris(monkeypatch):
    fake = FakeElpris()
    monkeypatch.setattr(
        prices, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(fake.handle))
    )
    return fake


def test_today_and_tomorrow_once_published(admin_client, elpris):
    today = datetime.now(ZoneInfo("Europe/Stockholm")).date()
    elpris.days[today.isoformat()] = day_file(today.isoformat(), 0.5, 1.5)
    r = admin_client.get("/api/electricity").json()
    assert r["zone"] == "SE3"
    assert [s["sek"] for s in r["today"]] == [0.5, 1.5]
    # Tomorrow's aren't out yet, and nothing is stored: today's average stands in for the month.
    assert r["tomorrow"] == [] and r["month_average"] == 1.0
    # Today's are kept; tomorrow's are asked again until they come.
    admin_client.get("/api/electricity")
    assert len(elpris.requests) == 3
    assert elpris.requests[0].endswith(f"/{today:%Y}/{today:%m-%d}_SE3.json")


def test_an_unreachable_source_says_so(admin_client, monkeypatch):
    def down(request):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(
        prices, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(down))
    )
    r = admin_client.get("/api/electricity").json()
    assert r["today"] == [] and r["month_average"] is None
    assert "Couldn't read" in r["error"]


def test_the_evening_stores_the_days_average_for_the_month(admin_client, elpris):
    elpris.days["2026-12-01"] = day_file("2026-12-01", 0.2, 0.4)
    with prices.make_client() as client:
        evening.tick(client, datetime(2026, 12, 1, 21, 30, tzinfo=UTC))
    with Session(db_module.get_engine()) as s:
        rows = s.exec(select(MarketPrice)).all()
    assert [(r.day, r.epic, round(r.price, 6)) for r in rows] == [
        (date(2026, 12, 1), "ELPRIS.SE3", 0.3)
    ]
