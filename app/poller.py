"""Polling of shared calendar sources every four hours.

A background thread wakes every minute and re-reads each source whose last
successful or failed check is at least four hours old. A source is read right
away when it is added or edited, so the first check happens then.
"""

from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timedelta, timezone

from app import db

POLL_INTERVAL = timedelta(hours=4)
WAKE_EVERY_SECONDS = 60

log = logging.getLogger("calendarconcierge.poller")

_stop = threading.Event()
_thread: threading.Thread | None = None


def _parse(value) -> datetime | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value)).astimezone(timezone.utc)


def due_sources(now: datetime) -> list[dict]:
    rows = db.query(
        "select s.*, h.time_zone from sources s join households h on h.id = s.household_id"
    )
    due = []
    for row in rows:
        checked = _parse(row.get("last_checked_at"))
        if checked is None or now - checked >= POLL_INTERVAL:
            due.append(row)
    return due


def poll_once(now: datetime | None = None) -> int:
    """Re-read every source that is due. Returns how many were checked."""
    from app.main import sync_source

    now = now or datetime.now(timezone.utc)
    count = 0
    for source in due_sources(now):
        try:
            sync_source(source, source["time_zone"])
            count += 1
        except Exception:  # keep polling other sources if one fails unexpectedly
            log.exception("Polling source %s failed", source["id"])
    return count


def _run() -> None:
    while not _stop.is_set():
        try:
            poll_once()
        except Exception:
            log.exception("Polling cycle failed")
        _stop.wait(WAKE_EVERY_SECONDS)


def enabled() -> bool:
    return os.environ.get("CALENDAR_POLL", "1").strip() != "0"


def start() -> None:
    global _thread
    if not enabled() or (_thread is not None and _thread.is_alive()):
        return
    _stop.clear()
    _thread = threading.Thread(target=_run, name="calendar-poller", daemon=True)
    _thread.start()


def stop() -> None:
    _stop.set()
    if _thread is not None:
        _thread.join(timeout=5)
