from datetime import UTC, date, datetime

import httpx
import pytest
from sqlmodel import Session, select

from app import db as db_module
from app.config import get_settings
from app.modules.economy import prices, yahoo
from app.modules.economy.models import MarketPrice
from app.modules.trading import watcher

VOLVO = "SE.D.VOLVB.CASH.IP"
BTC = "CS.D.BITCOIN.CFD.IP"
USDSEK = "CS.D.USDSEK.CFD.IP"

HOLDINGS = {
    "accounts": [{"name": "ISK", "kind": "investment", "balance": 0}],
    "holdings": [
        {"name": "Volvo B", "epic": VOLVO, "quantity": 100, "gav": 250, "account": "ISK"},
        {"name": "Bitcoin", "epic": BTC, "quantity": 0.1, "gav": 60000, "fx_epic": USDSEK},
    ],
}


class FakeIg:
    def __init__(self) -> None:
        self.quotes = {VOLVO: (279.0, 281.0), BTC: (90_000.0, 90_100.0), USDSEK: (10.9, 11.1)}
        self.requests = 0
        # The daily close, for markets whose snapshot has no bid and offer.
        self.closes: dict[str, tuple[float, float]] = {}
        # More snapshot fields per market, like the day's change.
        self.snapshots: dict[str, dict] = {}

    def handle(self, request: httpx.Request) -> httpx.Response:
        if request.url.host == "www.elprisetjustnu.se":
            return httpx.Response(404)
        if request.url.path.endswith("/session"):
            return httpx.Response(200, headers={"CST": "c", "X-SECURITY-TOKEN": "t"}, json={})
        self.requests += 1
        if "/prices/" in request.url.path:
            close = self.closes.get(request.url.path.rsplit("/", 1)[1])
            bar = {"closePrice": {"bid": close[0], "ask": close[1]}} if close else {}
            return httpx.Response(200, json={"prices": [bar] if close else []})
        asked = request.url.params["epics"].split(",")
        return httpx.Response(
            200,
            json={
                "marketDetails": [
                    {
                        "instrument": {"epic": e},
                        "snapshot": {
                            "bid": self.quotes[e][0],
                            "offer": self.quotes[e][1],
                            "marketStatus": "EDITS_ONLY",
                            **self.snapshots.get(e, {}),
                        },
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
    assert saved[1]["market_name"] == ""
    bad_epic = {"holdings": [{"name": "X", "epic": "no spaces", "quantity": 1}]}
    assert admin_client.put("/api/economy", json=bad_epic).status_code == 422
    no_scale = {"holdings": [{"name": "X", "epic": VOLVO, "quantity": 1, "scale": 0}]}
    assert admin_client.put("/api/economy", json=no_scale).status_code == 422


def test_a_fund_valued_by_hand_and_tags_round_trip(admin_client):
    fund = {
        "name": "Global index",
        "epic": "",
        "quantity": 1,
        "value": 52000,
        "type": "Fund",
        "region": "Global",
    }
    account = {
        "name": "Avanza",
        "kind": "investment",
        "balance": 90000,
        "rest": 38000,
        "type": "Cash",
    }
    assert (
        admin_client.put(
            "/api/economy", json={"accounts": [account], "holdings": [fund]}
        ).status_code
        == 200
    )
    saved = admin_client.get("/api/economy").json()
    assert saved["holdings"][0]["value"] == 52000 and saved["holdings"][0]["sector"] == ""
    assert saved["accounts"][0]["rest"] == 38000 and saved["accounts"][0]["type"] == "Cash"
    # A rest not yet worked out stays unset until the web app has every holding's price.
    admin_client.put("/api/economy", json={"accounts": [{**account, "rest": None}]})
    assert admin_client.get("/api/economy").json()["accounts"][0]["rest"] is None
    noted = {"name": "Index fund", "account": "Avanza", "type": "Fund", "value": 52000}
    month = {"month": "2026-12", "balances": {"Avanza": 90000}, "pieces": [noted]}
    assert admin_client.put("/api/economy", json={"history": [month]}).status_code == 200
    assert admin_client.get("/api/economy").json()["history"][0]["pieces"][0]["value"] == 52000
    long_tag = {"holdings": [{**fund, "sector": "x" * 41}]}
    assert admin_client.put("/api/economy", json=long_tag).status_code == 422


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


def test_prices_are_checked_once_at_each_check_time(admin_client, ig):
    admin_client.put("/api/economy", json=HOLDINGS)

    def at(day: int, hour: int, minute: int = 0) -> None:
        with watcher.make_client() as client:
            # December: Stockholm is UTC+1.
            prices.tick(client, datetime(2026, 12, day, hour - 1, minute, tzinfo=UTC))

    at(2, 9, 0)  # Before the first check time.
    assert ig.requests == 0
    at(2, 9, 30)
    at(2, 12)  # Still the 09:30 check: done.
    assert ig.requests == 1
    at(2, 16, 5)
    at(2, 17, 50)
    at(2, 22, 30)
    at(2, 23, 59)
    assert ig.requests == 4
    assert stored()[(date(2026, 12, 2), BTC)] == 90_050.0
    # Starting late runs only the latest missed check.
    at(3, 20)
    assert ig.requests == 5


def test_no_holdings_means_no_ig_request(admin_client, ig):
    with watcher.make_client() as client:
        prices.tick(client, datetime(2026, 12, 2, 21, 30, tzinfo=UTC))
    assert ig.requests == 0


def test_a_big_move_pushes_once_within_its_days(admin_client, ig, monkeypatch):
    pushes = []
    monkeypatch.setattr(
        watcher,
        "send_alert",
        lambda client, session, settings, alert: pushes.append(alert) or alert,
    )
    watched = {**HOLDINGS["holdings"][1], "alert_pct": 10, "alert_days": 7}
    admin_client.put("/api/economy", json={"holdings": [HOLDINGS["holdings"][0], watched]})

    def evening(day: int, btc: float) -> None:
        ig.quotes[BTC] = (btc, btc)
        with watcher.make_client() as client:
            prices.tick(client, datetime(2026, 12, day, 21, 30, tzinfo=UTC))

    evening(1, 80_000)
    evening(5, 85_000)  # +6% on the 1st: quiet
    assert pushes == []
    evening(8, 90_000)  # +12.5% on the 1st
    assert [a.title for a in pushes] == ["Bitcoin up 12.5%"]
    assert "was 80 000" in pushes[0].message
    evening(10, 100_000)  # Still within 7 days of the last push
    assert len(pushes) == 1
    # Compared with the last price 7 days back: the 8th's 90,000.
    evening(16, 70_000)
    assert [a.title for a in pushes] == ["Bitcoin up 12.5%", "Bitcoin down 22.2%"]


def test_a_market_without_a_price_is_named_in_the_error(admin_client, ig):
    admin_client.put("/api/economy", json=HOLDINGS)
    del ig.quotes[BTC]
    r = admin_client.post("/api/economy/prices/check").json()
    # The others are still stored.
    assert r["prices"][BTC] == {} and r["prices"][VOLVO]
    assert r["error"] == f"IG didn't answer for {BTC}"

    # IG knows the market but has no price, e.g. for a share without the data subscription.
    ig.quotes[BTC] = (None, None)
    r = admin_client.post("/api/economy/prices/check").json()
    assert r["error"] == f"IG has no price for {BTC} (market EDITS_ONLY)"

    # A closed market without a bid and offer takes its last daily close instead.
    ig.closes[BTC] = (89_000.0, 89_200.0)
    r = admin_client.post("/api/economy/prices/check").json()
    assert list(r["prices"][BTC].values()) == [89_100.0] and r["error"] == ""
    del ig.closes[BTC]

    # Without a close either (no share data subscription), the day's change gives the last price.
    ig.snapshots[BTC] = {"netChange": 4.5, "percentageChange": 1.5, "high": 310, "low": 290}
    r = admin_client.post("/api/economy/prices/check").json()
    assert r["error"] == "" and list(r["prices"][BTC].values()) == [304.5]
    ig.snapshots[BTC] = {"netChange": 0, "percentageChange": 0, "high": 310, "low": 290}
    r = admin_client.post("/api/economy/prices/check").json()
    assert list(r["prices"][BTC].values()) == [300.0]
    del ig.snapshots[BTC]

    # Fixed: the next check clears the error.
    ig.quotes[BTC] = (90_000.0, 90_100.0)
    assert admin_client.post("/api/economy/prices/check").json()["error"] == ""


@pytest.fixture
def yahoo_prices(monkeypatch):
    """Yahoo Finance's chart: today's price by symbol; a symbol missing has no prices."""
    quotes = {"WM": 215.5}
    asked = []

    def handle(request: httpx.Request) -> httpx.Response:
        symbol = request.url.path.rsplit("/", 1)[1]
        asked.append(symbol)
        if symbol not in quotes:
            return httpx.Response(200, json={"chart": {"result": None}})
        meta = {"regularMarketPrice": quotes[symbol], "currency": "USD"}
        return httpx.Response(200, json={"chart": {"result": [{"meta": meta}]}})

    monkeypatch.setattr(
        yahoo, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(handle))
    )
    return asked


WM = {"name": "Waste Management", "epic": "", "yahoo": "WM", "quantity": 3, "fx_epic": USDSEK}


def test_a_holding_not_on_ig_is_priced_from_yahoo(admin_client, ig, yahoo_prices):
    fund = {"name": "Fund", "epic": "", "quantity": 1, "value": 1000}
    admin_client.put("/api/economy", json={"holdings": [WM, fund, HOLDINGS["holdings"][0]]})
    r = admin_client.post("/api/economy/prices/check").json()
    assert list(r["prices"]["yahoo:WM"].values()) == [215.5]
    # Its currency still comes from IG; a holding with neither a market nor a symbol isn't asked.
    assert list(r["prices"][USDSEK].values()) == [11.0] and r["error"] == ""
    assert yahoo_prices == ["WM"]
    # One Yahoo has no price for is named, and the others are still stored.
    admin_client.put("/api/economy", json={"holdings": [WM, {**WM, "name": "X", "yahoo": "NOPE"}]})
    r = admin_client.post("/api/economy/prices/check").json()
    assert r["error"] == "Yahoo Finance has no prices for NOPE." and r["prices"]["yahoo:WM"]


def test_yahoo_prices_are_checked_without_ig(admin_client, yahoo_prices):
    admin_client.put("/api/economy", json={"holdings": [{**WM, "fx_epic": ""}]})
    # The electricity price is asked for too; it has none here.
    offline = httpx.MockTransport(lambda request: httpx.Response(404))
    with httpx.Client(transport=offline) as client:
        prices.tick(client, datetime(2026, 12, 2, 21, 30, tzinfo=UTC))
        prices.tick(client, datetime(2026, 12, 2, 21, 40, tzinfo=UTC))
    assert stored() == {(date(2026, 12, 2), "yahoo:WM"): 215.5}
    assert yahoo_prices == ["WM"]
