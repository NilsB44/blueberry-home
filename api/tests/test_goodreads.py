import httpx
import pytest

from app.modules.economy import goodreads


def book(title: str) -> str:
    # As the widget writes it: HTML inside a quoted script string, quotes and slashes escaped.
    return (
        r"<div class=\"gr_custom_each_container_\">\n"
        r"<div class=\"gr_custom_book_container_\">"
        rf"<a title=\"{title}\" href=\"https:\/\/www.goodreads.com\/review\/show\/1\">"
        r"<img alt=\"x\" src=\"https:\/\/i.gr-assets.com\/1._SY75_.jpg\" \/><\/a><\/div>\n"
        r"<\/div>\n"
    )


def widget(*books: str) -> str:
    return (
        '  var widget_code = \'<div class=\\"gr_custom_container_\\">'
        + "".join(books)
        + "<\\/div>';\n  var widget_div = document.getElementById('gr_custom_widget_');\n"
    )


SHELF = widget(book("Atomic Habits"), book("Dune"), book("Tom &amp; Jerry: It\\'s on"))


@pytest.fixture
def shelf(monkeypatch):
    asked = []

    def handle(request: httpx.Request) -> httpx.Response:
        asked.append(request.url)
        return httpx.Response(200, text=SHELF)

    answering(monkeypatch, handle)
    return asked


def answering(monkeypatch, handle):
    goodreads._cache.clear()
    monkeypatch.setattr(
        goodreads,
        "make_client",
        lambda: httpx.Client(transport=httpx.MockTransport(handle), follow_redirects=True),
    )


def test_parses_titles_in_order():
    assert goodreads.parse(SHELF) == ["Atomic Habits", "Dune", "Tom & Jerry: It's on"]
    assert goodreads.parse(widget()) == []
    assert goodreads.parse("<!DOCTYPE html><html>Sign in</html>") is None


def test_lists_the_read_shelf(admin_client, shelf):
    assert admin_client.get("/api/economy/goodreads").json() == {
        "configured": False,
        "titles": [],
    }
    admin_client.put("/api/economy", json={"goodreads_id": "12345678"})
    r = admin_client.get("/api/economy/goodreads").json()
    assert r == {"configured": True, "titles": ["Atomic Habits", "Dune", "Tom & Jerry: It's on"]}
    url = shelf[0]
    assert str(url).startswith("https://www.goodreads.com/review/custom_widget/12345678?")
    assert url.params["shelf"] == "read" and url.params["sort"] == "date_read"
    # Cached: asked once.
    admin_client.get("/api/economy/goodreads")
    assert len(shelf) == 1


def test_only_a_profile_number_is_kept(admin_client):
    bad = {"goodreads_id": "12345678-jane/../../x"}
    assert admin_client.put("/api/economy", json=bad).status_code == 422


@pytest.mark.parametrize(
    ("response", "says"),
    [
        (httpx.Response(404), "no profile 1"),
        (httpx.Response(403), "answered 403"),
        (httpx.Response(200, text="<!DOCTYPE html><html>Sign in</html>"), "Privacy"),
    ],
)
def test_an_unreadable_shelf_says_why(admin_client, monkeypatch, response, says):
    answering(monkeypatch, lambda r: response)
    admin_client.put("/api/economy", json={"goodreads_id": "1"})
    r = admin_client.get("/api/economy/goodreads")
    assert r.status_code == 502 and says in r.json()["detail"]


def test_follows_a_move_within_goodreads_only(admin_client, monkeypatch):
    def moved_to(host):
        def handle(request):
            if request.url.host == "www.goodreads.com" and "moved" not in request.url.path:
                return httpx.Response(301, headers={"location": f"https://{host}/moved"})
            return httpx.Response(200, text=SHELF)

        return handle

    admin_client.put("/api/economy", json={"goodreads_id": "1"})
    answering(monkeypatch, moved_to("www.goodreads.com"))
    assert len(admin_client.get("/api/economy/goodreads").json()["titles"]) == 3
    answering(monkeypatch, moved_to("example.com"))
    assert admin_client.get("/api/economy/goodreads").status_code == 502


def test_only_for_the_owner(client):
    assert client.get("/api/economy/goodreads").status_code == 401
