"""The owner's dating stats: daily counts per app, real-life dates and profile versions.

Tinder and Hinge exports are read in the browser, which sends only daily counts: the matches'
names, messages and photos never reach the hub. Like the economy page, the web app owns the
meaning (rates, trends); the API only checks the shape and size and stores it.
"""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.auth.deps import DbSession, OwnerUser
from app.auth.models import utcnow
from app.modules.dating.models import DatingData

router = APIRouter(prefix="/api/dating", tags=["dating"])

App = Literal["tinder", "hinge", "bumble", "other"]
Count = Annotated[int, Field(ge=0, le=1_000_000)] | None
Text = Annotated[str, Field(max_length=500)]


class Day(BaseModel):
    app: App
    day: date
    manual: bool | None = None
    opens: Count = None
    likes: Count = None
    passes: Count = None
    superlikes: Count = None
    matches: Count = None
    convos: Count = None
    sent: Count = None
    received: Count = None


class DateEntry(BaseModel):
    day: date
    app: App
    who: Annotated[str, Field(max_length=40)] = ""
    nth: int = Field(default=1, ge=1, le=1000)
    rating: int | None = Field(default=None, ge=1, le=10)
    cost: float = Field(default=0, ge=0, le=1e6)
    notes: Text = ""


class Profile(BaseModel):
    app: App
    since: date
    photos: list[Annotated[str, Field(max_length=200)]] = Field(default_factory=list, max_length=12)
    bio: Text = ""
    notes: Text = ""


class Import(BaseModel):
    app: App
    at: date
    from_: date = Field(alias="from")
    to: date
    days: int = Field(ge=0, le=100_000)

    model_config = {"populate_by_name": True}


class Dating(BaseModel):
    # Up to four apps over ten years.
    days: list[Day] = Field(default_factory=list, max_length=15_000)
    dates: list[DateEntry] = Field(default_factory=list, max_length=2_000)
    profiles: list[Profile] = Field(default_factory=list, max_length=200)
    imports: list[Import] = Field(default_factory=list, max_length=500)


@router.get("", response_model_exclude_none=True)
def get_dating(user: OwnerUser, db: DbSession) -> Dating:
    row = db.get(DatingData, user.id)
    return Dating.model_validate_json(row.data) if row else Dating()


@router.put("", response_model_exclude_none=True)
def put_dating(dating: Dating, user: OwnerUser, db: DbSession) -> Dating:
    row = db.get(DatingData, user.id) or DatingData(user_id=user.id, data="")
    row.data = dating.model_dump_json(by_alias=True, exclude_none=True)
    row.updated_at = utcnow()
    db.add(row)
    db.commit()
    return dating
