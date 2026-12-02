"""Books read, from the RSS feed of a Goodreads "read" shelf.

Goodreads closed its API to new developers in 2020, but a public profile's shelves still have
RSS feeds that need no login. Only the profile's number is stored, in the owner's economy.
"""

import html
import re
import time
from datetime import date
from email.utils import parsedate_to_datetime

import httpx
from pydantic import BaseModel

FEED = "https://www.goodreads.com/review/list_rss/{user_id}"
# A page of the feed holds up to 100 books; this many pages covers any shelf worth counting.
MAX_PAGES = 10
# Asked at most this often, so opening the goals page doesn't hammer Goodreads.
TTL = 3600


class Book(BaseModel):
    title: str
    read: date | None


_cache: dict[str, tuple[float, list[Book]]] = {}


class GoodreadsError(Exception):
    """Why the shelf couldn't be read, in words for the goals page."""


def _tag(item: str, name: str) -> str:
    m = re.search(rf"<{name}>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</{name}>", item, re.S)
    return html.unescape(m.group(1)).strip() if m else ""


def parse(xml: str) -> list[Book]:
    """The books in one page of the feed, with the day each was read (None: not entered).

    Read with patterns rather than an XML parser, so an HTML entity in a book's description
    can't make the whole shelf unreadable."""
    books = []
    for item in re.findall(r"<item>(.*?)</item>", xml, re.S):
        raw = _tag(item, "user_read_at")
        try:
            read = parsedate_to_datetime(raw).date() if raw else None
        except (TypeError, ValueError):
            read = None
        books.append(Book(title=_tag(item, "title")[:200], read=read))
    return books


def _page(client: httpx.Client, user_id: str, page: int) -> str:
    try:
        resp = client.get(FEED.format(user_id=user_id), params={"shelf": "read", "page": page})
    except httpx.HTTPError as e:
        raise GoodreadsError("Couldn't reach Goodreads; try again in a while.") from e
    if resp.url.host != "www.goodreads.com":
        raise GoodreadsError("Goodreads sent the shelf somewhere else; is the profile public?")
    if resp.status_code == 404:
        raise GoodreadsError(f"Goodreads has no profile {user_id}; paste your profile link again.")
    if resp.status_code != 200:
        raise GoodreadsError(f"Goodreads answered {resp.status_code}; is the profile public?")
    if "<rss" not in resp.text[:2000]:
        raise GoodreadsError(
            "Goodreads sent a page instead of your shelf, so the profile is probably private. "
            "On Goodreads: Settings → Privacy → Who can view my profile → anyone."
        )
    return resp.text


def books_read(client: httpx.Client, user_id: str) -> list[Book]:
    """Every book on the read shelf, cached for an hour."""
    cached = _cache.get(user_id)
    if cached and time.monotonic() - cached[0] < TTL:
        return cached[1]
    books: list[Book] = []
    for page in range(1, MAX_PAGES + 1):
        found = parse(_page(client, user_id, page))
        books += found
        if len(found) < 100:
            break
    _cache[user_id] = (time.monotonic(), books)
    return books


def make_client() -> httpx.Client:
    # Goodreads moves feeds between addresses, so redirects are followed, but only within
    # goodreads.com (checked above). It turns away clients that don't look like a feed reader.
    return httpx.Client(
        timeout=15,
        follow_redirects=True,
        max_redirects=3,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; BlueberryHome feed reader)",
            "Accept": "application/rss+xml, application/xml;q=0.9, */*;q=0.5",
        },
    )
