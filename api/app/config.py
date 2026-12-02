from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="HUB_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./data/hub.db"
    # Session cookies are only sent over HTTPS when true. Caddy serves HTTPS on the Pi,
    # so keep this on in production and off for plain-HTTP local development.
    cookie_secure: bool = True
    session_days: int = 30
    # Devices are remembered by a cookie for this long, so nobody has to log in.
    device_days: int = 3650
    # Anyone on these networks can use the hub without a password: the router is the gate.
    # Keep this to home ranges; reaching the hub from outside goes through away_networks.
    trusted_networks: list[str] = [
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    ]
    # Your VPN's addresses (Tailscale's by default). Devices here are only let in while an admin
    # has turned away access on in Security, and only devices that already joined at home.
    away_networks: list[str] = ["100.64.0.0/10", "fd7a:115c:a1e0::/48"]
    # Extra names the hub answers to besides local ones (*.home, *.local, *.ts.net, IP
    # addresses...), e.g. a real domain you point at the Pi. Any other name is refused, so a
    # website can't reach the hub by pointing its own name at the Pi (DNS rebinding).
    allowed_hosts: list[str] = []
    # Name new devices after what the router calls them (reverse DNS), when it says.
    device_names_from_dns: bool = True
    content_dir: Path = Path(__file__).resolve().parent.parent / "content"
    # Scheduled jobs are timed in this timezone.
    timezone: str = "Europe/Stockholm"
    # The Rust equity engine. In Docker it's on PATH; in development, build it with
    # `cargo build --release` in engines/poker and it's found there.
    poker_engine: str = "poker-engine"
    # Shared files (shared/ and home/<user id>/). Put this on the SSD on the Pi.
    files_dir: Path = Path("./data/files")
    max_upload_mb: int = 8192
    # Account and subscription logos, fetched once by website and kept here.
    logos_dir: Path = Path("./data/logos")
    # The repository's docs, copied into the owner's My files/Project on start. The Docker image
    # puts them here; in development the folder doesn't exist and nothing is copied.
    project_docs_dir: Path = Path("./project-docs")
    # The weekly security check runs at this weekday (0 = Monday) and hour, in `timezone`.
    # The Pi's own check (scripts/pi-security-check.py) runs an hour earlier.
    security_schedule: bool = True
    security_check_weekday: int = 6
    security_check_hour: int = 4
    # Written weekly by scripts/pi-security-check.py on the Pi, read into the hub's report.
    host_report_path: Path = Path("./data/host-security.json")
    # Known vulnerabilities in the API's Python packages are looked up here (outbound only).
    osv_url: str = "https://api.osv.dev/v1/querybatch"
    # Network page: watch the internet connection once a minute and measure its speed every
    # few hours (0 = only when asked). Off in tests.
    network_monitor: bool = True
    network_speedtest_hours: int = 6
    # Addresses the internet check connects to (TCP 443); the connection is up if any answers.
    network_probe_hosts: list[str] = ["1.1.1.1", "8.8.8.8", "9.9.9.9"]
    network_speedtest_url: str = "https://speed.cloudflare.com"
    # Written every 5 minutes by scripts/pi-network-scan.py on the Pi.
    network_scan_path: Path = Path("./data/network-scan.json")
    # Written every 5 minutes by scripts/pi-earn-status.py on the Pi (bandwidth-sharing/).
    earn_status_path: Path = Path("./data/earn-status.json")
    # The daily Honeygain lucky pot reminder; its topic and hour are on the earn apps page.
    # Off in tests.
    honeygain_reminder: bool = True
    # A few times a day (see economy/prices.py): store the day's electricity price and value
    # the economy page's holdings with IG's prices. Off in tests.
    holding_prices: bool = True
    # Electricity spot prices (elprisetjustnu.se) for this zone: SE1 north to SE4 south.
    electricity_zone: Literal["SE1", "SE2", "SE3", "SE4"] = "SE3"
    # A line per install, appended by scripts/update-hub.sh on the Pi.
    deploy_log_path: Path = Path("./data/deploys.log")
    # Trading: the watcher reads prices from IG's API (keys from My Account on IG). Everything
    # else (how often, risk, alerts) is on the trading settings page. Off in tests.
    trading_watcher: bool = True
    ig_api_key: str = ""
    ig_username: str = ""
    ig_password: str = ""
    # A demo account's key can only see prices and play money, never your real account.
    ig_demo: bool = True
    # Economy: your OKX balance, fetched when you press refresh. Use a read-only key (the hub
    # refuses any other); see docs/economy.md. EU accounts (my.okx.com) use eea.okx.com,
    # others www.okx.com.
    okx_api_key: SecretStr = SecretStr("")
    okx_secret_key: SecretStr = SecretStr("")
    okx_passphrase: SecretStr = SecretStr("")
    okx_base_url: str = "https://eea.okx.com"
    # USD to SEK for the OKX balance: the ECB's daily rate, no key needed.
    fx_url: str = "https://api.frankfurter.dev/v1/latest"


@lru_cache
def get_settings() -> Settings:
    return Settings()
