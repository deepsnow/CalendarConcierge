"""Reading shared Google calendars.

A parent pastes the public or secret iCalendar address of a shared Google
calendar, or its embed link. Only Google Calendar addresses are accepted, the
download is size-limited, and redirects are refused.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import parse_qs, quote, urlparse
from zoneinfo import ZoneInfo

import httpx
import icalendar
import recurring_ical_events

ALLOWED_HOSTS = {"calendar.google.com"}
MAX_BYTES = 2_000_000
MAX_EVENTS = 2000
FETCH_TIMEOUT_SECONDS = 15


class CalendarError(Exception):
    """A problem the parent can act on. The message is safe to show."""


def normalize_google_url(raw: str) -> str:
    """Turn a pasted Google Calendar link into its iCalendar download address."""
    value = (raw or "").strip()
    if value == "":
        raise CalendarError("Paste the calendar's address.")
    if value.lower().startswith("webcal://"):
        value = "https://" + value[len("webcal://"):]
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS or parsed.port not in (None, 443):
        raise CalendarError("Use a Google Calendar address that starts with https://calendar.google.com/.")
    if parsed.username or parsed.password:
        raise CalendarError("Use a Google Calendar address that starts with https://calendar.google.com/.")
    if re.fullmatch(r"/calendar/ical/[^/]+/(public|private-[A-Za-z0-9]+)/basic\.ics", parsed.path):
        return f"https://calendar.google.com{parsed.path}"
    if parsed.path in ("/calendar/embed", "/calendar/r/embed", "/calendar/ical/embed"):
        src = parse_qs(parsed.query).get("src", [""])[0].strip()
        if src:
            return f"https://calendar.google.com/calendar/ical/{quote(src, safe='')}/public/basic.ics"
    raise CalendarError(
        "That link is not a Google Calendar iCal address. In Google Calendar, open the calendar's "
        "settings and copy its public or secret address in iCal format."
    )


def fetch_calendar(url: str) -> bytes:
    """Download a normalized calendar address."""
    try:
        with httpx.stream(
            "GET",
            url,
            timeout=FETCH_TIMEOUT_SECONDS,
            follow_redirects=False,
            headers={"User-Agent": "CalendarConcierge/0.1"},
        ) as response:
            if response.status_code in (301, 302, 303, 307, 308):
                raise CalendarError("Google redirected this address. Check that the calendar is shared publicly.")
            if response.status_code in (401, 403, 404):
                raise CalendarError(
                    "Google did not share this calendar. Turn on public sharing, or use the calendar's secret address."
                )
            if response.status_code != 200:
                raise CalendarError(f"Google Calendar answered with status {response.status_code}. Try again later.")
            body = bytearray()
            for chunk in response.iter_bytes():
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    raise CalendarError("This calendar is too large for the prototype to read.")
    except httpx.HTTPError as error:
        raise CalendarError("CalendarConcierge could not reach Google Calendar. Try again later.") from error
    if b"BEGIN:VCALENDAR" not in body[:1000]:
        raise CalendarError("Google returned something other than a calendar. Check the address.")
    return bytes(body)


@dataclass
class Occurrence:
    uid: str
    title: str
    location: str
    starts_at: datetime
    ends_at: datetime
    all_day: bool


def _as_utc(value, zone: ZoneInfo) -> tuple[datetime, bool]:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=zone)
        return value.astimezone(timezone.utc), False
    if isinstance(value, date):
        # An all-day event belongs to a calendar date, so it is stored at midnight UTC
        # on that date and never shifted by a time zone.
        return datetime.combine(value, time.min, tzinfo=timezone.utc), True
    raise CalendarError("An event in this calendar has a date CalendarConcierge cannot read.")


def parse_occurrences(data: bytes, start: datetime, end: datetime, default_zone: str) -> list[Occurrence]:
    """Expand a calendar into occurrences between start and end, in UTC."""
    try:
        calendar = icalendar.Calendar.from_ical(data)
    except Exception as error:
        raise CalendarError("This calendar could not be read.") from error
    zone_name = str(calendar.get("X-WR-TIMEZONE") or default_zone)
    try:
        zone = ZoneInfo(zone_name)
    except Exception:
        zone = ZoneInfo(default_zone)
    try:
        found = recurring_ical_events.of(calendar).between(start, end)
    except Exception as error:
        raise CalendarError("This calendar's repeating events could not be read.") from error
    occurrences = []
    for component in found:
        if component.name != "VEVENT" or str(component.get("STATUS", "")).upper() == "CANCELLED":
            continue
        if "DTSTART" not in component:
            continue
        starts_at, all_day = _as_utc(component.decoded("DTSTART"), zone)
        if "DTEND" in component:
            ends_at, _ = _as_utc(component.decoded("DTEND"), zone)
        elif "DURATION" in component:
            ends_at = starts_at + component.decoded("DURATION")
        else:
            ends_at = starts_at + (timedelta(days=1) if all_day else timedelta(hours=1))
        uid = str(component.get("UID") or f"{component.get('SUMMARY', '')}-{starts_at.isoformat()}")
        occurrences.append(
            Occurrence(
                uid=uid[:500],
                title=str(component.get("SUMMARY") or "Untitled event")[:300],
                location=str(component.get("LOCATION") or "")[:300],
                starts_at=starts_at,
                ends_at=ends_at,
                all_day=all_day,
            )
        )
        if len(occurrences) >= MAX_EVENTS:
            break
    return occurrences


def matches_keyword(occurrence: Occurrence, keyword: str) -> bool:
    needle = keyword.strip().lower()
    if needle == "":
        return True
    return needle in occurrence.title.lower() or needle in occurrence.location.lower()
