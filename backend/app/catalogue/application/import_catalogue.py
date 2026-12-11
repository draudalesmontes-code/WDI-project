"""Application orchestration for catalogue CSV preview and confirmation."""

from __future__ import annotations

import sqlite3

from app.catalogue.domain.csv_import import parse_csv, resolve_duplicates
from app.catalogue.infrastructure.catalogue_repository import CatalogueRepository


class ImportCatalogue:
    MAX_UPLOAD_BYTES = 1_000_000
    MAX_DECODED_BYTES = 1_000_000
    MAX_ROWS = 10_000

    def __init__(self, connection: sqlite3.Connection):
        self.repository = CatalogueRepository(connection)

    def preview_upload(self, file_data: str | bytes, *, actor_id: int):
        if isinstance(file_data, bytes):
            if not file_data:
                raise ValueError("CSV file is empty")
            if len(file_data) > self.MAX_UPLOAD_BYTES:
                raise ValueError("CSV file is too large")
        elif isinstance(file_data, str):
            if not file_data.strip():
                raise ValueError("CSV file is empty")
            if len(file_data.encode("utf-8")) > self.MAX_DECODED_BYTES:
                raise ValueError("CSV file is too large")
        else:
            raise TypeError("CSV input must be text or bytes")

        decoded_size = len(file_data) if isinstance(file_data, bytes) else len(file_data.encode("utf-8"))
        if decoded_size > self.MAX_DECODED_BYTES:
            raise ValueError("CSV file is too large")
        preview = parse_csv(file_data, max_rows=self.MAX_ROWS)
        resolved = resolve_duplicates(preview.accepted_rows)
        batch = self.repository.create_preview_batch(preview, resolved, actor_id=actor_id)
        return batch.id, preview, resolved

    def confirm_upload(self, batch_id: int, *, actor_id: int) -> int:
        return self.repository.confirm_batch(batch_id, actor_id=actor_id)

    def cancel_upload(self, batch_id: int, *, actor_id: int) -> None:
        self.repository.cancel_batch(batch_id, actor_id=actor_id)


__all__ = ["ImportCatalogue"]
