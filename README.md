# CalendarConcierge

CalendarConcierge helps parents keep up with their children's extracurricular schedules. It gathers the schedules that schools, teams, and instructors publish and shows the household one up-to-date calendar.

In this project, the **canonical calendar** is the built-in CalendarConcierge calendar. A household's preferred calendar, such as its own Google or Outlook calendar, is a separate thing.

## Prototype

The first prototype is a Python web app with these pages:

- **Welcome** (`/`): an introduction to CalendarConcierge.
- **Sign in** (`/sign-in`): shows the signed-in viewer. The published app uses Grok Build sign-in.
- **Canonical calendar** (`/calendar`): a month view of every tracked event, with filters for each child.
- **Children and sources** (`/setup`): add, rename, or remove children, link a shared Google calendar to each child, and edit or remove sources. A background task on the server checks every source for changes every four hours. The old `/sources` address redirects here.

The prototype supports one source type: shared, external calendars from Google, such as a public school's athletics calendar. Paste the calendar's public or secret address in iCal format, its embed link, or the address of a public Google Sites page that shows one calendar. An optional keyword limits a busy calendar to one team or activity.

### How it is built

- Server: Python with FastAPI, Jinja templates, and plain CSS. Custom server-side code is Python.
- Calendar reading: `icalendar` and `recurring-ical-events`, with repeating events expanded.
- Data: Postgres when `DATABASE_URL` is set, and a local SQLite file in `.local-data/` otherwise.
- Sign-in: the published app verifies the Grok Build identity token on each request. Locally, a simulated viewer named Dev Viewer stands in.

### Run locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 43127
```

Then open http://127.0.0.1:43127.

To try it, add a child and use Google's public US holidays calendar:
`https://calendar.google.com/calendar/ical/en.usa%23holiday%40group.v.calendar.google.com/public/basic.ics`

Or use a school athletics page on Google Sites:
`https://sites.google.com/a/mdirss.org/mdihsevents/school-events/athletic-contests`

### Tests

```bash
.venv/bin/python -m pytest -q
```

## Other contents

- `docs/app-names.md`: the name suggestions that led to CalendarConcierge.
- `docs/architecture.md`: the recommended architecture, security design, and compliance targets.
- `cost-estimates/`: the four operating-cost estimates for publishing in Grok and for running on AWS.
- `prompt-history/`: a timestamped record of each prompt and its response.
- `AGENTS.md`: instructions for agents working in this project.
- `.cursor/hooks.json` and `.cursor/hooks/record-prompt.mjs`: automatic recording of prompts and responses. The recorder needs Node.js on your PATH.
