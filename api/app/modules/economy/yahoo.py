"""What a holding is, from Yahoo Finance: its symbol, kind, sector and dividend yield; and the
daily price of a holding IG doesn't have (see prices.py).

Yahoo has no official API; these are the open endpoints its own site uses, with no key or
cookie. They can change without notice: then a lookup fails with a short reason and the holding
keeps what it had. The web app asks once a month per holding, and the price check once per
holding without an IG market at each of its check times, so this is a few calls a day.
"""

import math
import re
import time
from urllib.parse import quote as escape

import httpx

SEARCH = "https://query2.finance.yahoo.com/v1/finance/search"
CHART = "https://query2.finance.yahoo.com/v8/finance/chart/"
# A symbol, like COR or VOLV-B.ST: nothing that could change the path of the URL it goes in.
SYMBOL = re.compile(r"[A-Za-z0-9.^=_-]{1,24}")
# Yahoo turns away clients without a browser-like name.
HEADERS = {"User-Agent": "Mozilla/5.0"}
KINDS = {
    "EQUITY": "Stock",
    "ETF": "ETF",
    "MUTUALFUND": "Fund",
    "CRYPTOCURRENCY": "Crypto",
    "INDEX": "Index",
}
# Yahoo's sector names, as the analysis tab's lists name them.
SECTORS = {
    "Technology": "Technology",
    "Healthcare": "Health care",
    "Financial Services": "Financials",
    "Industrials": "Industrials",
    "Consumer Cyclical": "Consumer discretionary",
    "Consumer Defensive": "Consumer staples",
    "Communication Services": "Communication services",
    "Energy": "Energy",
    "Basic Materials": "Materials",
    "Utilities": "Utilities",
    "Real Estate": "Real estate",
}


# Where a share trades, from its symbol's ending (Yahoo's exchange suffix), as the analysis tab's
# regions name them. A share with no ending trades in the US.
REGIONS = {
    "ST": "Sweden",
    **dict.fromkeys(("HE", "CO", "OL", "IC"), "Nordics"),
    **dict.fromkeys(
        ("PA", "DE", "F", "AS", "BR", "MI", "MC", "L", "SW", "VI", "LS", "IR", "WA"), "Europe"
    ),
    **dict.fromkeys(("TO", "V", "NE"), "North America"),
    **dict.fromkeys(("T", "HK", "SS", "SZ", "KS", "TW", "SI"), "Asia"),
}


def region(symbol: str, kind: str) -> str:
    """Where a stock or ETF trades, like Sweden for VOLV-B.ST; "" when it can't be told."""
    if kind not in ("EQUITY", "ETF"):
        return ""
    _, dot, suffix = symbol.rpartition(".")
    return REGIONS.get(suffix.upper(), "") if dot else "North America"


class YahooError(Exception):
    """A short reason safe to show the owner."""


def make_client() -> httpx.Client:
    return httpx.Client(timeout=15, follow_redirects=False, headers=HEADERS)


def _get(client: httpx.Client, url: str, params: dict) -> dict:
    try:
        r = client.get(url, params=params)
        r.raise_for_status()
        return r.json()
    except (httpx.HTTPError, ValueError) as e:
        raise YahooError(f"Yahoo Finance didn't answer ({type(e).__name__}).") from e


def find(client: httpx.Client, name: str) -> dict:
    """Yahoo's best match for a name, like Cencora."""
    data = _get(client, SEARCH, {"q": name, "quotesCount": 5, "newsCount": 0})
    quotes = [
        q for q in data.get("quotes") or [] if q.get("symbol") and q.get("quoteType") in KINDS
    ]
    if not quotes:
        raise YahooError(f"Yahoo Finance found nothing called {name}.")
    return quotes[0]


def _chart(client: httpx.Client, symbol: str, params: dict) -> tuple[dict, dict, float]:
    """Yahoo's chart for a symbol: the result, its meta, and today's price."""
    if not SYMBOL.fullmatch(symbol) or symbol.strip(".") == "":
        raise YahooError(f"{symbol[:24]!r} isn't a Yahoo Finance symbol.")
    data = _get(client, CHART + escape(symbol, safe=""), params)
    result = ((data.get("chart") or {}).get("result") or [None])[0]
    if not result:
        raise YahooError(f"Yahoo Finance has no prices for {symbol}.")
    meta = result.get("meta") or {}
    price = meta.get("regularMarketPrice")
    if not isinstance(price, int | float) or not price > 0 or not math.isfinite(price):
        raise YahooError(f"Yahoo Finance has no price for {symbol}.")
    return result, meta, float(price)


def dividend_pct(client: httpx.Client, symbol: str) -> tuple[float, str, str]:
    """The last year's dividends as % of today's price, Yahoo's name for it, and its currency."""
    result, meta, price = _chart(
        client, symbol, {"range": "1y", "interval": "1mo", "events": "div"}
    )
    year_ago = time.time() - 365 * 86400
    paid = sum(
        d.get("amount") or 0
        for d in ((result.get("events") or {}).get("dividends") or {}).values()
        if (d.get("date") or 0) >= year_ago
    )
    pct = paid / price * 100
    name = meta.get("longName") or meta.get("shortName") or symbol
    return (round(pct, 2) if math.isfinite(pct) else 0.0), name, str(meta.get("currency") or "")


def prices(symbols: list[str]) -> tuple[dict[str, float], list[str]]:
    """Today's price per symbol, in its own currency, and why Yahoo gave none for the others."""
    found, why = {}, []
    with make_client() as client:
        for symbol in symbols:
            try:
                found[symbol] = _chart(client, symbol, {"range": "1d", "interval": "1d"})[2]
            except YahooError as e:
                why.append(str(e))
    return found, why


def look_up(name: str, symbol: str = "") -> dict:
    """A holding's symbol, Yahoo's name for it, type, sector, region, dividend yield and
    currency. With a
    symbol, that one; otherwise Yahoo's best match for the name."""
    with make_client() as client:
        quote = {} if symbol else find(client, name)
        symbol = symbol or quote["symbol"]
        if not quote:
            # The search knows the type and sector; ask it for the symbol itself.
            quote = next(
                (
                    q
                    for q in _get(client, SEARCH, {"q": symbol, "newsCount": 0}).get("quotes") or []
                    if q.get("symbol") == symbol
                ),
                {},
            )
        pct, yahoo_name, currency = dividend_pct(client, symbol)
    return {
        "symbol": symbol,
        "name": quote.get("longname") or quote.get("shortname") or yahoo_name,
        "type": KINDS.get(quote.get("quoteType", ""), ""),
        "sector": SECTORS.get(quote.get("sector", ""), ""),
        "region": region(symbol, quote.get("quoteType", "")),
        "dividend_pct": pct,
        "currency": currency[:8],
    }
