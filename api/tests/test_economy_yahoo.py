import time

import httpx
import pytest

from app.modules.economy import yahoo

COR = {
    "symbol": "COR",
    "quoteType": "EQUITY",
    "longname": "Cencora, Inc.",
    "sector": "Healthcare",
    "exchange": "NYQ",
}


class Yahoo:
    """Yahoo Finance's search and chart, as the hub sees them."""

    def __init__(self):
        self.status = 200
        self.quotes = [{"symbol": "NEWS", "quoteType": "NEWS"}, COR]
        now = time.time()
        self.dividends = {
            "a": {"amount": 1.0, "date": now - 30 * 86400},
            "b": {"amount": 1.5, "date": now - 200 * 86400},
            "old": {"amount": 9.0, "date": now - 400 * 86400},
        }
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        assert request.url.host == "query2.finance.yahoo.com"
        if self.status != 200:
            return httpx.Response(self.status, text="nope")
        if request.url.path.endswith("/search"):
            return httpx.Response(200, json={"quotes": self.quotes})
        meta = {
            "symbol": "COR",
            "regularMarketPrice": 250.0,
            "longName": "Cencora, Inc.",
            "currency": "USD",
        }
        result = {"meta": meta, "events": {"dividends": self.dividends}}
        return httpx.Response(200, json={"chart": {"result": [result], "error": None}})


@pytest.fixture
def world(monkeypatch):
    w = Yahoo()
    monkeypatch.setattr(
        yahoo, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(w.handle))
    )
    return w


def test_finds_a_holding_by_name_with_its_sector_and_last_years_dividends(admin_client, world):
    r = admin_client.post("/api/economy/lookup", json={"name": "Cencora"})
    assert r.status_code == 200
    assert r.json() == {
        "symbol": "COR",
        "name": "Cencora, Inc.",
        "type": "Stock",
        "sector": "Health care",
        "region": "North America",
        "dividend_pct": 1.0,
        "currency": "USD",
        "month": "",
    }
    assert world.requests[0].url.params["q"] == "Cencora"
    assert world.requests[1].url.path == "/v8/finance/chart/COR"


def test_a_symbol_given_is_used_as_is(admin_client, world):
    world.quotes = [{"symbol": "COR-X", "quoteType": "EQUITY"}, COR]
    r = admin_client.post("/api/economy/lookup", json={"name": "Cencora", "symbol": "COR"})
    assert r.json()["symbol"] == "COR" and r.json()["sector"] == "Health care"


def test_the_region_comes_from_where_it_trades():
    assert yahoo.region("VOLV-B.ST", "EQUITY") == "Sweden"
    assert yahoo.region("VIE.PA", "EQUITY") == "Europe"
    assert yahoo.region("NOKIA.HE", "EQUITY") == "Nordics"
    assert yahoo.region("COR", "EQUITY") == "North America"
    assert yahoo.region("BTC-USD", "CRYPTOCURRENCY") == ""
    assert yahoo.region("X.XX", "EQUITY") == ""


def test_says_why_when_yahoo_fails_or_finds_nothing(admin_client, world):
    world.quotes = []
    r = admin_client.post("/api/economy/lookup", json={"name": "Nothing"})
    assert r.status_code == 502 and "found nothing" in r.json()["detail"]
    world.status = 429
    r = admin_client.post("/api/economy/lookup", json={"name": "Cencora"})
    assert r.status_code == 502 and "didn't answer" in r.json()["detail"]


def test_only_the_owner_can_look_up(client, world):
    assert client.post("/api/economy/lookup", json={"name": "Cencora"}).status_code in (401, 403)
    assert not world.requests


def test_found_round_trips_on_a_holding(admin_client):
    found = {"symbol": "COR", "name": "Cencora", "sector": "Health care", "dividend_pct": 1.0}
    holding = {"name": "Cencora", "epic": "UA.D.COR.DAILY.IP", "quantity": 1, "yahoo": "COR"}
    put = admin_client.put("/api/economy", json={"holdings": [holding | {"found": found}]})
    assert put.status_code == 200
    saved = admin_client.get("/api/economy").json()["holdings"][0]
    assert saved["yahoo"] == "COR" and saved["found"]["dividend_pct"] == 1.0
    bad = holding | {"yahoo": "no spaces"}
    assert admin_client.put("/api/economy", json={"holdings": [bad]}).status_code == 422


def test_a_symbol_that_could_change_the_url_is_refused(world):
    world.quotes = [{"symbol": "../../v1/x", "quoteType": "EQUITY"}]
    with pytest.raises(yahoo.YahooError):
        yahoo.look_up("Anything")
    assert all(r.url.path.endswith("/search") for r in world.requests)
