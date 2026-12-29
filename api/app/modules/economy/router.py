"""The owner's economy: accounts and loans, subscriptions, a wishlist checked against
purchase rules, savings goals, and what the earn apps have made (shown on the costs page).

Like the home-screen layout, the web app owns the meaning (net worth, totals, which rules pass);
the API only checks the shape and size and stores it.
"""

import logging
from datetime import date
from typing import Annotated, Literal

import httpx
from fastapi import APIRouter, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlmodel import select

from app.auth.deps import CurrentUser, DbSession, OwnerUser
from app.auth.models import utcnow
from app.modules.economy import goodreads, logos, okx, prices, yahoo
from app.modules.economy.models import EconomyData, MarketPrice
from app.modules.trading import watcher as ig

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/economy", tags=["economy"])

Name = Annotated[str, Field(min_length=1, max_length=60)]
# SEK. Generous, but keeps a typo from becoming a number JSON can't round-trip.
Amount = Annotated[float, Field(ge=-1e12, le=1e12)]
Positive = Annotated[float, Field(ge=0, le=1e12)]
# An emoji, or a website (avanza.se) whose logo is shown instead. None: the default icon.
Icon = Annotated[str, Field(min_length=1, max_length=100)] | None
# A type, sector or region for the analysis tab, from the web app's lists. "": not set.
Tag = Annotated[str, Field(max_length=40)]


class Account(BaseModel):
    name: Name
    # A loan's balance is what is owed, as a positive number; it counts against net worth.
    kind: Literal["cash", "investment", "pension", "property", "loan", "other"]
    balance: Amount
    # Saved into it on the 25th of each month (paid off, for a loan); the web app adds it (or
    # takes it off) for each 25th after since.
    monthly: Positive = 0
    # The day balance was last entered. None: before monthly savings existed.
    since: date | None = None
    icon: Icon = None
    # With holdings counting toward it: the part of the balance they don't cover, so the balance
    # follows their prices. Its tags describe that part. None: worked out by the web app from the
    # balance once its holdings all have a price, so adding one never changes the balance.
    rest: Amount | None = 0
    type: Tag = ""
    sector: Tag = ""
    region: Tag = ""


class Subscription(BaseModel):
    name: Name
    price: Positive
    period: Literal["month", "year"]
    icon: Icon = None


class Rules(BaseModel):
    wait_days: int = Field(default=7, ge=0, le=365)
    # At or above this price the longer wait applies.
    big_price: Positive = 5000
    big_wait_days: int = Field(default=30, ge=0, le=365)
    max_net_worth_pct: float = Field(default=1, ge=0, le=100)
    # 0: not set, so the emergency-fund rule is skipped.
    monthly_expenses: Positive = 0
    emergency_months: float = Field(default=3, ge=0, le=60)
    # After tax. 0: not set, so the hours-of-work rule is skipped.
    hourly_pay: Positive = 0
    max_work_hours: float = Field(default=20, ge=0, le=10_000)
    max_cost_per_use: Positive = 50


class WishItem(BaseModel):
    name: Name
    price: Positive
    added: date
    # How many times you expect to use it, for cost per use. 0: not estimated.
    uses: int = Field(default=0, ge=0, le=1_000_000)
    # The yes/no questions answered so far, by the web app's question id.
    checks: dict[Annotated[str, Field(max_length=32)], bool] = Field(
        default_factory=dict, max_length=50
    )


class EarnedOn(BaseModel):
    """Both earn apps' totals as typed in on a day, for the earnings chart."""

    day: date
    earnapp: Positive = 0
    honeygain: Positive = 0


class Earned(BaseModel):
    """What the earn apps have paid out in all, in USD, typed in from their dashboards."""

    earnapp: Positive = 0
    honeygain: Positive = 0
    # Every time the totals were typed in, oldest first: one a week is 20 years.
    log: list[EarnedOn] = Field(default_factory=list, max_length=1000)


class Goal(BaseModel):
    name: Annotated[str, Field(max_length=60)] = ""
    # net_worth: what the chosen accounts are worth, loans taken off; dividends: SEK a year from
    # them; debt: what is owed on the chosen loans, reached at or below the target.
    # investments: from before accounts could be chosen.
    kind: Literal["net_worth", "investments", "dividends", "debt"]
    target: Positive
    # Account names. Empty: all accounts (all loans, for a debt goal).
    accounts: list[Name] = Field(default_factory=list, max_length=100)
    # Its value when it was set, to measure progress from (a balance can start below zero).
    start: Amount | None = None
    # The day it first reached its target; it then shows under Completed.
    completed: date | None = None


class Growth(BaseModel):
    """The assumptions every goal is projected with."""

    return_pct: float = Field(default=7, ge=-50, le=100)
    dividend_pct: float = Field(default=3, ge=0, le=100)


