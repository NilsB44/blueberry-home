"""Books on a Goodreads "read" shelf, from the shelf widget of a public profile.

Goodreads closed its API to new developers in 2020 and retired the shelf RSS feeds in October
2026. The widget it offers for blogs still needs no login. It lists titles but no read dates,
so a goal counts the books that appear on the shelf after it was set. Only the profile's number
is stored, in the owner's economy.
"""

import html
import re
import time

import httpx

WIDGET = "https://www.goodreads.com/review/custom_widget/{user_id}"
# Newest first, so a book read after a goal was set is always within the list.
NUM_BOOKS = 200
# Asked at most this often, so opening the goals page doesn't hammer Goodreads.
TTL = 3600

_cache: dict[str, tuple[float, list[str]]] = {}


class GoodreadsError(Exception):
    """Why the shelf couldn't be read, in words for the goals page."""


def parse(script: str) -> list[str] | None:
    """The book titles in the widget, or None when the answer isn't a widget.

    The widget is a script that writes HTML held in a quoted string, one book per container."""
    m = re.search(r"var widget_code = '((?:\\.|[^'\\])*)'", script)
    if not m:
        return None
    page = re.sub(r"\\(.)", lambda c: "\n" if c.group(1) == "n" else c.group(1), m.group(1))
    titles = []
    for book in page.split('class="gr_custom_book_container')[1:]:
        t = re.search(r'title="([^"]*)"', book)
        if t:
            titles.append(html.unescape(t.group(1)).strip()[:200])
    return titles


def books_read(client: httpx.Client, user_id: str) -> list[str]:
    """The titles on the read shelf, most recently read first, cached for an hour."""
    cached = _cache.get(user_id)
    if cached and time.monotonic() - cached[0] < TTL:
        return cached[1]
    params = {
        "shelf": "read",
        "num_books": NUM_BOOKS,
        "sort": "date_read",
        "order": "d",
        # Goodreads keeps a widget's books by this id, so a new one gets a fresh list.
        "widget_id": f"read-{int(time.time())}",
    }
    try:
        resp = client.get(WIDGET.format(user_id=user_id), params=params)
    except httpx.HTTPError as e:
        raise GoodreadsError("Couldn't reach Goodreads; try again in a while.") from e
    if resp.url.host != "www.goodreads.com":
        raise GoodreadsError("Goodreads sent the shelf somewhere else; is the profile public?")
    if resp.status_code == 404:
        raise GoodreadsError(f"Goodreads has no profile {user_id}; paste your profile link again.")
    if resp.status_code != 200:
        raise GoodreadsError(f"Goodreads answered {resp.status_code}; try again in a while.")
    titles = parse(resp.text)
    if titles is None:
        raise GoodreadsError(
            "Goodreads sent a page instead of your shelf. On Goodreads: Settings → Privacy → "
            "Profile → visible to anyone."
        )
    _cache[user_id] = (time.monotonic(), titles)
    return titles


def make_client() -> httpx.Client:
    # Redirects are followed, but only within goodreads.com (checked above).
    return httpx.Client(
        timeout=15,
        follow_redirects=True,
        max_redirects=3,
        headers={"User-Agent": "Mozilla/5.0 (compatible; BlueberryHome shelf reader)"},
    )
