import base64
import hashlib
import hmac

import httpx
import pytest

from app.config import get_settings
from app.modules.economy import okx


class World:
    """OKX and the ECB rate, as the hub sees them."""

    def __init__(self):
        self.perm = "read_only"
        self.total = "1000.5"
        self.okx_code = "0"
        self.requests: list[httpx.Request] = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.host == "api.frankfurter.dev":
            return httpx.Response(200, json={"base": "USD", "rates": {"SEK": 10.0}})
        assert request.url.host == "eea.okx.com"
        if self.okx_code != "0":
            return httpx.Response(
                401, json={"code": self.okx_code, "msg": "secret text", "data": []}
            )
        if request.url.path == "/api/v5/account/config":
            return httpx.Response(200, json={"code": "0", "data": [{"perm": self.perm}]})
        return httpx.Response(200, json={"code": "0", "data": [{"totalBal": self.total}]})


@pytest.fixture
def world(monkeypatch):
    w = World()
    monkeypatch.setenv("HUB_OKX_API_KEY", "key-123")
    monkeypatch.setenv("HUB_OKX_SECRET_KEY", "shh")
    monkeypatch.setenv("HUB_OKX_PASSPHRASE", "pass")
    get_settings.cache_clear()
    monkeypatch.setattr(
        okx, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(w.handle))
    )
    return w


def test_fetches_the_total_in_sek(admin_client, world):
    r = admin_client.post("/api/economy/okx")
    assert r.status_code == 200
    assert r.json() == {"usd": 1000.5, "sek": 10005.0, "usd_sek": 10.0}
    valuation = world.requests[1]
    assert valuation.url.path == "/api/v5/asset/asset-valuation"
    assert valuation.url.params["ccy"] == "USD"
    assert valuation.headers["OK-ACCESS-KEY"] == "key-123"
    assert valuation.headers["OK-ACCESS-PASSPHRASE"] == "pass"


def test_signs_like_okx_documents():
    ts, path = "2020-12-08T09:08:57.715Z", "/api/v5/account/balance?ccy=BTC"
    expected = base64.b64encode(
        hmac.new(b"secret", f"{ts}GET{path}".encode(), hashlib.sha256).digest()
    ).decode()
    assert okx.sign(ts, "GET", path, "secret") == expected


def test_signature_covers_the_query(admin_client, world):
    admin_client.post("/api/economy/okx")
    req = world.requests[1]
    path = f"{req.url.path}?{req.url.query.decode()}"
    ts = req.headers["OK-ACCESS-TIMESTAMP"]
    assert ts.endswith("Z") and len(ts) == 24
    assert req.headers["OK-ACCESS-SIGN"] == okx.sign(ts, "GET", path, "shh")


@pytest.mark.parametrize("perm", ["read_only,trade", "read_only,withdraw", "trade", ""])
def test_refuses_a_key_that_can_do_more_than_read(admin_client, world, perm):
    world.perm = perm
    r = admin_client.post("/api/economy/okx")
    assert r.status_code == 502
    assert "read-only" in r.json()["detail"]
    # Never asked for the balance with it.
    assert len(world.requests) == 1


def test_okx_errors_show_the_code_but_not_okx_text(admin_client, world):
    world.okx_code = "50113"
    r = admin_client.post("/api/economy/okx")
    assert r.status_code == 502
    assert "50113" in r.json()["detail"]
    assert "secret text" not in r.text and "shh" not in r.text


def test_rejects_a_nonsense_balance(admin_client, world):
    world.total = "-5"
    assert admin_client.post("/api/economy/okx").status_code == 502


def test_without_a_key_says_how_to_add_one(admin_client):
    r = admin_client.post("/api/economy/okx")
    assert r.status_code == 503
    assert "docs/economy.md" in r.json()["detail"]


def test_only_for_the_owner(admin_client, world):
    admin_client.cookies.clear()
    admin_client.post("/api/auth/device")
    assert admin_client.post("/api/economy/okx").status_code == 403
    assert world.requests == []


def test_secrets_stay_out_of_settings_repr(world):
    assert "shh" not in repr(get_settings())
