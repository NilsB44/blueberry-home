from datetime import datetime

from sqlmodel import Field, SQLModel

from app.auth.models import utcnow


class HighScore(SQLModel, table=True):
    """A finished game on one of the shared high-score boards (see router.BOARDS)."""

    __tablename__ = "high_score"

    id: int | None = Field(default=None, primary_key=True)
    board: str = Field(index=True)
    user_id: int = Field(foreign_key="user.id", index=True)
    # Typed in when the game qualifies, so a guest on someone's phone can put their own name.
    name: str = Field(max_length=30)
    score: int = Field(index=True)
    # Breaks ties on score, higher first: money won in poker.
    tiebreak: int = 0
    created_at: datetime = Field(default_factory=utcnow)
