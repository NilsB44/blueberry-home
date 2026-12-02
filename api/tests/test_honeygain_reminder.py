from datetime import UTC, datetime

import httpx
import pytest
from sqlmodel import Session

from app.db import get_engine
from app.modules.earn import reminder
from app.modules.trading.watcher import TradingSettings, save_settings

NTFY = "https://ntfy.example/topic"
# 19:00 in Stockholm (UTC+1 in December), the default reminder hour.
EVENING = datetime(2026, 12, 2, 18, 0, tzinfo=UTC)
MORNING = datetime(2026, 12, 2, 8, 0, tzinfo=UTC)


@pytest.fixture
def pushes(client):
    sent: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200, json={})

    with Session(get_engine()) as session:
        save_settings(session, TradingSettings(ntfy_url=NTFY), None)
    with httpx.Client(transport=httpx.MockTransport(handle)) as c:
        yield c, sent


def test_reminds_once_a_day_from_the_hour(pushes):
    c, sent = pushes
    reminder.tick(c, MORNING)
    assert sent == []
    reminder.tick(c, EVENING)
    reminder.tick(c, EVENING.replace(hour=20))
    assert len(sent) == 1
    assert str(sent[0].url) == NTFY
    assert sent[0].headers["Click"] == reminder.DASHBOARD
    reminder.tick(c, EVENING.replace(day=3))
    assert len(sent) == 2


def test_retries_after_ntfy_fails(client):
    calls = []

    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(500 if len(calls) == 1 else 200)

    with Session(get_engine()) as session:
        save_settings(session, TradingSettings(ntfy_url=NTFY), None)
    with httpx.Client(transport=httpx.MockTransport(handle)) as c:
        reminder.tick(c, EVENING)
        reminder.tick(c, EVENING)
        reminder.tick(c, EVENING)
    assert len(calls) == 2


def test_quiet_without_an_ntfy_topic(client):
    sent = []
    with httpx.Client(transport=httpx.MockTransport(lambda r: sent.append(r))) as c:
        reminder.tick(c, EVENING)
    assert sent == []
