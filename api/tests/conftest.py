import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app import db as db_module
from app.auth import lockout
from app.config import get_settings
from app.db import get_session
from app.main import app
from app.modules.economy import prices as holding_prices
from app.modules.electricity import prices as electricity
from app.modules.network import monitor as network_monitor
from app.modules.security import tracker
from app.modules.trading import watcher as trading_watcher


@pytest.fixture(autouse=True)
def _no_background_checks(monkeypatch):
    # The weekly check would otherwise start with every TestClient and look things up online.
    monkeypatch.setenv("HUB_SECURITY_SCHEDULE", "false")
    monkeypatch.setenv("HUB_NETWORK_MONITOR", "false")
    monkeypatch.setenv("HUB_TRADING_WATCHER", "false")
    monkeypatch.setenv("HUB_HONEYGAIN_REMINDER", "false")
    monkeypatch.setenv("HUB_HOLDING_PRICES", "false")
    get_settings.cache_clear()
    tracker.clear()
    network_monitor.state.reset()
    trading_watcher.state.reset()
    holding_prices.state.error = ""
    electricity.clear()
    lockout.clear()
    yield
    get_settings.cache_clear()
    tracker.clear()
    lockout.clear()


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("HUB_COOKIE_SECURE", "false")
    monkeypatch.setenv("HUB_DEVICE_NAMES_FROM_DNS", "false")
    monkeypatch.setenv("HUB_HOST_REPORT_PATH", str(tmp_path / "host-security.json"))
    monkeypatch.setenv("HUB_NETWORK_SCAN_PATH", str(tmp_path / "network-scan.json"))
    monkeypatch.setenv("HUB_EARN_STATUS_PATH", str(tmp_path / "earn-status.json"))
    monkeypatch.setenv("HUB_DEPLOY_LOG_PATH", str(tmp_path / "deploys.log"))
    monkeypatch.setenv("HUB_LOGOS_DIR", str(tmp_path / "logos"))
    get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    monkeypatch.setattr(db_module, "_engine", engine)
    SQLModel.metadata.create_all(engine)

    def session_override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[get_session] = session_override
    # A phone on the home Wi-Fi.
    with TestClient(app, client=(PHONE_IP, 50000)) as c:
        yield c
    app.dependency_overrides.clear()
    get_settings.cache_clear()


PHONE_IP = "192.168.1.23"
IPHONE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
)

ADMIN = {"username": "nils", "display_name": "Nils", "password": "correct horse battery"}


@pytest.fixture
def admin_client(client):
    assert client.post("/api/auth/setup", json=ADMIN).status_code == 201
    return client
