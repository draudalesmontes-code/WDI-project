"""SQLite persistence adapter for catalogue batches and snapshots."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from functools import cache
from pathlib import Path
from typing import LiteralString

from app.catalogue.domain.csv_import import AcceptedRow, DuplicateResolution, ImportPreview, resolve_duplicates
from app.catalogue.domain.entities.upload_batch import UploadBatch


@cache
def _catalogue_sql(name: LiteralString) -> str:
    return (Path(__file__).parent / "queries" / "catalogue" / f"{name}.sql").read_text(encoding="utf-8")


class CatalogueRepository:
    """Keep SQL and transaction boundaries outside catalogue application services."""

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def create_preview_batch(
        self,
        preview: ImportPreview,
        resolved: DuplicateResolution,
        *,
        actor_id: int,
    ) -> UploadBatch:
        now = datetime.now(timezone.utc).isoformat()
        with self.connection:
            cursor = self.connection.execute(
                "INSERT INTO upload_batches(created_by_user_id, status, created_at) VALUES (?, 'PREVIEWED', ?)",
                (actor_id, now),
            )
            batch_id = int(cursor.lastrowid)
            for row in preview.accepted_rows:
                warning = next((w.message for w in resolved.warnings if w.row_number == row.row_number), None)
                warning = warning or row.duplicate_warning
                self.connection.execute(
                    _catalogue_sql("insert_accepted_row"),
                    (batch_id, row.row_number, row.part_number, row.description,
                     row.list_price_cents, row.stock_quantity, warning),
                )
            for row in preview.rejected_rows:
                self.connection.execute(
                    _catalogue_sql("insert_rejected_row"),
                    (batch_id, row.row_number, row.part_number, row.reason, row.duplicate_warning),
                )
        return UploadBatch(batch_id, "PREVIEWED", actor_id)

    def _require_previewed_batch(self, batch_id: int, actor_id: int) -> None:
        batch = self.connection.execute(
            "SELECT status FROM upload_batches WHERE id = ? AND created_by_user_id = ?",
            (batch_id, actor_id),
        ).fetchone()
        if batch is None:
            raise ValueError("upload batch not found")
        if batch[0] != "PREVIEWED":
            raise ValueError("upload batch is no longer previewable")

    def _copy_active_snapshot(self, batch_id: int, actor_id: int) -> int:
        active = self.connection.execute("SELECT value FROM app_state WHERE key = 'active_snapshot_id'").fetchone()
        if active is None:
            raise ValueError("active snapshot is not configured")
        parent_id = int(active[0])
        now = datetime.now(timezone.utc).isoformat()
        cursor = self.connection.execute(
            _catalogue_sql("create_snapshot"),
            (parent_id, batch_id, now, actor_id),
        )
        snapshot_id = int(cursor.lastrowid)
        self.connection.execute(
            _catalogue_sql("copy_snapshot_parts"),
            (snapshot_id, parent_id),
        )
        return snapshot_id

    def _merge_preview_parts(self, batch_id: int, snapshot_id: int) -> None:
        rows = self.connection.execute(
            _catalogue_sql("select_accepted_rows"),
            (batch_id,),
        ).fetchall()
        accepted = [
            AcceptedRow(int(row[0]), str(row[1]), str(row[2]), int(row[3]), int(row[4]))
            for row in rows
        ]
        effective = resolve_duplicates(accepted).effective_rows
        if not effective:
            raise ValueError("cannot confirm a preview with zero effective valid rows")
        for part in effective.values():
            self.connection.execute(
                _catalogue_sql("merge_part"),
                (snapshot_id, str(part.part_number), part.description, part.list_price_cents, part.stock_quantity),
            )

    def confirm_batch(self, batch_id: int, *, actor_id: int) -> int:
        """Publish one immutable child snapshot in one SQLite transaction."""
        db = self.connection
        db.execute("BEGIN IMMEDIATE")
        try:
            self._require_previewed_batch(batch_id, actor_id)
            snapshot_id = self._copy_active_snapshot(batch_id, actor_id)
            self._merge_preview_parts(batch_id, snapshot_id)
            db.execute(
                "UPDATE app_state SET value = ? WHERE key = 'active_snapshot_id'", (str(snapshot_id),)
            )
            db.execute(
                "UPDATE upload_batches SET status = 'CONFIRMED', confirmed_snapshot_id = ? WHERE id = ?",
                (snapshot_id, batch_id),
            )
            db.commit()
            return snapshot_id
        except Exception:
            db.rollback()
            raise

    def cancel_batch(self, batch_id: int, *, actor_id: int) -> None:
        with self.connection:
            self._require_previewed_batch(batch_id, actor_id)
            self.connection.execute(
                "UPDATE upload_batches SET status = 'CANCELLED' WHERE id = ?",
                (batch_id,),
            )

    def rollback_active_snapshot(self) -> int:
        db = self.connection
        db.execute("BEGIN IMMEDIATE")
        try:
            active = db.execute(_catalogue_sql("rollback_parent")).fetchone()
            if active is None or active[0] is None:
                raise ValueError("root snapshot cannot be rolled back")
            db.execute("UPDATE app_state SET value = ? WHERE key = 'active_snapshot_id'", (str(active[0]),))
            db.commit()
            return int(active[0])
        except Exception:
            db.rollback()
            raise


__all__ = ["CatalogueRepository"]
