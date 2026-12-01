from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

from app.auth.models import User
from app.modules.scores.router import copy_tetris_scores

BASE = "/api/scores"


def test_board_ranks_by_score_then_tiebreak(client):
    client.post("/api/auth/device")
    assert client.get(f"{BASE}/poker-10").json() == {"top": [], "best": None}
    client.post(f"{BASE}/poker-10", json={"name": "Ann", "score": 8, "tiebreak": -300})
    client.post(f"{BASE}/poker-10", json={"name": "Bo", "score": 8, "tiebreak": 1250})
    body = client.post(f"{BASE}/poker-10", json={"name": "  Cy   D ", "score": 9}).json()
    assert [(s["name"], s["score"], s["tiebreak"]) for s in body["top"]] == [
        ("Cy D", 9, 0),
        ("Bo", 8, 1250),
        ("Ann", 8, -300),
    ]
    assert body["best"] == 9
    assert all(s["mine"] for s in body["top"])
    # Boards are separate.
    assert client.get(f"{BASE}/poker-20").json()["top"] == []


def test_board_keeps_top_ten(client):
    client.post("/api/auth/device")
    for score in range(12):
        client.post(f"{BASE}/tetris", json={"name": "Nils", "score": score * 100})
    top = client.get(f"{BASE}/tetris").json()["top"]
    assert [s["score"] for s in top] == [1100, 1000, 900, 800, 700, 600, 500, 400, 300, 200]


def test_rejects_bad_scores(client):
    client.post("/api/auth/device")
    ok = {"name": "Nils", "score": 5}
    assert client.post(f"{BASE}/nope", json=ok).status_code == 404
    assert client.get(f"{BASE}/nope").status_code == 404
    assert client.post(f"{BASE}/poker-10", json={**ok, "score": 11}).status_code == 422
    assert client.post(f"{BASE}/poker-10", json={**ok, "score": -1}).status_code == 422
    assert client.post(f"{BASE}/poker-10", json={**ok, "name": "   "}).status_code == 422
    assert client.post(f"{BASE}/poker-10", json={**ok, "name": "x" * 31}).status_code == 422


def test_needs_a_person(client):
    assert client.get(f"{BASE}/tetris").status_code == 401


def test_copies_old_tetris_scores_once():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(User(username="nils", display_name="Nils-iPhone"))
        s.commit()
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE tetris_score (id INTEGER PRIMARY KEY, user_id INTEGER, score INTEGER,"
                " lines INTEGER, level INTEGER, created_at DATETIME)"
            )
        )
        conn.execute(
            text("INSERT INTO tetris_score VALUES (1, 1, 4200, 30, 4, '2026-11-01 10:00:00')")
        )
    copy_tetris_scores(engine)
    copy_tetris_scores(engine)
    with engine.begin() as conn:
        rows = conn.execute(text("SELECT board, user_id, name, score FROM high_score")).all()
    assert rows == [("tetris", 1, "Nils-iPhone", 4200)]


def test_copy_is_fine_without_an_old_table():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    copy_tetris_scores(engine)


def test_endless_board_keeps_each_persons_latest(client):
    client.post("/api/auth/device")
    client.post(f"{BASE}/poker-endless", json={"name": "Nils", "score": 15_000})
    body = client.post(f"{BASE}/poker-endless", json={"name": "Nils", "score": 9_000}).json()
    assert [s["score"] for s in body["top"]] == [9_000]
    assert body["best"] == 9_000
