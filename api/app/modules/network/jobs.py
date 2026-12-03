"""Every scheduled job on the hub, for the owner's list on the Monitoring page.

Only reads what the jobs already leave behind (a row, a setting, a file's time); "Run now" uses
each job's existing endpoint, so this adds no way to start anything."""

from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import BaseModel
from sqlmodel import Session, select

from app.config import get_settings
from app.modules.earn import reminder
from app.modules.economy import prices
from app.modules.network.models import SpeedTest
from app.modules.security import scheduler
from app.modules.security.models import HubSetting, SecurityReport
from app.modules.trading import watcher

# The nightly update's time in scripts/install-auto-update.sh (plus up to 30 random minutes).
UPDATE_AT = time(5, 0)


class Job(BaseModel):
    id: str
    name: str
    schedule: str
    last_run: datetime | None
    # Empty when it went fine or isn't known.
    error: str = ""
    next_run: datetime | None
    # The existing endpoint that runs it now; None: only on its schedule.
    run: str | None = None


def _aware(dt: datetime | None) -> datetime | None:
    return dt.replace(tzinfo=UTC) if dt and not dt.tzinfo else dt


def _mtime(path: Path) -> datetime | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, UTC)
    except OSError:
        return None


def _changed(session: Session, key: str) -> datetime | None:
    row = session.get(HubSetting, key)
    return _aware(row.changed_at) if row else None


def _at(day: date, at: time, tz: ZoneInfo) -> datetime:
    return datetime.combine(day, at, tz).astimezone(UTC)


def _next_daily(now: datetime, times: list[time], tz: ZoneInfo) -> datetime:
    today = now.astimezone(tz).date()
    upcoming = [_at(today, t, tz) for t in times if _at(today, t, tz) > now]
    return upcoming[0] if upcoming else _at(today + timedelta(days=1), times[0], tz)


def _plus(last: datetime | None, every: timedelta, now: datetime) -> datetime:
    return max(last + every, now) if last else now


def jobs(session: Session, now: datetime) -> list[Job]:
    settings = get_settings()
    tz = ZoneInfo(settings.timezone)
    out: list[Job] = []

    out.append(
        Job(
            id="update",
            name="Update the hub",
            schedule="Nightly around 05:00",
            last_run=_mtime(settings.deploy_log_path),
            next_run=_next_daily(now, [UPDATE_AT], tz),
            run="/network/update",
        )
    )

    report = session.exec(select(SecurityReport).order_by(SecurityReport.started_at.desc())).first()
    out.append(
        Job(
            id="security",
            name="Security check",
            schedule="Sundays 04:00",
            last_run=_aware(report.started_at) if report else None,
            error="" if not report or report.status == "ok" else f"Status: {report.status}",
            next_run=scheduler.next_slot(now),
            run="/security/reports",
        )
    )
    out.append(
        Job(
            id="pi-security",
            name="The Pi's own security check",
            schedule="Sundays 03:00, on the Pi",
            last_run=_mtime(settings.host_report_path),
            next_run=scheduler.next_slot(now) - timedelta(hours=1),
        )
    )

    out.append(
        Job(
            id="prices",
            name="Holdings and electricity prices",
            schedule="Daily " + ", ".join(f"{t:%H:%M}" for t in prices.CHECK_TIMES),
            last_run=_changed(session, prices.CHECKED_KEY),
            error=prices.state.error,
            next_run=_next_daily(now, list(prices.CHECK_TIMES), tz),
            run="/economy/prices/check",
        )
    )

    trading = watcher.load_settings(session)
    every = timedelta(seconds=trading.price_check_seconds)
    checked = watcher.state.price_checked_at
    out.append(
        Job(
            id="trading",
            name="Trading watcher",
            schedule=f"Every {trading.price_check_seconds} s while on"
            + ("" if trading.enabled else " (off)"),
            last_run=checked,
            error=watcher.state.price_error,
            next_run=_plus(checked, every, now) if trading.enabled else None,
            run="/trading/check",
        )
    )

    hours = settings.network_speedtest_hours
    speed = session.exec(select(SpeedTest).order_by(SpeedTest.at.desc())).first()
    speed_at = _aware(speed.at) if speed else None
    out.append(
        Job(
            id="speedtest",
            name="Speed test",
            schedule=f"Every {hours} hours" if hours > 0 else "Only when asked",
            last_run=speed_at,
            error=speed.error if speed else "",
            next_run=_plus(speed_at, timedelta(hours=hours), now) if hours > 0 else None,
            run="/network/speedtest",
        )
    )

    earn = reminder.load_settings(session)
    on = earn.reminder and bool(earn.ntfy_url)
    sent = session.get(HubSetting, reminder.SENT_KEY)
    today = now.astimezone(tz).date()
    day = today + timedelta(days=1) if sent and sent.value == today.isoformat() else today
    out.append(
        Job(
            id="honeygain",
            name="Honeygain reminder",
            schedule=f"Daily from {earn.reminder_hour:02}:00" + ("" if on else " (off)"),
            last_run=_aware(sent.changed_at) if sent else None,
            next_run=max(_at(day, time(earn.reminder_hour), tz), now) if on else None,
            run="/earn/test-reminder",
        )
    )

    for id, name, path in (
        ("network-scan", "Wi-Fi device scan", settings.network_scan_path),
        ("earn-status", "Earn apps status", settings.earn_status_path),
    ):
        last = _mtime(path)
        out.append(
            Job(
                id=id,
                name=name,
                schedule="Every 5 minutes, on the Pi",
                last_run=last,
                next_run=_plus(last, timedelta(minutes=5), now),
            )
        )
    return out
