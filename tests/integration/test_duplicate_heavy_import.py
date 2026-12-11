"""UC-001 duplicate-heavy imports through the application service."""

from contextlib import closing
from pathlib import Path

import pytest
from app.catalogue.application.import_catalogue import ImportCatalogue
from app.catalogue.infrastructure.catalogue_repository import CatalogueRepository
from app.db import active_snapshot_id, connect, initialize


def parts(db, snapshot):
    return {key: (desc, cents, stock) for key, desc, cents, stock in db.execute(
        "SELECT part_number, description, list_price_cents, stock_quantity "
        "FROM catalogue_parts WHERE snapshot_id = ?", (snapshot,)
    )}


@pytest.mark.parametrize("rows", [1000, 5000, 10000])
@pytest.mark.parametrize("keys", [1, 100])
def test_duplicate_heavy_lifecycle(tmp_path, monkeypatch, rows, keys):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[2] / "scripts"))
    from verify_duplicate_imports import workload

    payload = workload(rows, keys)
    valid = rows * 9 // 10
    with closing(connect(tmp_path / "catalogue.db")) as db:
        initialize(db)
        service = ImportCatalogue(db)
        parent = active_snapshot_id(db)
        original = parts(db, parent)
        batch, preview, resolution = service.preview_upload(payload, actor_id=1)
        assert active_snapshot_id(db) == parent
        assert parts(db, parent) == original
        assert len(preview.accepted_rows) == valid
        assert len(preview.rejected_rows) == rows - valid
        assert len(resolution.effective_rows) == keys
        stored = db.execute(
            "SELECT row_number, part_number, accepted, error_reason, duplicate_warning "
            "FROM upload_rows WHERE batch_id = ? ORDER BY row_number", (batch,)
        ).fetchall()
        assert len(stored) == rows
        for i, (number, key, accepted, reason, warning) in enumerate(stored):
            assert number == i + 2
            assert accepted == (i < valid)
            assert warning and key in warning and f"row {number}" in warning
            if i >= valid:
                assert reason == "list_price is required"

        expected = original.copy()
        for i in range(valid - keys, valid):
            slot = i % keys
            key = f"PAD-{slot:03}" if slot else "BRK-1001"
            assert resolution.effective_rows[key].row_number == i + 2
            expected[key] = (f'Brake pad, "touring" revision {i}', 1200 + i, i % 37)
        child = service.confirm_upload(batch, actor_id=1)
        assert active_snapshot_id(db) == child != parent
        assert parts(db, child) == expected
        assert parts(db, parent) == original
        assert CatalogueRepository(db).rollback_active_snapshot() == parent
        assert active_snapshot_id(db) == parent
        assert parts(db, parent) == original
        assert parts(db, child) == expected