class NotedPiece(BaseModel):
    """A holding, or an account's part not in its holdings, as it was in a noted month."""

    name: Annotated[str, Field(max_length=80)]
    account: Annotated[str, Field(max_length=60)]
    type: Tag = ""
    sector: Tag = ""
    region: Tag = ""
    value: Amount


class Snapshot(BaseModel):
    """One month's balances, noted by the web app, for each goal's history."""

    month: Annotated[str, Field(pattern=r"^\d{4}-\d{2}$")]
    # Each account's value by name; a loan's is what is owed.
    balances: dict[Name, Amount] = Field(default_factory=dict, max_length=100)
    # What it was all in, for the analysis over time. None: noted before this was kept.
    pieces: list[NotedPiece] | None = Field(default=None, max_length=150)


Epic = Annotated[str, Field(max_length=40, pattern=r"^[A-Za-z0-9._-]*$")]


# Yahoo Finance's symbol for a holding, like COR or VOLV-B.ST.
Symbol = Annotated[str, Field(max_length=24, pattern=r"^[A-Za-z0-9.^=_-]*$")]


class Found(BaseModel):
    """What Yahoo Finance says a holding is (see yahoo.py)."""

    symbol: Symbol
    name: Annotated[str, Field(max_length=100)] = ""
    type: Tag = ""
    sector: Tag = ""
    region: Tag = ""
    # The last year's dividends as % of the price.
    dividend_pct: float = Field(default=0, ge=0, le=100)
    # The currency Yahoo quotes it in, like USD.
    currency: Annotated[str, Field(max_length=8)] = ""
    # The month it was looked up (YYYY-MM), so it is asked again next month.
    month: Annotated[str, Field(max_length=7)] = ""


class Holding(BaseModel):
    """A share, index or coin valued every day from IG's price (see prices.py); without an IG
    market, from Yahoo Finance's price for its symbol; or, when Yahoo has none either (most
    funds), valued by hand."""

    name: Name
    # IG's id for the market, found with the trading page's market search. "": not on IG.
    epic: Epic
    # SEK, typed by hand, for one with neither an epic nor a Yahoo price.
    value: Positive = 0
    # Yahoo Finance's symbol, found by name the first time and correctable; and what it says.
    yahoo: Symbol = ""
    found: Found | None = None
    type: Tag = ""
    sector: Tag = ""
    region: Tag = ""
    # The names IG shows for the market and the currency market, as picked in the search.
    market_name: Annotated[str, Field(max_length=100)] = ""
    fx_name: Annotated[str, Field(max_length=100)] = ""
    quantity: Amount
    # GAV: the average price paid per share, in its currency (see fx_epic). 0: unknown.
    gav: Positive = 0
    # For a market quoted in another currency: IG's market for that currency in SEK, e.g. USD/SEK.
    fx_epic: Epic = ""
    # IG's price times this is the price in the market's currency, e.g. 0.01 for prices in cents.
    scale: float = Field(default=1, gt=0, le=1e6)
    # The account whose balance becomes this holding's value, together with the others naming it.
    account: Annotated[str, Field(max_length=60)] = ""
    # Push to the trading page's ntfy topic when the price moves this many % within alert_days
    # (then quiet for alert_days). 0: no alert.
    alert_pct: float = Field(default=0, ge=0, le=1000)
    alert_days: int = Field(default=7, ge=1, le=365)


class Step(BaseModel):
    name: Name
    done: bool = False


class LifeGoal(BaseModel):
    """A goal outside money, on the goals page: a count towards a target, or a list of steps."""

    name: Name
    area: Literal["learning", "health", "social", "reading", "other"] = "other"
    # The count so far and its target, like books read of 20. Not used when it has steps.
    done: float = Field(default=0, ge=0, le=1e9)
    target: float = Field(default=1, gt=0, le=1e9)
    unit: Annotated[str, Field(max_length=20)] = ""
    steps: list[Step] = Field(default_factory=list, max_length=50)
    # Done is the books on the Goodreads read shelf that aren't in seen, the titles that were
    # there when the goal was first counted. Counted when the goals page opens.
    goodreads: bool = False
    seen: list[Annotated[str, Field(max_length=200)]] | None = Field(default=None, max_length=1000)
    added: date
    deadline: date | None = None
    # The day it was first done; it then shows under Completed.
    completed: date | None = None


