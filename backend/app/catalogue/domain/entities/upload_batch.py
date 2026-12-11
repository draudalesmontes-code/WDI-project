"""Catalogue upload batch state record."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class UploadBatch:
    id: int
    status: str
    created_by_user_id: int
    confirmed_snapshot_id: int | None = None
