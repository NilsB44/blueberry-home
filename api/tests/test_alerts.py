"""Phone alerts: each problem is pushed once, the internet's return with the outage's times."""

import json
from datetime import UTC, datetime, timedelta

import pytest
from sqlmodel import Session

from app.config import get_settings
from app.db import get_engine
from app.modules.network import alerts, health, monitor


@pytest.fixture
def pushes(client, monkeypatch):
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(
        alerts, "push", lambda _s, title, message, *_: sent.append((title, message)) or True
    )
    return sent


@pytest.fixture
def pi(monkeypatch):
    """A healthy Pi, which a test can then break."""
    reading = health.Health(
        status="ok", notes=[], uptime_seconds=1, temperature_c=50, load=None, cpus=4,
        memory_total_bytes=None, memory_available_bytes=None, disks=[],
        throttled_now=[], throttled_since_boot=[],
    )  # fmt: skip
    monkeypatch.setattr(health, "read", lambda: reading)
    return reading


def write_earn(apps: dict, at: datetime | None = None) -> None:
    at = at or datetime.now(UTC)
    get_settings().earn_status_path.write_text(
        json.dumps({"generated_at": at.isoformat(), "apps": apps})
    )


def test_a_problem_is_pushed_once_and_again_after_it_cleared(pushes, pi):
    with Session(get_engine()) as session:
        alerts.check(session)
        assert pushes == []
        pi.temperature_c = 85
        alerts.check(session)
        alerts.check(session)
        assert len(pushes) == 1
        assert "85 °C" in pushes[0][1]
        pi.temperature_c = 60
        alerts.check(session)
        pi.temperature_c = 84
        alerts.check(session)
    assert len(pushes) == 2


def test_a_stopped_earn_app_and_a_stale_status_are_pushed(pushes, pi):
    app = {"installed": True, "running": False, "state": "exited"}
    write_earn({"honeygain": app, "earnapp": {"installed": False, "running": False, "state": ""}})
    with Session(get_engine()) as session:
        alerts.check(session)
        assert pushes == [("Hub needs a look", "honeygain has stopped: exited.")]
        write_earn({}, at=datetime.now(UTC) - timedelta(hours=1))
        alerts.check(session)
    assert "hasn't been updated" in pushes[1][1]


def test_a_failed_update_is_pushed_once(pushes, pi):
    marker = get_settings().deploy_log_path.parent / "update-failed"
    marker.write_text("2026-12-24T04:03:00+01:00\n")  # left by scripts/update-hub.sh
    with Session(get_engine()) as session:
        alerts.check(session)
        alerts.check(session)
        assert len(pushes) == 1 and "update failed" in pushes[0][1]
        marker.unlink()  # the next update worked
        alerts.check(session)
        assert len(pushes) == 1


def test_unsent_alert_is_tried_again(client, pi, monkeypatch):
    calls = []
    monkeypatch.setattr(alerts, "push", lambda *a: calls.append(a) and False)
    pi.throttled_now = ["under-voltage"]
    with Session(get_engine()) as session:
        alerts.check(session)
        alerts.check(session)
    assert len(calls) == 2


def test_internet_back_says_when_it_was_down(pushes):
    # 14:00 in Stockholm (UTC+1 in December).
    start = datetime(2026, 12, 4, 13, 0, tzinfo=UTC)
    with Session(get_engine()) as session:
        for i, latency in enumerate([10.0, None, None, None, 12.0]):
            monitor.record_probe(session, latency, start + timedelta(minutes=i))
    assert pushes == [("Internet is back", "The internet was down from 14:01 to 14:04 (3 min).")]


def test_no_topic_no_push(client):
    with Session(get_engine()) as session:
        assert alerts.push(session, "t", "m") is False


def test_owner_sets_when_heat_and_disks_are_pushed(admin_client, pushes, pi):
    assert admin_client.get("/api/network/alerts").json() == {"hot_c": 82, "disk_pct": 90}
    pi.temperature_c = 75
    pi.disks = [health.Disk(label="Hub data", total_bytes=100, free_bytes=15)]
    with Session(get_engine()) as session:
        alerts.check(session)
    assert pushes == []

    limits = {"hot_c": 70, "disk_pct": 80}
    assert admin_client.put("/api/network/alerts", json=limits).json() == limits
    with Session(get_engine()) as session:
        alerts.check(session)
    assert sorted(m for _, m in pushes) == [
        "Hub data: the disk is over 80% full.",
        "The Pi is running hot at 75 °C. Check the fan.",
    ]
    assert admin_client.put("/api/network/alerts", json={"hot_c": 20}).status_code == 422
