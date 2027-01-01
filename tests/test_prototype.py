from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import db, main
from app.google_calendar import CalendarError, matches_keyword, normalize_google_url, parse_occurrences

SAMPLE = b"""BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//EN
X-WR-TIMEZONE:America/New_York
BEGIN:VEVENT
UID:practice-1
DTSTART;TZID=America/New_York:20270112T170000
DTEND;TZID=America/New_York:20270112T183000
RRULE:FREQ=WEEKLY;COUNT=4
SUMMARY:Varsity soccer practice
LOCATION:North Field
END:VEVENT
BEGIN:VEVENT
UID:concert-1
DTSTART;VALUE=DATE:20270115
SUMMARY:Winter concert
END:VEVENT
END:VCALENDAR
"""


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    db.reset_for_tests(tmp_path / "test.sqlite3")
    monkeypatch.setattr(main, "fetch_calendar", lambda url: SAMPLE)
    return TestClient(main.app)


def test_normalize_accepts_google_addresses():
    ics = "https://calendar.google.com/calendar/ical/abc%40group.calendar.google.com/public/basic.ics"
    assert normalize_google_url(ics) == ics
    assert normalize_google_url(ics.replace("https://", "webcal://")) == ics
    embed = "https://calendar.google.com/calendar/embed?src=abc%40group.calendar.google.com&ctz=America%2FNew_York"
    assert normalize_google_url(embed) == ics
    sites = "https://sites.google.com/a/mdirss.org/mdihsevents/school-events/athletic-contests"
    assert normalize_google_url(sites) == sites
    assert normalize_google_url(sites + "?authuser=0") == sites
    assert normalize_google_url(
        "https://www.google.com/calendar/embed?src=abc%40group.calendar.google.com"
    ) == ics


@pytest.mark.parametrize(
    "bad",
    [
        "",
        "http://calendar.google.com/calendar/ical/x/public/basic.ics",
        "https://example.com/calendar/ical/x/public/basic.ics",
        "https://calendar.google.com.evil.test/calendar/ical/x/public/basic.ics",
        "https://127.0.0.1/calendar/ical/x/public/basic.ics",
        "https://calendar.google.com/calendar/render",
        "http://sites.google.com/a/mdirss.org/mdihsevents",
        "https://sites.google.com.evil.test/a/school",
        "https://sites.google.com:8443/a/school",
    ],
)
def test_normalize_rejects_other_addresses(bad):
    with pytest.raises(CalendarError):
        normalize_google_url(bad)


def _page_with(links: str) -> bytes:
    return f"<html><body>{links}</body></html>".encode()


def test_sites_page_resolves_to_its_embedded_calendar(monkeypatch):
    from app import google_calendar

    page = _page_with(
        '<a href="https://www.google.com/calendar/embed?color=%234CB052&amp;src=school_abc%40group.calendar.google.com">Open</a>'
        '<iframe src="https://www.google.com/calendar/embed?src=school_abc%40group.calendar.google.com&amp;mode=agenda"></iframe>'
    )
    monkeypatch.setattr(google_calendar, "_download", lambda url, hosts, limit, msg: page)
    assert google_calendar.resolve_sites_page("https://sites.google.com/a/school/events") == (
        "https://calendar.google.com/calendar/ical/school_abc%40group.calendar.google.com/public/basic.ics"
    )


@pytest.mark.parametrize(
    "page",
    [
        _page_with("<p>No calendar here</p>"),
        _page_with(
            '<iframe src="https://www.google.com/calendar/embed?src=one%40group.calendar.google.com"></iframe>'
            '<iframe src="https://www.google.com/calendar/embed?src=two%40group.calendar.google.com"></iframe>'
        ),
    ],
)
def test_sites_page_needs_exactly_one_calendar(monkeypatch, page):
    from app import google_calendar

    monkeypatch.setattr(google_calendar, "_download", lambda url, hosts, limit, msg: page)
    with pytest.raises(CalendarError):
        google_calendar.resolve_sites_page("https://sites.google.com/a/school/events")


