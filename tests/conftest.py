"""Cleanup that runs after the whole automated test run."""

import os
import sqlite3

import pytest

# Tests drive polling directly; the background thread stays off.
os.environ["CALENDAR_POLL"] = "0"

from app import db

# Children created only for testing. Browser test runs have left these in the
# local preview database, where they mix with the user's own data.
TEST_CHILD_NAMES = ("Alex",)


def remove_test_children(database_path, names=TEST_CHILD_NAMES) -> int:
    """Delete the named children, with their sources and events, from a local SQLite database."""
    if not database_path.exists():
        return 0
    conn = sqlite3.connect(database_path)
    try:
        conn.execute("pragma foreign_keys = on")
        removed = 0
        for name in names:
            for (child_id,) in conn.execute("select id from children where name = ?", (name,)).fetchall():
                conn.execute("delete from events where child_id = ?", (child_id,))
                conn.execute("delete from sources where child_id = ?", (child_id,))
                conn.execute("delete from children where id = ?", (child_id,))
                removed += 1
        conn.commit()
        return removed
    finally:
        conn.close()


@pytest.fixture(scope="session", autouse=True)
def clean_up_test_children():
    yield
    # Never touch a configured Postgres database; only the local preview file.
    if db.using_postgres():
        return
    removed = remove_test_children(db.ROOT / ".local-data" / "calendarconcierge.sqlite3")
    if removed:
        print(f"\nRemoved {removed} test child record(s) named {', '.join(TEST_CHILD_NAMES)}.")
