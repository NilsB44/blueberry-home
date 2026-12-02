from datetime import UTC, date, datetime

import httpx
import pytest
from sqlmodel import Session, select

from app import db as db_module
from app.config import get_settings
from app.modules.economy import prices
from app.modules.economy.models import MarketPrice
from app.modules.trading import watcher

VOLVO = "SE.D.VOLVB.CASH.IP"
BTC = "CS.D.BITCOIN.CFD.IP"
USDSEK = "CS.D.USDSEK.CFD.IP"

HOLDINGS = {
    "accounts": [{"name": "ISK", "kind": "investment", "balance": 0}],
    "holdings": [
        {"name": "Volvo B", "epic": VOLVO, "quantity": 100, "cost": 25000, "account": "ISK"},
        {"name": "Bitcoin", "epic": BTC, "quantity": 0.1, "cost": 60000, "fx_epic": USDSEK},
    ],
}


class FakeIg:
    def __init__(self) -> None:
        self.quotes = {VOLVO: (279.0, 281.0), BTC: (90_000.0, 90_100.0), USDSEK: (10.9, 11.1)}
        self.requests = 0

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/session"):
            return httpx.Response(200, headers={"CST": "c", "X-SECURITY-TOKEN": "t"}, json={})
        self.requests += 1
        asked = request.url.params["epics"].split(",")
        return httpx.Response(
            200,
            json={
                "marketDetails": [
                    {
                        "instrument": {"epic": e},
                        "snapshot": {"bid": self.quotes[e][0], "offer": self.quotes[e][1]},
                    }
                    for e in asked
                    if e in self.quotes
                ]
            },
        )


@pytest.fixture
def ig(monkeypatch):
    fake = FakeIg()
    monkeypatch.setenv("HUB_IG_API_KEY", "key")
    monkeypatch.setenv("HUB_IG_USERNAME", "nils")
    monkeypatch.setenv("HUB_IG_PASSWORD", "pw")
    get_settings.cache_clear()
    monkeypatch.setattr(
        watcher, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(fake.handle))
    )
    return fake


def stored() -> dict[tuple[date, str], float]:
    with Session(db_module.get_engine()) as s:
        return {(r.day, r.epic): r.price for r in s.exec(select(MarketPrice)).all()}


def test_holdings_round_trip_and_are_checked(admin_client):
    assert admin_client.put("/api/economy", json=HOLDINGS).status_code == 200
    saved = admin_client.get("/api/economy").json()["holdings"]
    assert saved[1]["fx_epic"] == USDSEK and saved[1]["scale"] == 1
    bad_epic = {"holdings": [{"name": "X", "epic": "no spaces", "quantity": 1}]}
    assert admin_client.put("/api/economy", json=bad_epic).status_code == 422
    no_scale = {"holdings": [{"name": "X", "epic": VOLVO, "quantity": 1, "scale": 0}]}
    assert admin_client.put("/api/economy", json=no_scale).status_code == 422


def test_check_now_stores_the_mid_of_every_market_in_use(admin_client, ig):
    admin_client.put("/api/economy", json=HOLDINGS)
    r = admin_client.post("/api/economy/prices/check").json()
    assert sorted(r["prices"]) == sorted([VOLVO, BTC, USDSEK])
    assert list(r["prices"][VOLVO].values()) == [280.0]
    assert list(r["prices"][USDSEK].values()) == [11.0]
    assert r["ig_configured"] is True and r["error"] == ""

    # A second check the same day replaces the day's price instead of adding one.
    ig.quotes[VOLVO] = (289.0, 291.0)
    admin_client.post("/api/economy/prices/check")
    assert [p for (_, e), p in stored().items() if e == VOLVO] == [290.0]


def test_check_without_ig_says_so(admin_client):
    admin_client.put("/api/economy", json=HOLDINGS)
    r = admin_client.post("/api/economy/prices/check")
    assert r.status_code == 502
    assert "IG isn't set up" in r.json()["detail"]
    assert admin_client.get("/api/economy/prices").json()["ig_configured"] is False


def test_prices_are_for_the_owner_only(admin_client):
    admin_client.cookies.clear()
    admin_client.post("/api/auth/device")
    assert admin_client.get("/api/economy/prices").status_code == 403
    assert admin_client.post("/api/economy/prices/check").status_code == 403


def test_the_evening_check_runs_once_a_day(admin_client, ig):
    admin_client.put("/api/economy", json=HOLDINGS)
    # 21:00 in Stockholm: too early.
    with watcher.make_client() as client:
        prices.tick(client, datetime(2026, 12, 2, 20, 0, tzinfo=UTC))
    assert ig.requests == 0
    with watcher.make_client() as client:
        prices.tick(client, datetime(2026, 12, 2, 21, 30, tzinfo=UTC))
        prices.tick(client, datetime(2026, 12, 2, 22, 30, tzinfo=UTC))
    assert ig.requests == 1
    assert stored()[(date(2026, 12, 2), BTC)] == 90_050.0
    with watcher.make_client() as client:
        prices.tick(client, datetime(2026, 12, 3, 21, 30, tzinfo=UTC))
    assert ig.requests == 2


def test_no_holdings_means_no_request(admin_client, ig):
    with watcher.make_client() as client:
        prices.tick(client, datetime(2026, 12, 2, 21, 30, tzinfo=UTC))
    assert ig.requests == 0
