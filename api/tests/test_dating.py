"""Dating page: the owner's daily counts, dates and profile versions, stored as given."""

DATING = {
    "days": [
        {"app": "tinder", "day": "2026-11-02", "likes": 20, "passes": 30, "matches": 2},
        {"app": "hinge", "day": "2026-11-03", "manual": True, "likes": 4},
    ],
    "dates": [{"day": "2026-11-10", "app": "tinder", "who": "A", "nth": 1, "rating": 8}],
    "profiles": [{"app": "tinder", "since": "2026-11-01", "photos": ["Beach, smiling"]}],
    "imports": [
        {"app": "tinder", "at": "2026-12-02", "from": "2026-11-02", "to": "2026-11-02", "days": 1}
    ],
}


def test_round_trips_without_empty_counts(admin_client):
    assert admin_client.get("/api/dating").json() == {
        "days": [],
        "dates": [],
        "profiles": [],
        "imports": [],
    }
    assert admin_client.put("/api/dating", json=DATING).status_code == 200
    got = admin_client.get("/api/dating").json()
    assert got["days"] == DATING["days"]
    assert got["imports"] == DATING["imports"]
    assert got["dates"][0] == {**DATING["dates"][0], "cost": 0, "notes": ""}


def test_rejects_bad_shapes(admin_client):
    bad_app = {"days": [{"app": "grindr2", "day": "2026-11-02"}]}
    assert admin_client.put("/api/dating", json=bad_app).status_code == 422
    negative = {"days": [{"app": "tinder", "day": "2026-11-02", "likes": -1}]}
    assert admin_client.put("/api/dating", json=negative).status_code == 422
    rating = {"dates": [{"day": "2026-11-10", "app": "tinder", "rating": 11}]}
    assert admin_client.put("/api/dating", json=rating).status_code == 422
    too_many = {"profiles": [{"app": "tinder", "since": "2026-11-01"}] * 201}
    assert admin_client.put("/api/dating", json=too_many).status_code == 422


def test_only_for_the_owner(admin_client):
    tiles = {m["id"]: m for m in admin_client.get("/api/modules").json()}
    assert tiles["dating"]["owner_only"] is True
    admin_client.cookies.clear()
    admin_client.post("/api/auth/device")
    assert "dating" not in {m["id"] for m in admin_client.get("/api/modules").json()}
    assert admin_client.get("/api/dating").status_code == 403
    assert admin_client.put("/api/dating", json=DATING).status_code == 403


def test_needs_a_person(client):
    assert client.get("/api/dating").status_code == 401
