"""Apply numbered SQL migrations once, recording successful versions."""

from datetime import datetime, timezone
from pathlib import Path
import sqlite3


MIGRATIONS_DIRECTORY = Path(__file__).with_name("migrations")


def apply_migrations(connection: sqlite3.Connection, directory: Path = MIGRATIONS_DIRECTORY) -> None:
    connection.execute(
        "CREATE TABLE IF NOT EXISTS schema_migrations "
        "(version TEXT PRIMARY KEY, applied_at TEXT NOT NULL)"
    )
    for migration in sorted(directory.glob("[0-9]*.sql")):
        applied = connection.execute(
            "SELECT 1 FROM schema_migrations WHERE version = ?", (migration.name,)
        ).fetchone()
        if applied:
            continue
        try:
            # executescript does not wrap statements in a transaction itself.
            connection.executescript("BEGIN IMMEDIATE;\n" + migration.read_text(encoding="utf-8"))
            connection.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (migration.name, datetime.now(timezone.utc).isoformat()),
            )
            connection.commit()
        except sqlite3.Error:
            connection.rollback()
            raise
