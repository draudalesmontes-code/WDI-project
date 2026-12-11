from contextlib import closing
from dataclasses import asdict

import pytest

from app.catalogue.application.search_catalogue import MAX_RESULTS, search_catalogue
from app.db import active_snapshot_id, connect, initialize


@pytest.fixture
def db():
    with closing(connect(":memory:")) as connection:
        initialize(connection)
        yield connection


def test_literal_prefix_projection_and_snapshot_switch(db):
    snapshot = active_snapshot_id(db)
    db.execute("INSERT INTO catalogue_parts VALUES (?, ?, ?, ?, ?)",
               (snapshot, "MiX%_1", "Mix sleeve", 5, 83741))
    for query in (" mix ", "MIX%_", "mIx s"):
        result, = search_catalogue(db, query, "BRONZE")
        assert asdict(result) == dict(part_number="MiX%_1", description="Mix sleeve",
                                      price="0.05 ex VAT", stock_status="In stock")
    for query in ("%", "_", "sleeve", "BRK\x00tail", "' OR 1=1 --"):
        assert search_catalogue(db, query, "BRONZE") == []
    db.execute("INSERT INTO catalogue_snapshots(created_at, created_by_user_id) "
               "SELECT created_at, created_by_user_id FROM catalogue_snapshots WHERE id=?", (snapshot,))
    db.execute("UPDATE app_state SET value=last_insert_rowid() WHERE key='active_snapshot_id'")
    assert search_catalogue(db, "mix", "BRONZE") == []


def test_actual_query_uses_both_prefix_ranges_and_caps_results(db):
    snapshot = active_snapshot_id(db)
    db.executemany("INSERT INTO catalogue_parts VALUES (?, ?, ?, ?, ?)",
                   ((snapshot, f"P{i:05}", f"Part {i:05}", 100, 1) for i in range(5000)))
    db.execute("ANALYZE")
    statements = []
    db.set_trace_callback(statements.append)
    results = search_catalogue(db, "p", "BRONZE")
    db.set_trace_callback(None)
    assert [r.part_number for r in results] == [f"P{i:05}" for i in range(MAX_RESULTS)]
    sql, = [s for s in statements if "FROM catalogue_parts" in s]
    details = [row["detail"] for row in db.execute("EXPLAIN QUERY PLAN " + sql)]
    for column in ("part_number", "description"):
        assert any(f"idx_catalogue_parts_{column}_nocase" in d and
                   f"snapshot_id=? AND {column}>? AND {column}<?" in d for d in details), details
    assert not any(d.startswith("SCAN catalogue_parts") for d in details), details
