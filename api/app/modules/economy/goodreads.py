"""Books read, from the RSS feed of a Goodreads "read" shelf.

Goodreads closed its API to new developers in 2020, but a public profile's shelves still have
RSS feeds that need no login. Only the profile's number is stored, in the owner's economy.
"""

import time
import xml.etree.ElementTree as ET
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


def parse(xml: str) -> list[Book]:
    """The books in one page of the feed, with the day each was read (None: not entered)."""
    books = []
    for item in ET.fromstring(xml).iter("item"):
        raw = (item.findtext("user_read_at") or "").strip()
        try:
            read = parsedate_to_datetime(raw).date() if raw else None
        except (TypeError, ValueError):
            read = None
        books.append(Book(title=(item.findtext("title") or "").strip()[:200], read=read))
    return books


def books_read(client: httpx.Client, user_id: str) -> list[Book]:
    """Every book on the read shelf, cached for an hour."""
    cached = _cache.get(user_id)
    if cached and time.monotonic() - cached[0] < TTL:
        return cached[1]
    books: list[Book] = []
    for page in range(1, MAX_PAGES + 1):
        resp = client.get(FEED.format(user_id=user_id), params={"shelf": "read", "page": page})
        resp.raise_for_status()
        found = parse(resp.text)
        books += found
        if len(found) < 100:
            break
    _cache[user_id] = (time.monotonic(), books)
    return books


def make_client() -> httpx.Client:
    return httpx.Client(timeout=15, follow_redirects=False)
