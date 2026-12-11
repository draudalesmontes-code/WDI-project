"""P0 contracts for immutable catalogue snapshots and active-pointer transitions.

These tests deliberately use the domain-facing snapshot service, not Flask or
SQLite. Persistence implementations must preserve the same observable rules.
"""

import pytest

from app.catalogue.domain.entities.catalogue_part import CataloguePart
from app.catalogue.domain.entities.catalogue_snapshot import SnapshotCatalog
from app.catalogue.domain.value_objects.part_number import PartNumber


def _part(number, description, price, stock):
    return CataloguePart(number, description, price, stock)


@pytest.fixture
def catalogue():
    return SnapshotCatalog(
        {
            "BRK-1001": _part("BRK-1001", "Brake pad", 1000, 2),
            "BRK-1002": _part("BRK-1002", "Oil filter", 500, 0),
        }
    )


def test_preview_does_not_change_active_snapshot(catalogue):
    """UC-CSV-AC-01 / BR-009."""
    before = catalogue.active_snapshot()

    preview = catalogue.preview(
        [_part("BRK-1001", "Updated brake pad", 1200, 3)]
    )

    assert catalogue.active_snapshot() == before
    assert preview.status == "PREVIEWED"


def test_confirm_creates_immutable_child_and_moves_active_pointer(catalogue):
    """UC-CSV-AC-04 / BR-009..010 / INV-004."""
    parent = catalogue.active_snapshot()
    preview = catalogue.preview(
        [_part("BRK-1001", "Updated brake pad", 1200, 3)]
    )

    child = catalogue.confirm(preview)

    assert child.id != parent.id
    assert child.parent_id == parent.id
    assert catalogue.active_snapshot_id == child.id
    assert child.parts["BRK-1001"]["list_price_cents"] == 1200
    assert isinstance(child.parts["BRK-1001"].part_number, PartNumber)
    assert child.parts["BRK-1002"] == parent.parts["BRK-1002"]
    assert catalogue.get_snapshot(parent.id).parts == parent.parts


def test_invalid_rows_are_not_applied_and_omitted_parts_are_retained(catalogue):
    """UC-CSV-AC-04 / BR-006 / BR-009 / INV-005."""
    preview = catalogue.preview(
        [
            _part("BRK-1001", "Updated brake pad", 1200, 3),
            {"part_number": "BAD", "description": "", "list_price_cents": -1, "stock_quantity": -1},
        ]
    )

    child = catalogue.confirm(preview)

    assert "BAD" not in child.parts
    assert set(child.parts) == {"BRK-1001", "BRK-1002"}


def test_confirm_once_is_idempotently_rejected(catalogue):
    """UC-CSV-AC-05 / BR-010 / confirmation idempotency invariant."""
    preview = catalogue.preview(
        [_part("BRK-1003", "Spark plug", 700, 1)]
    )
    child = catalogue.confirm(preview)

    with pytest.raises((ValueError, RuntimeError)):
        catalogue.confirm(preview)

    assert catalogue.active_snapshot_id == child.id
    assert catalogue.snapshot_count() == 2


def test_rollback_moves_pointer_to_parent_without_deleting_snapshots(catalogue):
    """UC-CSV-AC-07 / BR-010 / rollback transition."""
    parent = catalogue.active_snapshot()
    child = catalogue.confirm(
        catalogue.preview([_part("BRK-1003", "Spark plug", 700, 1)])
    )

    restored = catalogue.rollback()

    assert restored.id == parent.id
    assert catalogue.active_snapshot_id == parent.id
    assert catalogue.snapshot_count() == 2
    assert catalogue.get_snapshot(child.id).parts["BRK-1003"]["description"] == "Spark plug"


def test_root_snapshot_cannot_be_rolled_back(catalogue):
    """UC-CSV-AC-08 / rollback failure flow."""
    with pytest.raises((ValueError, RuntimeError)):
        catalogue.rollback()

    assert catalogue.active_snapshot_id == catalogue.root_snapshot_id
    assert catalogue.snapshot_count() == 1
