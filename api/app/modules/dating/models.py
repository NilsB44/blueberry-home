from datetime import datetime

from sqlmodel import Field, SQLModel

from app.auth.models import utcnow


class DatingData(SQLModel, table=True):
    """The owner's dating page: the JSON of a Dating, kept as text."""

    __tablename__ = "dating_data"

    user_id: int = Field(foreign_key="user.id", primary_key=True)
    data: str
    updated_at: datetime = Field(default_factory=utcnow)
