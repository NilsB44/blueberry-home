from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import inspect, text
from sqlmodel import col, func, select

from app.auth.deps import CurrentUser, DbSession
from app.modules.scores.models import HighScore

router = APIRouter(prefix="/api/scores", tags=["scores"])

# Each board and the highest score a game on it can reach. A new game adds a line here.
BOARDS = {
    "tetris": 10_000_000,
    "poker-10": 10,
    "poker-20": 20,
    "poker-50": 50,
    # Endless practice: each person's current bankroll in cents, one row each.
    "poker-endless": 100_000_000,
}
# Boards that hold where each person stands now rather than every game they played.
ONE_PER_PERSON = {"poker-endless"}
TOP = 10


class NewScore(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    score: int = Field(ge=0)
    tiebreak: int = Field(default=0, ge=-10_000_000, le=10_000_000)

    @field_validator("name")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("Name can't be blank")
        return v


class ScoreOut(BaseModel):
    name: str
    score: int
    tiebreak: int
    mine: bool


class Board(BaseModel):
    top: list[ScoreOut]
    best: int | None


def _board(board: str) -> int:
    if board not in BOARDS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such high-score board")
    return BOARDS[board]


@router.get("/{board}")
def top(board: str, user: CurrentUser, db: DbSession) -> Board:
    _board(board)
    rows = db.exec(
        select(HighScore)
        .where(HighScore.board == board)
        .order_by(col(HighScore.score).desc(), col(HighScore.tiebreak).desc(), col(HighScore.id))
        .limit(TOP)
    ).all()
    best = db.exec(
        select(func.max(HighScore.score)).where(
            HighScore.board == board, HighScore.user_id == user.id
        )
    ).one()
    return Board(
        top=[
            ScoreOut(name=s.name, score=s.score, tiebreak=s.tiebreak, mine=s.user_id == user.id)
            for s in rows
        ],
        best=best,
    )


@router.post("/{board}", status_code=status.HTTP_201_CREATED)
def add(board: str, body: NewScore, user: CurrentUser, db: DbSession) -> Board:
    if body.score > _board(board):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Score is too high")
    if board in ONE_PER_PERSON:
        for old in db.exec(
            select(HighScore).where(HighScore.board == board, HighScore.user_id == user.id)
        ):
            db.delete(old)
    db.add(HighScore(board=board, user_id=user.id, **body.model_dump()))
    db.commit()
    return top(board, user, db)


def copy_tetris_scores(engine) -> None:
    """Tetris kept its own table before the shared boards. Copy it over once, named after
    each player as they were then."""
    with engine.begin() as conn:
        if not inspect(conn).has_table("tetris_score"):
            return
        if conn.execute(text("SELECT 1 FROM high_score WHERE board='tetris'")).first():
            return
        conn.execute(
            text(
                "INSERT INTO high_score (board, user_id, name, score, tiebreak, created_at) "
                "SELECT 'tetris', t.user_id, substr(u.display_name, 1, 30), t.score, 0, "
                "t.created_at "
                'FROM tetris_score t JOIN "user" u ON u.id = t.user_id'
            )
        )
