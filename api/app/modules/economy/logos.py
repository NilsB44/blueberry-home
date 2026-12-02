"""A website's small logo (its favicon), for the icons on accounts, subscriptions and earn apps.

Fetched once through DuckDuckGo's icon service and kept in logos_dir, so no brand logos live in
the repository and each site is only asked for once. Only the fixed icon host is ever contacted,
whatever domain is asked for, and only raster images are kept: never SVG, which can carry script.
"""

import re

import httpx

from app.config import get_settings

ICON_URL = "https://icons.duckduckgo.com/ip3/{domain}.ico"
MAX_BYTES = 200_000
# Lowercase host names like avanza.se or worldofwarcraft.blizzard.com.
DOMAIN = re.compile(r"^(?=.{4,100}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")
TYPES = {
    b"\x89PNG": "image/png",
    b"\x00\x00\x01\x00": "image/x-icon",
    b"\xff\xd8\xff": "image/jpeg",
    b"GIF8": "image/gif",
    b"RIFF": "image/webp",
}


def make_client() -> httpx.Client:
    return httpx.Client(timeout=10, follow_redirects=False)


def media_type(data: bytes) -> str | None:
    return next((t for magic, t in TYPES.items() if data.startswith(magic)), None)


def logo(domain: str) -> tuple[bytes, str] | None:
    """The logo's bytes and media type, or None when the domain is invalid or has no logo."""
    if not DOMAIN.match(domain):
        return None
    path = get_settings().logos_dir / domain
    if path.is_file():
        data = path.read_bytes()
        return (data, t) if (t := media_type(data)) else None
    try:
        with make_client() as client:
            resp = client.get(ICON_URL.format(domain=domain))
    except httpx.HTTPError:
        return None
    data = resp.content
    # DuckDuckGo answers 404 with a placeholder when it has no icon for the site.
    if resp.status_code != 200 or len(data) > MAX_BYTES or not (t := media_type(data)):
        return None
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return data, t
