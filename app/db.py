"""Database access for CalendarConcierge.

Uses Postgres when DATABASE_URL is set (the published app) and a local SQLite
file otherwise, so the prototype runs on a developer machine with no setup.
Every query uses bound parameters.
"""

from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIGRATIONS = ROOT / "migrations"
LOCAL_DB = ROOT / ".local-data" / "calendarconcierge.sqlite3"

_lock = threading.Lock()
_initialized = False


def database_url() -> str:
    return os.environ.get("DATABASE_URL", "").strip()


def using_postgres() -> bool:
    return database_url() != ""


def _published() -> bool:
    return os.environ.get("CURSOR_APP_ID", "").strip() != ""


def _sqlite_schema(sql: str) -> str:
    return sql.replace("timestamptz", "text").replace("now()", "CURRENT_TIMESTAMP")


def _migration_files() -> list[Path]:
    return sorted(MIGRATIONS.glob("*.sql"))


def initialize() -> None:
    """Create the schema. Safe to call more than once."""
    global _initialized
    with _lock:
        if _initialized:
            return
        if using_postgres():
            import psycopg

            with psycopg.connect(database_url()) as conn:
                conn.execute(
                    "create table if not exists schema_migrations "
                    "(name text primary key, applied_at timestamptz not null default now())"
                )
                done = {row[0] for row in conn.execute("select name from schema_migrations")}
                for path in _migration_files():
                    if path.name in done:
                        continue
                    conn.execute(path.read_text())
                    conn.execute("insert into schema_migrations (name) values (%s)", (path.name,))
                conn.commit()
        else:
            if _published():
                raise RuntimeError("DATABASE_URL is not set for the published app")
            LOCAL_DB.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(LOCAL_DB)
            try:
                conn.execute(
                    "create table if not exists schema_migrations "
                    "(name text primary key, applied_at text not null default CURRENT_TIMESTAMP)"
                )
                done = {row[0] for row in conn.execute("select name from schema_migrations")}
                for path in _migration_files():
                    if path.name in done:
                        continue
                    schema = _sqlite_schema(path.read_text())
                    # SQLite has no "add column if not exists".
                    if "add column if not exists" in schema:
                        table, column = "sources", "last_checked_at"
                        columns = {row[1] for row in conn.execute(f"pragma table_info({table})")}
                        if column in columns:
                            schema = ""
                        else:
                            schema = schema.replace("add column if not exists", "add column")
                    if schema:
                        conn.executescript(schema)
                    conn.execute("insert into schema_migrations (name) values (?)", (path.name,))
                conn.commit()
            finally:
                conn.close()
        _initialized = True


def reset_for_tests(path: Path) -> None:
    """Point the local database at a fresh file. Tests only."""
    global LOCAL_DB, _initialized
    LOCAL_DB = path
    _initialized = False


@contextmanager
def connection():
    initialize()
    if using_postgres():
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(database_url(), row_factory=dict_row) as conn:
            yield conn
            conn.commit()
    else:
        conn = sqlite3.connect(LOCAL_DB)
        conn.row_factory = sqlite3.Row
        conn.execute("pragma foreign_keys = on")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()


def _adapt(sql: str) -> str:
    return sql if using_postgres() else sql.replace("%s", "?")


def query(sql: str, params: tuple = ()) -> list[dict]:
    with connection() as conn:
        rows = conn.execute(_adapt(sql), params).fetchall()
        return [dict(row) for row in rows]


def query_one(sql: str, params: tuple = ()) -> dict | None:
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql: str, params: tuple = ()) -> None:
    with connection() as conn:
        conn.execute(_adapt(sql), params)
