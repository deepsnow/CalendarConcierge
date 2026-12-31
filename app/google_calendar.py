"""Reading shared Google calendars.

A parent pastes the public or secret iCalendar address of a shared Google
calendar, or its embed link. Only Google Calendar addresses are accepted, the
download is size-limited, and redirects are refused.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from urllib.parse import parse_qs, quote, urlparse
from zoneinfo import ZoneInfo

import httpx
import icalendar
import recurring_ical_events

ALLOWED_HOSTS = {"calendar.google.com"}
SITES_HOST = "sites.google.com"
MAX_BYTES = 10_000_000
MAX_PAGE_BYTES = 5_000_000
MAX_EVENTS = 2000
FETCH_TIMEOUT_SECONDS = 30
MAX_REDIRECTS = 3


class CalendarError(Exception):
    """A problem the parent can act on. The message is safe to show."""


BAD_ADDRESS = (
    "Use a Google Calendar address that starts with https://calendar.google.com/, "
    "or a Google Sites page that starts with https://sites.google.com/."
)


def _ical_url(calendar_id: str) -> str:
    return f"https://calendar.google.com/calendar/ical/{quote(calendar_id, safe='')}/public/basic.ics"


def _calendar_id_from_embed(url: str) -> str | None:
    parsed = urlparse(url)
    if parsed.hostname in ("calendar.google.com", "www.google.com") and parsed.path in (
        "/calendar/embed",
        "/calendar/r/embed",
        "/calendar/ical/embed",
    ):
        src = parse_qs(parsed.query).get("src", [""])[0].strip()
        return src or None
    return None


def normalize_google_url(raw: str) -> str:
    """Check a pasted address and return it in a standard form.

    Google Calendar links become their iCalendar download address. Google Sites
    links are kept as page addresses and resolved to a calendar when read.
    """
    value = (raw or "").strip()
    if value == "":
        raise CalendarError("Paste the calendar's address.")
    if value.lower().startswith("webcal://"):
        value = "https://" + value[len("webcal://"):]
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.port not in (None, 443) or parsed.username or parsed.password:
        raise CalendarError(BAD_ADDRESS)
    if parsed.hostname == SITES_HOST:
        if not re.fullmatch(r"/[A-Za-z0-9._~!$&'()*+,;=:@%/-]*", parsed.path or "/"):
            raise CalendarError(BAD_ADDRESS)
        return f"https://{SITES_HOST}{parsed.path or '/'}"
    if parsed.hostname == "www.google.com":
        calendar_id = _calendar_id_from_embed(value)
        if calendar_id:
            return _ical_url(calendar_id)
        raise CalendarError(BAD_ADDRESS)
    if parsed.hostname not in ALLOWED_HOSTS:
        raise CalendarError(BAD_ADDRESS)
    if re.fullmatch(r"/calendar/ical/[^/]+/(public|private-[A-Za-z0-9]+)/basic\.ics", parsed.path):
        return f"https://calendar.google.com{parsed.path}"
    calendar_id = _calendar_id_from_embed(value)
    if calendar_id:
        return _ical_url(calendar_id)
    raise CalendarError(
        "That link is not a Google Calendar iCal address. In Google Calendar, open the calendar's "
        "settings and copy its public or secret address in iCal format."
    )


def is_sites_url(url: str) -> bool:
    return urlparse(url).hostname == SITES_HOST


def _download(url: str, allowed_hosts: set[str], limit: int, too_large: str) -> bytes:
    """Download from an allowed host, following redirects only within allowed hosts."""
    for _ in range(MAX_REDIRECTS + 1):
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.hostname not in allowed_hosts:
            raise CalendarError("Google redirected this address to an unexpected place.")
        try:
            with httpx.stream(
                "GET",
                url,
                timeout=FETCH_TIMEOUT_SECONDS,
                follow_redirects=False,
                headers={"User-Agent": "CalendarConcierge/0.1"},
            ) as response:
                if response.status_code in (301, 302, 303, 307, 308):
                    location = response.headers.get("location", "")
                    url = str(httpx.URL(url).join(location))
                    continue
                if response.status_code in (401, 403, 404):
                    raise CalendarError(
                        "Google did not share this page or calendar. Make sure it is published or shared publicly."
                    )
                if response.status_code != 200:
                    raise CalendarError(f"Google answered with status {response.status_code}. Try again later.")
                body = bytearray()
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > limit:
                        raise CalendarError(too_large)
                return bytes(body)
        except httpx.HTTPError as error:
            raise CalendarError("CalendarConcierge could not reach Google. Try again later.") from error
    raise CalendarError("Google redirected this address too many times.")


def resolve_sites_page(url: str) -> str:
    """Find the Google calendar embedded in a public Google Sites page."""
    page = _download(url, {SITES_HOST}, MAX_PAGE_BYTES, "This Google Sites page is too large to read.")
    text = html.unescape(page.decode("utf-8", errors="replace"))
    calendar_ids: list[str] = []
    for link in re.findall(r"https://(?:www|calendar)\.google\.com/calendar/(?:r/|ical/)?embed\?[^\"'\s<>]+", text):
        calendar_id = _calendar_id_from_embed(link)
        if calendar_id and calendar_id not in calendar_ids:
            calendar_ids.append(calendar_id)
    if not calendar_ids:
        raise CalendarError(
            "No Google calendar was found on that Google Sites page. Open the page, check that it shows a "
            "calendar, or paste the calendar's own iCal address."
        )
    if len(calendar_ids) > 1:
        raise CalendarError(
            "That Google Sites page shows more than one calendar. Paste the iCal address of the calendar you want."
        )
    return _ical_url(calendar_ids[0])


def fetch_calendar(url: str) -> bytes:
    """Download a normalized calendar address, resolving a Google Sites page first."""
    if is_sites_url(url):
        url = resolve_sites_page(url)
    body = _download(url, ALLOWED_HOSTS, MAX_BYTES, "This calendar is too large for the prototype to read.")
    if b"BEGIN:VCALENDAR" not in body[:1000]:
        raise CalendarError("Google returned something other than a calendar. Check the address.")
    return body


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
