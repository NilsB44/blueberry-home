from datetime import date, datetime

from sqlmodel import Field, SQLModel

from app.auth.models import utcnow


class EconomyData(SQLModel, table=True):
    """The owner's economy page: the JSON of an Economy, kept as text."""

    __tablename__ = "economy_data"

    user_id: int = Field(foreign_key="user.id", primary_key=True)
    data: str
    updated_at: datetime = Field(default_factory=utcnow)


class MarketPrice(SQLModel, table=True):
    """A market's price on IG at the day's check, for valuing holdings and drawing their history.
    In the market's own currency and units, as IG quotes it."""

    __tablename__ = "market_price"

    day: date = Field(primary_key=True)
    # IG's id for the market, e.g. "IX.D.OMX.IFD.IP".
    epic: str = Field(primary_key=True, max_length=40)
    price: float
