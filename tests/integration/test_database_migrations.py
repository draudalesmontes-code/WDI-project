"""Migration history and failed-schema changes are tested on isolated databases."""

from contextlib import closing
import sqlite3

import pytest

from app.database.migration_runner import apply_migrations
from app.db import connect, initialize


def test_initial_migration_runs_once_and_preserves_catalogue():
    with closing(connect(":memory:")) as db:
        initialize(db)
        original = list(db.execute("SELECT * FROM catalogue_parts"))
        initialize(db)
        assert db.execute("SELECT version FROM schema_migrations").fetchone()[0] == "001_initial.sql"
        assert db.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM customers").fetchone()[0] == 3
        assert db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 4
        assert list(db.execute("SELECT * FROM catalogue_parts")) == original


def test_failed_migration_rolls_back_schema_and_does_not_record_success(tmp_path):
    # Fixtures are test artifacts; no existing development database is touched.
    migration = tmp_path / "002_test_failure.sql"
    migration.write_text("CREATE TABLE should_not_survive (id INTEGER);\nINVALID SQL;\n")
    with closing(connect(":memory:")) as db:
        with pytest.raises(sqlite3.OperationalError):
            apply_migrations(db, tmp_path)
        assert db.execute("SELECT name FROM sqlite_master WHERE name='should_not_survive'").fetchone() is None
        assert db.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == 0
