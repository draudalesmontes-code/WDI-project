"""UC-001 SQLite preview, confirmation, cancellation, and rollback contracts."""

import sqlite3

import pytest

from app.catalogue.application.import_catalogue import ImportCatalogue
from app.catalogue.infrastructure.catalogue_repository import CatalogueRepository
from app.db import active_snapshot_id, connect, initialize


HEADER = "part_number,description,list_price,stock"


def csv_data(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "uc001.sqlite3"
    connection = connect(path)
    initialize(connection)
    yield connection
    connection.close()


def snapshot_count(connection):
    return connection.execute("SELECT COUNT(*) FROM catalogue_snapshots").fetchone()[0]


def test_preview_persists_outcomes_and_leaves_active_catalogue_unchanged(database):
    before_id = active_snapshot_id(database)
    before_parts = database.execute(
        "SELECT part_number, list_price_cents, stock_quantity FROM catalogue_parts WHERE snapshot_id = ? ORDER BY part_number",
        (before_id,),
    ).fetchall()

    batch_id, preview, resolved = ImportCatalogue(database).preview_upload(
        csv_data(
            "BRK-1042,First disc,10.00,1",
            "BRK-1042,Winning disc,12.00,2",
            "BRK-1042,Invalid later,,3",
            "NEW-1,New part,3.00,0",
        ),
        actor_id=1,
    )

    assert preview.accepted_rows[-1].part_number == "NEW-1"
    assert resolved.effective_rows["BRK-1042"].list_price_cents == 1200
    batch = database.execute("SELECT status FROM upload_batches WHERE id = ?", (batch_id,)).fetchone()
    rows = database.execute(
        "SELECT row_number, accepted, error_reason, duplicate_warning FROM upload_rows WHERE batch_id = ? ORDER BY row_number",
        (batch_id,),
    ).fetchall()

    assert batch[0] == "PREVIEWED"
    assert [row[0] for row in rows] == [2, 3, 4, 5]
    assert rows[2][1] == 0 and rows[2][2]
    assert rows[1][3] and rows[2][3]
    assert active_snapshot_id(database) == before_id
    assert snapshot_count(database) == 1
    assert database.execute(
        "SELECT part_number, list_price_cents, stock_quantity FROM catalogue_parts WHERE snapshot_id = ? ORDER BY part_number",
        (before_id,),
    ).fetchall() == before_parts


def test_confirm_creates_merged_child_and_applies_only_effective_valid_rows(database):
    service = ImportCatalogue(database)
    batch_id, _, _ = service.preview_upload(
        csv_data(
            "BRK-1001,Updated brake pad,13.00,5",
            "BRK-1042,First disc,10.00,1",
            "BRK-1042,Winning disc,12.00,2",
            "BAD-1,Invalid,,1",
        ),
        actor_id=1,
    )
    parent_id = active_snapshot_id(database)

    child_id = service.confirm_upload(batch_id, actor_id=1)

    assert child_id != parent_id
    assert active_snapshot_id(database) == child_id
    assert database.execute(
        "SELECT parent_snapshot_id FROM catalogue_snapshots WHERE id = ?", (child_id,)
    ).fetchone()[0] == parent_id
    child_parts = database.execute(
        "SELECT part_number, description, list_price_cents, stock_quantity FROM catalogue_parts WHERE snapshot_id = ?",
        (child_id,),
    ).fetchall()
    assert tuple(database.execute(
        "SELECT description, list_price_cents, stock_quantity FROM catalogue_parts WHERE snapshot_id = ? AND part_number = 'BRK-1042'",
        (child_id,),
    ).fetchone()) == ("Winning disc", 1200, 2)
    assert database.execute(
        "SELECT 1 FROM catalogue_parts WHERE snapshot_id = ? AND part_number = 'BAD-1'", (child_id,)
    ).fetchone() is None
    assert {row[0] for row in child_parts} == {"BRK-1001", "BRK-1042", "FLT-2001"}
    assert tuple(database.execute("SELECT status, confirmed_snapshot_id FROM upload_batches WHERE id = ?", (batch_id,)).fetchone()) == ("CONFIRMED", child_id)


def test_zero_effective_rows_are_rejected_without_child_or_pointer_change(database):
    service = ImportCatalogue(database)
    batch_id, _, _ = service.preview_upload(csv_data("BAD-1,Missing price,,1"), actor_id=1)
    before_id = active_snapshot_id(database)

    with pytest.raises(ValueError, match="zero effective valid rows"):
        service.confirm_upload(batch_id, actor_id=1)

    assert active_snapshot_id(database) == before_id
    assert snapshot_count(database) == 1
    assert tuple(database.execute("SELECT status, confirmed_snapshot_id FROM upload_batches WHERE id = ?", (batch_id,)).fetchone()) == ("PREVIEWED", None)


def test_confirm_failure_rolls_back_child_parts_pointer_and_batch(monkeypatch, tmp_path):
    class FailingConnection(sqlite3.Connection):
        fail_pointer_update = False

        def execute(self, sql, parameters=()):
            if self.fail_pointer_update and sql.startswith("UPDATE app_state"):
                raise sqlite3.OperationalError("injected persistence failure")
            return super().execute(sql, parameters)

    path = tmp_path / "uc001-failure.sqlite3"
    database = sqlite3.connect(str(path), factory=FailingConnection)
    database.row_factory = sqlite3.Row
    database.execute("PRAGMA foreign_keys = ON")
    initialize(database)
    batch_id, _, _ = ImportCatalogue(database).preview_upload(csv_data("NEW-1,New part,3.00,1"), actor_id=1)
    before_id = active_snapshot_id(database)
    database.fail_pointer_update = True

    with pytest.raises(sqlite3.OperationalError):
        ImportCatalogue(database).confirm_upload(batch_id, actor_id=1)

    assert active_snapshot_id(database) == before_id
    assert snapshot_count(database) == 1
    assert tuple(database.execute("SELECT status, confirmed_snapshot_id FROM upload_batches WHERE id = ?", (batch_id,)).fetchone()) == ("PREVIEWED", None)
    database.close()


def test_cancel_and_repeat_state_transitions_do_not_create_snapshots(database):
    service = ImportCatalogue(database)
    batch_id, _, _ = service.preview_upload(csv_data("NEW-1,New part,3.00,1"), actor_id=1)
    service.cancel_upload(batch_id, actor_id=1)

    assert database.execute("SELECT status FROM upload_batches WHERE id = ?", (batch_id,)).fetchone()[0] == "CANCELLED"
    with pytest.raises(ValueError, match="no longer previewable"):
        service.confirm_upload(batch_id, actor_id=1)
    with pytest.raises(ValueError, match="no longer previewable"):
        service.cancel_upload(batch_id, actor_id=1)
    assert snapshot_count(database) == 1


def test_successive_imports_and_rollback_retain_all_snapshots(database):
    service = ImportCatalogue(database)
    first_batch, _, _ = service.preview_upload(csv_data("NEW-1,First,3.00,1"), actor_id=1)
    first_id = service.confirm_upload(first_batch, actor_id=1)
    second_batch, _, _ = service.preview_upload(csv_data("NEW-2,Second,4.00,0"), actor_id=1)
    second_id = service.confirm_upload(second_batch, actor_id=1)

    restored_id = CatalogueRepository(database).rollback_active_snapshot()

    assert restored_id == first_id
    assert second_id != first_id
    assert active_snapshot_id(database) == first_id
    assert snapshot_count(database) == 3
    assert database.execute("SELECT 1 FROM catalogue_snapshots WHERE id = ?", (second_id,)).fetchone() is not None
    assert tuple(database.execute("SELECT stock_quantity FROM catalogue_parts WHERE snapshot_id = ? AND part_number = 'NEW-1'", (first_id,)).fetchone()) == (1,)
