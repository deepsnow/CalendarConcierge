"""CalendarConcierge prototype web app."""

from __future__ import annotations

import calendar as cal
import uuid
from datetime import date, datetime, timedelta, timezone
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app import db
from app.google_calendar import (
    CalendarError,
    fetch_calendar,
    matches_keyword,
    normalize_google_url,
    parse_occurrences,
)
from app import poller
from app.identity import get_identity

BASE = Path(__file__).resolve().parent
SYNC_WINDOW_PAST_DAYS = 60
SYNC_WINDOW_FUTURE_DAYS = 400
MAX_CHILDREN = 20
MAX_SOURCES = 40
CHILD_COLORS = ["#2f6f5e", "#b5542a", "#3b5b92", "#8a4f9e", "#a07d1c", "#4f7d8a"]

@asynccontextmanager
async def lifespan(_: FastAPI):
    db.initialize()
    poller.start()
    yield
    poller.stop()


app = FastAPI(title="CalendarConcierge", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")


@app.middleware("http")
async def guard_writes(request: Request, call_next):
    # Refuse state-changing requests that a browser says came from another site.
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        site = request.headers.get("sec-fetch-site")
        if site is not None and site not in ("same-origin", "none"):
            return Response("Cross-site request refused.", status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "same-origin"
    return response


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def parse_stored(value) -> datetime | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(str(value)).astimezone(timezone.utc)


def viewer(request: Request) -> dict:
    return get_identity(request.headers)


def page(request: Request, name: str, identity: dict, status_code: int = 200, **context) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        name,
        {"identity": identity, "path": request.url.path, **context},
        status_code=status_code,
    )


def sign_in_redirect(request: Request) -> RedirectResponse:
    return RedirectResponse("/sign-in?" + urlencode({"next": request.url.path}), status_code=303)


def household_for(identity: dict) -> dict:
    found = db.query_one("select * from households where owner_sub = %s", (identity["sub"],))
    if found:
        return found
    household = {
        "id": uuid.uuid4().hex,
        "owner_sub": identity["sub"],
        "name": "My household",
        "time_zone": "America/New_York",
    }
    db.execute(
        "insert into households (id, owner_sub, name, time_zone, created_at) values (%s, %s, %s, %s, %s)",
        (household["id"], household["owner_sub"], household["name"], household["time_zone"], now_iso()),
    )
    return db.query_one("select * from households where id = %s", (household["id"],))


def children_of(household_id: str) -> list[dict]:
    return db.query("select * from children where household_id = %s order by created_at, name", (household_id,))


def sources_of(household_id: str) -> list[dict]:
    return db.query(
        "select s.*, c.name as child_name, c.color as child_color, "
        "(select count(*) from events e where e.source_id = s.id) as event_count "
        "from sources s join children c on c.id = s.child_id "
        "where s.household_id = %s order by s.created_at",
        (household_id,),
    )


def owned_source(household_id: str, source_id: str) -> dict | None:
    return db.query_one("select * from sources where id = %s and household_id = %s", (source_id, household_id))


def sync_source(source: dict, time_zone: str) -> None:
    """Fetch a source's calendar and replace its events on the canonical calendar."""
    now = datetime.now(timezone.utc)
    try:
        data = fetch_calendar(source["calendar_url"])
        occurrences = parse_occurrences(
            data,
            now - timedelta(days=SYNC_WINDOW_PAST_DAYS),
            now + timedelta(days=SYNC_WINDOW_FUTURE_DAYS),
            time_zone,
        )
    except CalendarError as error:
        db.execute(
            "update sources set status = %s, last_error = %s, last_checked_at = %s where id = %s",
            ("error", str(error), now.isoformat(), source["id"]),
        )
        return
    kept = [o for o in occurrences if matches_keyword(o, source["keyword"])]
    with db.connection() as conn:
        adapt = db._adapt
        conn.execute(adapt("delete from events where source_id = %s"), (source["id"],))
        for o in kept:
            conn.execute(
                adapt(
                    "insert into events (id, household_id, source_id, child_id, uid, title, location, "
                    "starts_at, ends_at, all_day) values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
                ),
                (
                    uuid.uuid4().hex,
                    source["household_id"],
                    source["id"],
                    source["child_id"],
                    o.uid,
                    o.title,
                    o.location,
                    o.starts_at.isoformat(),
                    o.ends_at.isoformat(),
                    o.all_day,
                ),
            )
        conn.execute(
            adapt(
                "update sources set status = %s, last_error = %s, last_synced_at = %s, last_checked_at = %s "
                "where id = %s"
            ),
            ("ok", "", now.isoformat(), now.isoformat(), source["id"]),
        )


def safe_next(value: str | None) -> str:
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return "/calendar"


# Pages


@app.get("/", response_class=HTMLResponse)
def landing(request: Request):
    return page(request, "landing.html", viewer(request))


@app.get("/sign-in", response_class=HTMLResponse)
def sign_in(request: Request, next: str | None = None):
    identity = viewer(request)
    return page(request, "sign_in.html", identity, next=safe_next(next))


@app.get("/calendar", response_class=HTMLResponse)
def month_view(request: Request, month: str | None = None, child: str | None = None):
    identity = viewer(request)
    if not identity["verified"]:
        return sign_in_redirect(request)
    household = household_for(identity)
    zone = ZoneInfo(household["time_zone"])
    today = datetime.now(zone).date()
    try:
        year, mon = (int(p) for p in month.split("-")) if month else (today.year, today.month)
        first = date(year, mon, 1)
    except (ValueError, TypeError):
        first = date(today.year, today.month, 1)
    weeks = cal.Calendar(firstweekday=6).monthdatescalendar(first.year, first.month)
    grid_start = datetime.combine(weeks[0][0], datetime.min.time(), tzinfo=zone)
    grid_end = datetime.combine(weeks[-1][-1] + timedelta(days=1), datetime.min.time(), tzinfo=zone)

    children = children_of(household["id"])
    selected = child if child and any(c["id"] == child for c in children) else None
    rows = db.query(
        "select e.*, c.name as child_name, c.color as child_color, s.label as source_label "
        "from events e join children c on c.id = e.child_id join sources s on s.id = e.source_id "
        "where e.household_id = %s order by e.all_day desc, e.starts_at",
        (household["id"],),
    )
    by_day: dict[date, list[dict]] = {}
    for row in rows:
        if selected and row["child_id"] != selected:
            continue
        start = parse_stored(row["starts_at"])
        end = parse_stored(row["ends_at"]) or start
        if row["all_day"]:
            if end.replace(tzinfo=None) <= grid_start.replace(tzinfo=None) or start.replace(tzinfo=None) >= grid_end.replace(tzinfo=None):
                continue
        elif end <= grid_start.astimezone(timezone.utc) or start >= grid_end.astimezone(timezone.utc):
            continue
        if row["all_day"]:
            start = start.replace(tzinfo=None)
            end = end.replace(tzinfo=None)
            local_start = start
            local_end = end
        else:
            local_start = start.astimezone(zone)
            local_end = end.astimezone(zone)
        last = (local_end - timedelta(seconds=1)).date() if local_end > local_start else local_start.date()
        day = local_start.date()
        while day <= last:
            by_day.setdefault(day, []).append(
                {
                    **row,
                    "time_label": "All day" if row["all_day"] else local_start.strftime("%-I:%M %p"),
                }
            )
            day += timedelta(days=1)

    previous = (first - timedelta(days=1)).replace(day=1)
    following = (first + timedelta(days=32)).replace(day=1)
    sources = sources_of(household["id"])
    return page(
        request,
        "calendar.html",
        identity,
        household=household,
        month_label=first.strftime("%B %Y"),
        weeks=weeks,
        month=first.month,
        shown=f"{first.year}-{first.month:02d}",
        today=today,
        by_day=by_day,
        children=children,
        selected=selected,
        sources=sources,
        failing=[s for s in sources if s["status"] == "error"],
        previous=f"{previous.year}-{previous.month:02d}",
        following=f"{following.year}-{following.month:02d}",
        current=f"{today.year}-{today.month:02d}",
    )


@app.get("/setup", response_class=HTMLResponse)
def setup(request: Request, error: str | None = None, notice: str | None = None):
    identity = viewer(request)
    if not identity["verified"]:
        return sign_in_redirect(request)
    household = household_for(identity)
    zone = ZoneInfo(household["time_zone"])
    sources = sources_of(household["id"])
    for source in sources:
        checked = parse_stored(source["last_checked_at"]) or parse_stored(source["last_synced_at"])
        source["checked_label"] = checked.astimezone(zone).strftime("%b %-d, %Y at %-I:%M %p") if checked else "Not yet"
        source["next_label"] = (
            (checked + poller.POLL_INTERVAL).astimezone(zone).strftime("%-I:%M %p") if checked else "Soon"
        )
    return page(
        request,
        "setup.html",
        identity,
        household=household,
        children=children_of(household["id"]),
        sources=sources,
        error=error,
        notice=notice,
    )


@app.get("/sources")
def sources_page(request: Request):
    # Source management now lives on the combined Children and sources page.
    query = f"?{request.url.query}" if request.url.query else ""
    return RedirectResponse(f"/setup{query}", status_code=308)


# Actions


def back(path: str, **params) -> RedirectResponse:
    return RedirectResponse(path + ("?" + urlencode(params) if params else ""), status_code=303)


@app.post("/children")
async def add_child(request: Request):
    identity = viewer(request)
    if not identity["verified"]:
        return sign_in_redirect(request)
    household = household_for(identity)
    form = await request.form()
    name = str(form.get("name", "")).strip()[:60]
    if name == "":
        return back("/setup", error="Enter the child's name or nickname.")
    existing = children_of(household["id"])
    if len(existing) >= MAX_CHILDREN:
        return back("/setup", error=f"This prototype supports up to {MAX_CHILDREN} children.")
    db.execute(
        "insert into children (id, household_id, name, color, created_at) values (%s, %s, %s, %s, %s)",
        (uuid.uuid4().hex, household["id"], name, CHILD_COLORS[len(existing) % len(CHILD_COLORS)], now_iso()),
    )
    return back("/setup", notice=f"Added {name}.")


@app.post("/children/{child_id}/edit")
async def edit_child(request: Request, child_id: str):
    identity = viewer(request)
    if not identity["verified"]:
        return sign_in_redirect(request)
    household = household_for(identity)
    child = db.query_one("select * from children where id = %s and household_id = %s", (child_id, household["id"]))
    if child is None:
        return back("/setup", error="That child is not in your household.")
    form = await request.form()
    name = str(form.get("name", "")).strip()[:60]
    if name == "":
        return back("/setup", error="Enter the child's name or nickname.")
    db.execute("update children set name = %s where id = %s and household_id = %s", (name, child_id, household["id"]))
    return back("/setup", notice=f"Renamed {child['name']} to {name}." if name != child["name"] else f"{name} is unchanged.")


@app.post("/children/{child_id}/delete")
def delete_child(request: Request, child_id: str):
    identity = viewer(request)
    if not identity["verified"]:
        return sign_in_redirect(request)
    household = household_for(identity)
    child = db.query_one("select * from children where id = %s and household_id = %s", (child_id, household["id"]))
    if child is None:
        return back("/setup", error="That child is not in your household.")
    with db.connection() as conn:
        for table in ("events", "sources"):
            conn.execute(db._adapt(f"delete from {table} where child_id = %s and household_id = %s"), (child_id, household["id"]))
        conn.execute(db._adapt("delete from children where id = %s"), (child_id,))
    return back("/setup", notice=f"Removed {child['name']} and their sources.")


@app.post("/sources")
async def add_source(request: Request):
    identity = viewer(request)
    if not identity["verified"]:
        return sign_in_redirect(request)
    household = household_for(identity)
    form = await request.form()
    return_to = "/setup"
    child_id = str(form.get("child_id", ""))
    label = str(form.get("label", "")).strip()[:80]
    keyword = str(form.get("keyword", "")).strip()[:60]
    child = db.query_one("select * from children where id = %s and household_id = %s", (child_id, household["id"]))
    if child is None:
        return back(return_to, error="Choose which child this calendar is for.")
    if label == "":
        return back(return_to, error="Give this source a name, such as the school or team.")
    try:
        url = normalize_google_url(str(form.get("calendar_url", "")))
    except CalendarError as error:
        return back(return_to, error=str(error))
    if len(sources_of(household["id"])) >= MAX_SOURCES:
        return back(return_to, error=f"This prototype supports up to {MAX_SOURCES} sources.")
    source_id = uuid.uuid4().hex
    db.execute(
        "insert into sources (id, household_id, child_id, label, calendar_url, keyword, created_at) "
        "values (%s, %s, %s, %s, %s, %s, %s)",
        (source_id, household["id"], child_id, label, url, keyword, now_iso()),
    )
    sync_source(owned_source(household["id"], source_id), household["time_zone"])
    saved = owned_source(household["id"], source_id)
    if saved["status"] == "error":
        return back(return_to, error=f"Saved {label}, but it could not be read: {saved['last_error']}")
    return back(return_to, notice=f"Added {label} and updated the canonical calendar.")


@app.post("/sources/{source_id}/edit")
async def edit_source(request: Request, source_id: str):
    identity = viewer(request)
    if not identity["verified"]:
        return sign_in_redirect(request)
    household = household_for(identity)
    source = owned_source(household["id"], source_id)
    if source is None:
        return back("/setup", error="That source is not in your household.")
    form = await request.form()
    label = str(form.get("label", "")).strip()[:80]
    keyword = str(form.get("keyword", "")).strip()[:60]
    if label == "":
        return back("/setup", error="Give this source a name, such as the school or team.")
    try:
        url = normalize_google_url(str(form.get("calendar_url", "")))
    except CalendarError as error:
        return back("/setup", error=str(error))
    db.execute(
        "update sources set label = %s, keyword = %s, calendar_url = %s where id = %s and household_id = %s",
        (label, keyword, url, source_id, household["id"]),
    )
    # Re-read the source so the canonical calendar reflects the new address or keyword now.
    sync_source(owned_source(household["id"], source_id), household["time_zone"])
    saved = owned_source(household["id"], source_id)
    if saved["status"] == "error":
        return back("/setup", error=f"Saved {label}, but it could not be read: {saved['last_error']}")
    return back("/setup", notice=f"Saved {label} and updated the canonical calendar.")


@app.post("/sources/{source_id}/delete")
def delete_source(request: Request, source_id: str):
    identity = viewer(request)
    if not identity["verified"]:
        return sign_in_redirect(request)
    household = household_for(identity)
    source = owned_source(household["id"], source_id)
    if source is None:
        return back("/setup", error="That source is not in your household.")
    with db.connection() as conn:
        conn.execute(db._adapt("delete from events where source_id = %s"), (source_id,))
        conn.execute(db._adapt("delete from sources where id = %s"), (source_id,))
    return back("/setup", notice=f"Removed {source['label']} and its events.")


@app.get("/healthz")
def healthz():
    return {"ok": True}
