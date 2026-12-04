ECONOMY = {
    "accounts": [
        {"name": "Savings", "kind": "cash", "balance": 50000},
        {"name": "Mortgage", "kind": "loan", "balance": 1200000},
    ],
    "subscriptions": [{"name": "Spotify", "price": 129, "period": "month"}],
    "rules": {"wait_days": 7, "max_net_worth_pct": 2, "monthly_expenses": 15000},
    "wishlist": [
        {"name": "Headphones", "price": 3000, "added": "2026-11-01", "checks": {"need": True}}
    ],
}


def test_starts_empty_with_default_rules(admin_client):
    e = admin_client.get("/api/economy").json()
    assert e["accounts"] == e["subscriptions"] == e["wishlist"] == []
    assert e["rules"]["wait_days"] == 7
    assert e["rules"]["big_wait_days"] == 30


def test_round_trips(admin_client):
    assert admin_client.put("/api/economy", json=ECONOMY).status_code == 200
    e = admin_client.get("/api/economy").json()
    assert [a["balance"] for a in e["accounts"]] == [50000, 1200000]
    assert e["wishlist"][0]["checks"] == {"need": True}
    assert e["rules"]["max_net_worth_pct"] == 2
    # Rules left out keep their defaults.
    assert e["rules"]["big_price"] == 5000


def test_monthly_savings_round_trip(admin_client):
    fund = {"name": "Index", "kind": "investment", "balance": 100000, "monthly": 2000}
    admin_client.put("/api/economy", json={"accounts": [fund | {"since": "2026-11-17"}]})
    assert admin_client.get("/api/economy").json()["accounts"][0] == fund | {
        "since": "2026-11-17",
        "icon": None,
        "rest": 0,
        "type": "",
        "sector": "",
        "region": "",
    }
    # Accounts saved before monthly savings existed still load.
    admin_client.put("/api/economy", json=ECONOMY)
    saved = admin_client.get("/api/economy").json()["accounts"][0]
    assert saved["monthly"] == 0 and saved["since"] is None
    negative = {"accounts": [fund | {"monthly": -1}]}
    assert admin_client.put("/api/economy", json=negative).status_code == 422


def test_shape_is_checked(admin_client):
    bad_kind = {"accounts": [{"name": "X", "kind": "crypto", "balance": 1}]}
    assert admin_client.put("/api/economy", json=bad_kind).status_code == 422
    negative = {"subscriptions": [{"name": "X", "price": -1, "period": "month"}]}
    assert admin_client.put("/api/economy", json=negative).status_code == 422
    too_many = {"wishlist": [{"name": "X", "price": 1, "added": "2026-11-01"}] * 101}
    assert admin_client.put("/api/economy", json=too_many).status_code == 422


def test_only_for_the_owner(admin_client):
    tiles = {m["id"]: m for m in admin_client.get("/api/modules").json()}
    assert tiles["economy"]["owner_only"] is True
    admin_client.put("/api/economy", json=ECONOMY)
    admin_client.cookies.clear()
    admin_client.post("/api/auth/device")
    assert "economy" not in {m["id"] for m in admin_client.get("/api/modules").json()}
    assert admin_client.get("/api/economy").status_code == 403
    assert admin_client.put("/api/economy", json=ECONOMY).status_code == 403


def test_needs_a_person(client):
    assert client.get("/api/economy").status_code == 401


def test_earned_round_trips_and_defaults_to_zero(admin_client):
    empty = {"earnapp": 0, "honeygain": 0, "log": []}
    assert admin_client.get("/api/economy").json()["earned"] == empty
    log = [{"day": "2026-12-04", "earnapp": 3.5, "honeygain": 2.27}]
    earned = {"earnapp": 3.5, "honeygain": 2.27, "log": log}
    admin_client.put("/api/economy", json={"earned": earned})
    assert admin_client.get("/api/economy").json()["earned"] == earned
    negative = {"earned": {"earnapp": -1}}
    assert admin_client.put("/api/economy", json=negative).status_code == 422


def test_goals_round_trip_with_default_growth(admin_client):
    e = admin_client.get("/api/economy").json()
    assert e["goals"] == [] and e["growth"] == {"return_pct": 7, "dividend_pct": 3}
    goals = [
        {
            "name": "Avanza 100k",
            "kind": "net_worth",
            "target": 100000,
            "accounts": ["Avanza"],
            "start": None,
            "completed": None,
        },
        {"name": "", "kind": "dividends", "target": 1000, "accounts": [], "start": None},
        {"name": "Debt free", "kind": "debt", "target": 0, "accounts": [], "start": 250000},
    ]
    goals[1]["completed"] = None
    goals[2]["completed"] = "2026-11-30"
    admin_client.put("/api/economy", json={"goals": goals, "growth": {"return_pct": 5}})
    e = admin_client.get("/api/economy").json()
    assert e["goals"] == goals
    assert e["growth"] == {"return_pct": 5, "dividend_pct": 3}
    bad = {"goals": [{"kind": "crypto", "target": 1}]}
    assert admin_client.put("/api/economy", json=bad).status_code == 422
    bad = {"growth": {"dividend_pct": -1}}
    assert admin_client.put("/api/economy", json=bad).status_code == 422


def test_history_and_birth_year_round_trip(admin_client):
    e = admin_client.get("/api/economy").json()
    assert e["history"] == [] and e["born"] is None
    month = {"month": "2026-12", "balances": {"Avanza": 62000, "CSN": 20000}}
    admin_client.put("/api/economy", json={"history": [month], "born": 1996})
    e = admin_client.get("/api/economy").json()
    assert e["history"] == [{**month, "pieces": None}] and e["born"] == 1996
    bad = {"history": [month | {"month": "December"}]}
    assert admin_client.put("/api/economy", json=bad).status_code == 422


def test_property_is_counted_until_turned_off(admin_client):
    assert admin_client.get("/api/economy").json()["include_property"] is True
    admin_client.put("/api/economy", json={"include_property": False})
    assert admin_client.get("/api/economy").json()["include_property"] is False


def test_a_goal_can_start_below_zero(admin_client):
    goal = {
        "name": "Loan gone",
        "kind": "net_worth",
        "target": 0,
        "accounts": ["CSN"],
        "start": -300000,
    }
    assert admin_client.put("/api/economy", json={"goals": [goal]}).status_code == 200
    assert admin_client.get("/api/economy").json()["goals"][0]["start"] == -300000


def test_life_goals_round_trip(admin_client):
    assert admin_client.get("/api/economy").json()["life"] == []
    books = {
        "name": "Read 20 books",
        "area": "reading",
        "done": 7,
        "target": 20,
        "unit": "books",
        "steps": [],
        "added": "2026-12-02",
        "deadline": "2026-12-31",
        "goodreads": False,
        "seen": None,
        "completed": None,
    }
    spanish = books | {
        "name": "Spanish",
        "area": "learning",
        "steps": [{"name": "A1", "done": True}],
    }
    admin_client.put("/api/economy", json={"life": [books, spanish]})
    assert admin_client.get("/api/economy").json()["life"] == [books, spanish]
    bad = {"life": [books | {"target": 0}]}
    assert admin_client.put("/api/economy", json=bad).status_code == 422


def test_goals_tile_is_for_the_owner(admin_client):
    tiles = {m["id"]: m for m in admin_client.get("/api/modules").json()}
    assert tiles["goals"]["owner_only"] is True and tiles["goals"]["path"] == "/goals"
