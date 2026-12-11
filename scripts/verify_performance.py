"""Run from the repository root with PYTHONPATH=backend .venv/bin/python scripts/verify_performance.py."""

import io
import json
import os
import platform
import re
import sqlite3
import statistics
import tempfile
from collections import defaultdict
from contextlib import closing
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns

from app import create_app
from app.catalogue.application.search_catalogue import search_catalogue
from app.db import active_snapshot_id, connect
from app.fixtures.seed_accounts import SEEDED_ACCOUNTS


def csrf(client, path):
    response = client.get(path)
    assert response.status_code == 200
    return re.search(rb'name="csrf" value="([^"]+)"', response.data)[1].decode()


def baseline(directory, synthetic_count):
    database = directory / f"catalogue-{synthetic_count}.db"
    app = create_app({"DATABASE": str(database), "TESTING": True})
    samples = defaultdict(list)

    def measure(name, operation, *args, **kwargs):
        start = perf_counter_ns()
        result = operation(*args, **kwargs)
        samples[name].append((perf_counter_ns() - start) / 1e6)
        return result

    customer = app.test_client()
    staff = app.test_client()
    account = SEEDED_ACCOUNTS[0]
    login = customer.post("/login", data={
        "csrf": csrf(customer, "/login"), "email": account.email, "password": account.password,
    })
    assert login.status_code == 302 and login.location.endswith("/catalogue")
    staff_account = next(user for user in SEEDED_ACCOUNTS if user.role == "STAFF")
    staff_login = staff.post("/staff/login", data={"csrf": csrf(staff, "/staff/login"), "email": staff_account.email,
                                            "password": staff_account.password})
    assert staff_login.location == "/staff/uploads"
    token = csrf(staff, "/staff/uploads")
    with closing(connect(database)) as db:
        parent = active_snapshot_id(db)
        with db:
            db.executemany("INSERT INTO catalogue_parts VALUES (?, ?, ?, ?, ?)", (
                (parent, f"SYN-{i:05}", f"Fixture {i}", 1000, 1) for i in range(synthetic_count)
            ))
        count = db.execute("SELECT COUNT(*) FROM catalogue_parts WHERE snapshot_id=?", (parent,)).fetchone()[0]
        statements = []
        db.set_trace_callback(statements.append)
        search_catalogue(db, "BRK-1042", account.price_level)
        db.set_trace_callback(None)
        query = next(sql for sql in statements if "FROM catalogue_parts" in sql)
        plan = [r[3] for r in db.execute("EXPLAIN QUERY PLAN " + query)]
        for label, term, expected in [("selective", "BRK-1042", 1),
                                      ("prefix", "SYN-" if synthetic_count else "BRK-", min(synthetic_count, 100) or 2)]:
            for _ in range(21):
                hits = measure("sqlite_service_" + label, search_catalogue, db, term, account.price_level)
                assert len(hits) == expected
                response = measure("flask_search_" + label, customer.get, "/catalogue", query_string={"q": term})
                assert response.status_code == 200 and str(hits[-1].part_number).encode() in response.data
        keys = ([f"SYN-{i:05}" for i in range(synthetic_count)] if synthetic_count
                else ["BRK-1001", "BRK-1042", "FLT-2001"])
        payload = ("part_number,description,list_price,stock\n"
                   + "".join(f"{key},Imported fixture,15.00,2\n" for key in keys)).encode()
        for _ in range(5):
            preview = measure("flask_preview", staff.post, "/staff/uploads",
                              data={"csrf": token, "file": (io.BytesIO(payload), "parts.csv")}, follow_redirects=True)
            assert preview.status_code == 200 and keys[-1].encode() in preview.data
            assert active_snapshot_id(db) == parent
            confirmed = measure("flask_confirm", staff.post, preview.request.path + "/confirm",
                                data={"csrf": token}, follow_redirects=True)
            assert confirmed.status_code == 200 and b"Import confirmed" in confirmed.data
            assert active_snapshot_id(db) != parent
            restored = measure("flask_rollback", staff.post, "/staff/rollback",
                               data={"csrf": token}, follow_redirects=True)
            assert restored.status_code == 200 and active_snapshot_id(db) == parent
    return {"active_parts": count, "synthetic_parts": synthetic_count, "import_update_rows": len(keys),
            "csv_bytes": len(payload), "selective_query_plan": plan,
            "timings_ms": {name: {"n": len(values), "median": round(statistics.median(values), 3),
                                  "max": round(max(values), 3), "samples": [round(v, 3) for v in values]}
                           for name, values in samples.items()}}


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as root:
        report = {"utc": datetime.now(UTC).isoformat(), "platform": platform.platform(),
                  "logical_cpus": os.cpu_count(), "python": platform.python_version(),
                  "sqlite": sqlite3.sqlite_version, "flask": version("flask"), "concurrency": 1,
                  "method": "Sequential in-process client, real temporary SQLite file. Login and setup excluded. "
                            "Import operations include the redirected GET and template rendering. "
                            "Search service includes SQLite and result projection. All timed samples retained. "
                            "Five imports update existing keys and retain historical snapshots after rollback.",
                  "datasets": [baseline(Path(root), n) for n in (0, 5000)]}
    Path("reports/verification/performance.json").write_text(json.dumps(report, indent=2) + "\n")
