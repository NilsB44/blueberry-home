import httpx
import pytest

from app.modules.economy import logos

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 20


@pytest.fixture
def icons(monkeypatch):
    asked: list[str] = []
    answers = {
        "avanza.se": (200, PNG),
        "nologo.se": (404, PNG),
        "evil.se": (200, b"<svg onload=x>"),
    }

    def handle(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "icons.duckduckgo.com"
        domain = request.url.path.removeprefix("/ip3/").removesuffix(".ico")
        asked.append(domain)
        code, body = answers[domain]
        return httpx.Response(code, content=body)

    monkeypatch.setattr(
        logos, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(handle))
    )
    return asked


def test_fetches_a_logo_once_and_caches_it(admin_client, icons):
    for _ in range(2):
        r = admin_client.get("/api/economy/logo/avanza.se")
        assert r.status_code == 200
        assert r.headers["content-type"] == "image/png"
        assert r.content == PNG
    assert icons == ["avanza.se"]


@pytest.mark.parametrize("domain", ["nologo.se", "evil.se"])
def test_no_logo_or_not_a_raster_image_is_404(admin_client, icons, domain):
    assert admin_client.get(f"/api/economy/logo/{domain}").status_code == 404


@pytest.mark.parametrize(
    "domain", ["localhost", "a..se", "Avanza.se", "-x.se", "1.2.3.4", "x.se%2F..%2F"]
)
def test_rejects_anything_but_a_plain_domain_without_asking(admin_client, icons, domain):
    assert admin_client.get(f"/api/economy/logo/{domain}").status_code == 404
    assert icons == []


def test_needs_a_login(client):
    assert client.get("/api/economy/logo/avanza.se").status_code == 401


def test_icons_round_trip(admin_client):
    e = admin_client.get("/api/economy").json()
    e["accounts"] = [{"name": "Avanza", "kind": "investment", "balance": 1, "icon": "avanza.se"}]
    e["subscriptions"] = [{"name": "Phone", "price": 99, "period": "month", "icon": "📱"}]
    assert admin_client.put("/api/economy", json=e).status_code == 200
    e = admin_client.get("/api/economy").json()
    assert e["accounts"][0]["icon"] == "avanza.se"
    assert e["subscriptions"][0]["icon"] == "📱"
