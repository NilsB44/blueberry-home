"""Reads the owner's total OKX balance with a read-only API key, in SEK, when asked.

OKX values everything in USD; the USD to SEK rate comes from the ECB (via Frankfurter, no key).
The key is refused unless OKX reports it as read-only, so a leaked .env can't trade or withdraw.
Errors name what went wrong but never echo secrets or OKX's raw answers.
"""

import base64
import hashlib
import hmac
import math
from datetime import UTC, datetime

import httpx

from app.config import get_settings

VALUATION = "/api/v5/asset/asset-valuation?ccy=USD"
ACCOUNT_CONFIG = "/api/v5/account/config"
MISSING = "Add a read-only OKX API key to the hub's .env (see docs/economy.md)."


class OkxError(Exception):
    """A short reason safe to show the owner."""


def configured() -> bool:
    s = get_settings()
    return bool(
        s.okx_api_key.get_secret_value()
        and s.okx_secret_key.get_secret_value()
        and s.okx_passphrase.get_secret_value()
    )


def make_client() -> httpx.Client:
    return httpx.Client(timeout=15, follow_redirects=False)


def sign(timestamp: str, method: str, path: str, secret: str) -> str:
    """OKX's signature: base64(HMAC-SHA256(timestamp + METHOD + path, secret))."""
    mac = hmac.new(secret.encode(), f"{timestamp}{method}{path}".encode(), hashlib.sha256)
    return base64.b64encode(mac.digest()).decode()


def _okx_get(client: httpx.Client, path: str) -> list[dict]:
    s = get_settings()
    ts = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    headers = {
        "OK-ACCESS-KEY": s.okx_api_key.get_secret_value(),
        "OK-ACCESS-SIGN": sign(ts, "GET", path, s.okx_secret_key.get_secret_value()),
        "OK-ACCESS-TIMESTAMP": ts,
        "OK-ACCESS-PASSPHRASE": s.okx_passphrase.get_secret_value(),
    }
    try:
        resp = client.get(f"{s.okx_base_url}{path}", headers=headers)
        body = resp.json()
    except (httpx.HTTPError, ValueError) as e:
        raise OkxError("Couldn't reach OKX") from e
    code = str(body.get("code", "")) if isinstance(body, dict) else ""
    if resp.status_code != 200 or code != "0":
        # OKX's error code only (e.g. 50113 bad signature, 50110 IP not allowed), never its text.
        raise OkxError(f"OKX refused the request (code {code[:10] or resp.status_code})")
    data = body.get("data")
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        raise OkxError("OKX sent an unexpected answer")
    return data


def _usd_sek(client: httpx.Client) -> float:
    try:
        resp = client.get(get_settings().fx_url, params={"base": "USD", "symbols": "SEK"})
        resp.raise_for_status()
        rate = float(resp.json()["rates"]["SEK"])
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
        raise OkxError("Couldn't get the USD to SEK rate") from e
    if not 1 < rate < 100:
        raise OkxError("The USD to SEK rate looks wrong")
    return rate


def balance() -> dict[str, float]:
    """The total across all OKX accounts, in USD and SEK."""
    if not configured():
        raise OkxError(MISSING)
    with make_client() as client:
        perm = str(_okx_get(client, ACCOUNT_CONFIG)[0].get("perm", ""))
        if perm != "read_only":
            raise OkxError("This OKX key can trade or withdraw. Make a read-only key instead.")
        try:
            usd = float(_okx_get(client, VALUATION)[0]["totalBal"])
        except (KeyError, ValueError, TypeError) as e:
            raise OkxError("OKX sent an unexpected answer") from e
        if not math.isfinite(usd) or usd < 0:
            raise OkxError("OKX sent an unexpected answer")
        rate = _usd_sek(client)
    return {"usd": round(usd, 2), "sek": round(usd * rate, 2), "usd_sek": rate}
