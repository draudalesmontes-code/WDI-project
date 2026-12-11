"""Immutable in-memory catalogue snapshot state transitions."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType

from .catalogue_part import CataloguePart


class SnapshotStatus(str, Enum):
    PREVIEWED = "PREVIEWED"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"


def _to_part(value: CataloguePart | Mapping[str, object]) -> CataloguePart:
    return value if isinstance(value, CataloguePart) else CataloguePart.from_mapping(value)


def _freeze_parts(
    parts: Mapping[str, CataloguePart | Mapping[str, object]],
) -> Mapping[str, CataloguePart]:
    converted = {}
    for part in parts.values():
        typed_part = _to_part(part)
        converted[typed_part.part_number] = typed_part
    return MappingProxyType(converted)


@dataclass(frozen=True)
class CatalogueSnapshot:
    id: int
    parent_id: int | None
    parts: Mapping[str, CataloguePart]


@dataclass(frozen=True)
class SnapshotPreview:
    preview_id: int
    parts: tuple[CataloguePart, ...]
    status: SnapshotStatus = SnapshotStatus.PREVIEWED


class SnapshotCatalog:
    """In-memory model of the approved immutable snapshot protocol."""

    def __init__(self, initial_parts: Mapping[str, CataloguePart | Mapping[str, object]]):
        self._snapshots = {1: CatalogueSnapshot(1, None, _freeze_parts(initial_parts))}
        self.root_snapshot_id = 1
        self.active_snapshot_id = 1
        self._next_id = 2
        self._next_preview_id = 1
        self._confirmed_previews: set[int] = set()

    def active_snapshot(self) -> CatalogueSnapshot:
        return self._snapshots[self.active_snapshot_id]

    def get_snapshot(self, snapshot_id: int) -> CatalogueSnapshot:
        try:
            return self._snapshots[snapshot_id]
        except KeyError as exc:
            raise ValueError(f"Unknown snapshot: {snapshot_id}") from exc

    def preview(self, parts: Sequence[CataloguePart | Mapping[str, object]]) -> SnapshotPreview:
        converted = []
        for part in parts:
            try:
                converted.append(_to_part(part))
            except (TypeError, ValueError):
                # The import boundary excludes invalid rows; a malformed row
                # must not prevent valid rows from being staged.
                continue
        preview = SnapshotPreview(self._next_preview_id, tuple(converted))
        self._next_preview_id += 1
        return preview

    def confirm(self, preview: SnapshotPreview) -> CatalogueSnapshot:
        if not isinstance(preview, SnapshotPreview):
            raise TypeError("confirm expects a snapshot preview")
        if preview.status is not SnapshotStatus.PREVIEWED or preview.preview_id in self._confirmed_previews:
            raise ValueError("snapshot preview has already been confirmed")
        if not preview.parts:
            raise ValueError("cannot confirm a preview with zero effective valid rows")
        merged = dict(self.active_snapshot().parts)
        for part in preview.parts:
            merged[part.part_number] = part
        snapshot_id = self._next_id
        self._next_id += 1
        child = CatalogueSnapshot(snapshot_id, self.active_snapshot_id, _freeze_parts(merged))
        self._snapshots[snapshot_id] = child
        self.active_snapshot_id = snapshot_id
        self._confirmed_previews.add(preview.preview_id)
        return child

    def rollback(self) -> CatalogueSnapshot:
        current = self.active_snapshot()
        if current.parent_id is None:
            raise ValueError("root snapshot cannot be rolled back")
        self.active_snapshot_id = current.parent_id
        return self.active_snapshot()

    def snapshot_count(self) -> int:
        return len(self._snapshots)


__all__ = [
    "CatalogueSnapshot",
    "SnapshotCatalog",
    "SnapshotPreview",
    "SnapshotStatus",
]
