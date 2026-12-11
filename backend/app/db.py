"""SQLite lifecycle and minimal development seed data."""

from __future__ import annotations

from pathlib import Path
import sqlite3
from datetime import datetime, timezone

from .fixtures.seed_accounts import seed_accounts
from .database.migration_runner import apply_migrations


def connect(path: str | Path) -> sqlite3.Connection:
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize(connection: sqlite3.Connection) -> None:
    apply_migrations(connection)
    seed_accounts(connection)
    staff = connection.execute("SELECT id FROM users WHERE email = ?", ("staff@example.com",)).fetchone()[0]
    if connection.execute("SELECT 1 FROM app_state WHERE key = 'active_snapshot_id'").fetchone() is None:
        now = datetime.now(timezone.utc).isoformat()
        snapshot = connection.execute(
            "INSERT INTO catalogue_snapshots(parent_snapshot_id, source_upload_id, created_at, created_by_user_id) VALUES (NULL, NULL, ?, ?)",
            (now, staff),
        )
        snapshot_id = snapshot.lastrowid
        parts = (
            ("BRK-1001", "Brake pad", 1250, 4),
            ("BRK-1042", "Front brake disc", 2400, 2),
            ("FLT-2001", "Oil filter", 850, 0),
        )
        connection.executemany(
            "INSERT INTO catalogue_parts(snapshot_id, part_number, description, list_price_cents, stock_quantity) VALUES (?, ?, ?, ?, ?)",
            [(snapshot_id, *part) for part in parts],
        )
        connection.execute("INSERT INTO app_state(key, value) VALUES ('active_snapshot_id', ?)", (str(snapshot_id),))
        connection.commit()


def active_snapshot_id(connection: sqlite3.Connection) -> int:
    row = connection.execute("SELECT value FROM app_state WHERE key = 'active_snapshot_id'").fetchone()
    if row is None:
        raise RuntimeError("active catalogue is not configured")
    return int(row[0])
