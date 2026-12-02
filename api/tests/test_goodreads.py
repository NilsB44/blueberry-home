from datetime import date

import httpx
import pytest

from app.modules.economy import goodreads

THIS_YEAR = date.today().year


def item(title: str, read: str) -> str:
    return f"<item><title>{title}</title><user_read_at>{read}</user_read_at></item>"


def feed(*items: str) -> str:
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{"".join(items)}</channel></rss>'


SHELF = feed(
    item("Dune", f"Sat, 15 Mar {THIS_YEAR} 00:00:00 -0700"),
    item("Atomic Habits", f"Mon, 02 Jun {THIS_YEAR} 00:00:00 -0700"),
    item("Old book", "Tue, 12 Mar 2019 00:00:00 -0700"),
    item("Never dated", ""),
)


@pytest.fixture
def shelf(monkeypatch):
    asked = []

    def handle(request: httpx.Request) -> httpx.Response:
        asked.append(request.url)
        return httpx.Response(200, text=SHELF)

    goodreads._cache.clear()
    monkeypatch.setattr(
        goodreads, "make_client", lambda: httpx.Client(transport=httpx.MockTransport(handle))
    )
    return asked


def test_parses_titles_and_read_days():
    books = goodreads.parse(SHELF)
    assert [b.title for b in books] == ["Dune", "Atomic Habits", "Old book", "Never dated"]
    assert books[0].read == date(THIS_YEAR, 3, 15) and books[3].read is None


def test_counts_books_read_this_year(admin_client, shelf):
    assert admin_client.get("/api/economy/goodreads").json() == {
        "configured": False,
        "this_year": 0,
        "recent": [],
    }
    admin_client.put("/api/economy", json={"goodreads_id": "196511066"})
    r = admin_client.get("/api/economy/goodreads").json()
    assert r == {"configured": True, "this_year": 2, "recent": ["Atomic Habits", "Dune"]}
    assert str(shelf[0]).startswith("https://www.goodreads.com/review/list_rss/196511066?")
    # Cached: asked once.
    admin_client.get("/api/economy/goodreads")
    assert len(shelf) == 1


def test_only_a_profile_number_is_kept(admin_client):
    bad = {"goodreads_id": "196511066-nils/../../x"}
    assert admin_client.put("/api/economy", json=bad).status_code == 422


def test_a_private_shelf_is_a_clear_error(admin_client, monkeypatch):
    goodreads._cache.clear()
    monkeypatch.setattr(
        goodreads,
        "make_client",
        lambda: httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(404))),
    )
    admin_client.put("/api/economy", json={"goodreads_id": "1"})
    r = admin_client.get("/api/economy/goodreads")
    assert r.status_code == 502 and "public" in r.json()["detail"]


def test_only_for_the_owner(client):
    assert client.get("/api/economy/goodreads").status_code == 401