class Economy(BaseModel):
    accounts: list[Account] = Field(default_factory=list, max_length=100)
    subscriptions: list[Subscription] = Field(default_factory=list, max_length=200)
    rules: Rules = Field(default_factory=Rules)
    wishlist: list[WishItem] = Field(default_factory=list, max_length=100)
    # For the costs page.
    earned: Earned = Field(default_factory=Earned)
    goals: list[Goal] = Field(default_factory=list, max_length=50)
    growth: Growth = Field(default_factory=Growth)
    # One a month, 50 years.
    history: list[Snapshot] = Field(default_factory=list, max_length=600)
    # To compare with others the same age.
    born: int | None = Field(default=None, ge=1900, le=2100)
    holdings: list[Holding] = Field(default_factory=list, max_length=prices.MAX_MARKETS)
    # Life goals live with the money ones, as the owner's goals page shows both.
    life: list[LifeGoal] = Field(default_factory=list, max_length=100)
    # The number in the owner's Goodreads profile link, for counting books read.
    goodreads_id: Annotated[str, Field(pattern=r"^\d{1,12}$")] | None = None
    # False: the overview leaves property (the home's estimated value) out of its totals.
    include_property: bool = True


@router.get("")
def get_economy(user: OwnerUser, db: DbSession) -> Economy:
    row = db.get(EconomyData, user.id)
    return Economy.model_validate_json(row.data) if row else Economy()


@router.put("")
def put_economy(economy: Economy, user: OwnerUser, db: DbSession) -> Economy:
    row = db.get(EconomyData, user.id) or EconomyData(user_id=user.id, data="")
    row.data = economy.model_dump_json()
    row.updated_at = utcnow()
    db.add(row)
    db.commit()
    return economy


class PriceHistory(BaseModel):
    # Each market's price by day (YYYY-MM-DD), oldest first.
    prices: dict[str, dict[date, float]]
    ig_configured: bool
    error: str


class Reading(BaseModel):
    configured: bool
    # The titles on the read shelf, most recently read first.
    titles: list[str] = []


@router.get("/goodreads")
def get_reading(user: OwnerUser, db: DbSession) -> Reading:
    """The books on the owner's Goodreads read shelf."""
    row = db.get(EconomyData, user.id)
    user_id = Economy.model_validate_json(row.data).goodreads_id if row else None
    if not user_id:
        return Reading(configured=False)
    try:
        with goodreads.make_client() as client:
            titles = goodreads.books_read(client, user_id)
    except goodreads.GoodreadsError as e:
        log.warning("Goodreads shelf %s: %s", user_id, e)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e)) from e
    return Reading(configured=True, titles=titles)


@router.get("/prices")
def get_prices(_: OwnerUser, db: DbSession) -> PriceHistory:
    """The stored daily prices of the markets the holdings use."""
    epics = prices.epics_in_use(db)
    out: dict[str, dict[date, float]] = {e: {} for e in epics}
    rows = db.exec(
        select(MarketPrice).where(MarketPrice.epic.in_(epics)).order_by(MarketPrice.day)
    ).all()
    for r in rows:
        out[r.epic][r.day] = r.price
    return PriceHistory(prices=out, ig_configured=ig.ig_configured(), error=prices.state.error)


@router.post("/prices/check")
def check_prices(user: OwnerUser, db: DbSession) -> PriceHistory:
    """Reads today's prices now instead of waiting for the evening's check."""
    try:
        with ig.make_client() as client:
            prices.check_now(client, db)
    except ig.IgError as e:
        log.warning("Price check for holdings failed: %s", e)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e)) from e
    except (httpx.HTTPError, ValueError) as e:
        log.warning("Price check for holdings couldn't reach IG: %r", e)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "Couldn't reach IG") from e
    return get_prices(user, db)


class OkxBalance(BaseModel):
    usd: float
    sek: float
    usd_sek: float


@router.post("/okx")
def okx_balance(user: OwnerUser) -> OkxBalance:
    """Fetch the OKX total now. A POST, so a link or prefetch can't trigger it."""
    try:
        return OkxBalance(**okx.balance())
    except okx.OkxError as e:
        raise HTTPException(503 if not okx.configured() else 502, str(e)) from e


class Lookup(BaseModel):
    name: Name
    symbol: Symbol = ""


@router.post("/lookup")
def look_up(body: Lookup, user: OwnerUser) -> Found:
    """What Yahoo Finance says a holding is: by its symbol, or its best match for the name."""
    try:
        return Found(**yahoo.look_up(body.name, body.symbol))
    except yahoo.YahooError as e:
        raise HTTPException(502, str(e)) from e


@router.get("/logo/{domain}")
def get_logo(domain: str, _: CurrentUser) -> Response:
    """A website's logo, fetched once and cached on the Pi. 404 when it has none."""
    found = logos.logo(domain)
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No logo")
    data, media_type = found
    return Response(
        data, media_type=media_type, headers={"Cache-Control": "private, max-age=604800"}
    )