def test_download_refuses_redirects_to_other_hosts(monkeypatch):
    from app import google_calendar

    class Redirect:
        status_code = 302
        headers = {"location": "https://169.254.169.254/latest/meta-data"}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(google_calendar.httpx, "stream", lambda *a, **k: Redirect())
    with pytest.raises(CalendarError):
        google_calendar._download("https://sites.google.com/a/school", {"sites.google.com"}, 1000, "too large")


def test_parse_expands_recurring_events_and_filters():
    start = datetime(2027, 1, 1, tzinfo=timezone.utc)
    end = datetime(2027, 3, 1, tzinfo=timezone.utc)
    found = parse_occurrences(SAMPLE, start, end, "America/New_York")
    practices = [o for o in found if o.uid == "practice-1"]
    assert len(practices) == 4
    assert practices[0].starts_at == datetime(2027, 1, 12, 22, 0, tzinfo=timezone.utc)
    concert = next(o for o in found if o.uid == "concert-1")
    assert concert.all_day
    assert concert.starts_at == datetime(2027, 1, 15, tzinfo=timezone.utc)
    assert matches_keyword(practices[0], "soccer")
    assert not matches_keyword(concert, "soccer")


def test_pages_and_source_flow(client):
    for path in ("/", "/sign-in"):
        assert client.get(path).status_code == 200
    assert "empty" in client.get("/calendar").text

    assert client.post("/children", data={"name": "Maya"}, follow_redirects=False).status_code == 303
    setup = client.get("/setup").text
    assert "Maya" in setup
    child_id = db.query_one("select id from children")["id"]

    response = client.post(
        "/sources",
        data={
            "child_id": child_id,
            "label": "Lincoln High",
            "calendar_url": "https://calendar.google.com/calendar/ical/school%40group.calendar.google.com/public/basic.ics",
            "keyword": "soccer",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "Lincoln High" in client.get("/setup").text
    month = client.get("/calendar?month=2027-01").text
    assert "Varsity soccer practice" in month
    assert "Winter concert" not in month

    source_id = db.query_one("select id from sources")["id"]
    client.post(f"/sources/{source_id}/delete")
    assert db.query("select * from events") == []


def test_rejects_non_google_source(client):
    client.post("/children", data={"name": "Leo"})
    child_id = db.query_one("select id from children")["id"]
    response = client.post(
        "/sources",
        data={"child_id": child_id, "label": "Other", "calendar_url": "https://example.com/a.ics"},
        follow_redirects=True,
    )
    assert "https://calendar.google.com/" in response.text
    assert db.query("select * from sources") == []


def test_cross_site_writes_are_refused(client):
    response = client.post("/children", data={"name": "Mallory"}, headers={"sec-fetch-site": "cross-site"})
    assert response.status_code == 403


def test_households_are_separate(client, monkeypatch):
    client.post("/children", data={"name": "Maya"})
    from app.identity import dev_viewer

    other = {**dev_viewer(), "sub": "user:other", "name": "Other"}
    monkeypatch.setattr(main, "get_identity", lambda headers: other)
    assert '<span class="dot" style="background: #2f6f5e"></span>Maya' not in client.get("/setup").text
    child_id = db.query_one("select id from children")["id"]
    client.post(f"/children/{child_id}/delete")
    assert db.query_one("select id from children where id = %s", (child_id,)) is not None


def test_cleanup_removes_only_test_children(tmp_path, monkeypatch):
    from conftest import remove_test_children

    monkeypatch.delenv("DATABASE_URL", raising=False)
    path = tmp_path / "cleanup.sqlite3"
    db.reset_for_tests(path)
    db.execute(
        "insert into households (id, owner_sub, name, time_zone, created_at) values (%s, %s, %s, %s, %s)",
        ("h1", "user:cleanup", "Household", "America/New_York", "2026-12-31T00:00:00+00:00"),
    )
    for child_id, name in (("c1", "Alex"), ("c2", "Logan")):
        db.execute(
            "insert into children (id, household_id, name, color, created_at) values (%s, %s, %s, %s, %s)",
            (child_id, "h1", name, "#2f6f5e", "2026-12-31T00:00:00+00:00"),
        )
    db.execute(
        "insert into sources (id, household_id, child_id, label, calendar_url, created_at) values (%s, %s, %s, %s, %s, %s)",
        ("s1", "h1", "c1", "Test source", "https://calendar.google.com/x", "2026-12-31T00:00:00+00:00"),
    )

    assert remove_test_children(path) == 1
    assert [c["name"] for c in db.query("select name from children")] == ["Logan"]
    assert db.query("select * from sources") == []
    assert remove_test_children(path) == 0


def test_poller_checks_sources_every_four_hours(client, monkeypatch):
    from app import poller

    client.post("/children", data={"name": "Poll Child"})
    child_id = db.query_one("select id from children where name = %s", ("Poll Child",))["id"]
    client.post(
        "/sources",
        data={
            "child_id": child_id,
            "label": "Polled",
            "calendar_url": "https://calendar.google.com/calendar/ical/p%40group.calendar.google.com/public/basic.ics",
        },
    )
    source = db.query_one("select * from sources where label = %s", ("Polled",))
    assert source["last_checked_at"]

    calls = []
    monkeypatch.setattr(main, "fetch_calendar", lambda url: calls.append(url) or SAMPLE)
    checked = datetime.fromisoformat(source["last_checked_at"])

    assert poller.poll_once(checked + timedelta(hours=3, minutes=59)) == 0
    assert calls == []
    assert poller.poll_once(checked + timedelta(hours=4)) == 1
    assert len(calls) == 1

    page = client.get("/setup").text
    assert "Refresh" not in page
    assert "Last checked" in page
    assert client.post(f"/sources/{source['id']}/sync").status_code in (404, 405)


def test_edit_child_and_source(client):
    client.post("/children", data={"name": "Mya"})
    child_id = db.query_one("select id from children where name = %s", ("Mya",))["id"]
    client.post(
        "/sources",
        data={
            "child_id": child_id,
            "label": "Shcool",
            "calendar_url": "https://calendar.google.com/calendar/ical/s%40group.calendar.google.com/public/basic.ics",
        },
    )
    source_id = db.query_one("select id from sources where label = %s", ("Shcool",))["id"]
    assert len(db.query("select * from events where source_id = %s", (source_id,))) == 5

    client.post(f"/children/{child_id}/edit", data={"name": "Maya R."})
    assert db.query_one("select name from children where id = %s", (child_id,))["name"] == "Maya R."
    client.post(f"/children/{child_id}/edit", data={"name": "  "})
    assert db.query_one("select name from children where id = %s", (child_id,))["name"] == "Maya R."

    response = client.post(
        f"/sources/{source_id}/edit",
        data={
            "label": "School soccer",
            "calendar_url": "https://calendar.google.com/calendar/ical/s%40group.calendar.google.com/public/basic.ics",
            "keyword": "soccer",
        },
        follow_redirects=True,
    )
    assert "Saved School soccer" in response.text
    saved = db.query_one("select * from sources where id = %s", (source_id,))
    assert (saved["label"], saved["keyword"]) == ("School soccer", "soccer")
    assert len(db.query("select * from events where source_id = %s", (source_id,))) == 4

    client.post(
        f"/sources/{source_id}/edit",
        data={"label": "School soccer", "calendar_url": "https://example.com/a.ics", "keyword": ""},
    )
    assert db.query_one("select keyword from sources where id = %s", (source_id,))["keyword"] == "soccer"


def test_cannot_edit_another_households_records(client, monkeypatch):
    from app.identity import dev_viewer

    client.post("/children", data={"name": "Owner Child"})
    child_id = db.query_one("select id from children where name = %s", ("Owner Child",))["id"]
    other = {**dev_viewer(), "sub": "user:intruder"}
    monkeypatch.setattr(main, "get_identity", lambda headers: other)
    client.post(f"/children/{child_id}/edit", data={"name": "Hacked"})
    assert db.query_one("select name from children where id = %s", (child_id,))["name"] == "Owner Child"
