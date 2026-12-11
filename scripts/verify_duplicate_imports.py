"""Run from the root with PYTHONPATH=backend .venv/bin/python scripts/verify_duplicate_imports.py."""

import cProfile
import csv
import hashlib
import io
import json
import os
import platform
import pstats
import signal
import sqlite3
import statistics
import tempfile
from collections import defaultdict
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter

from app.catalogue.application.import_catalogue import ImportCatalogue
from app.catalogue.domain.csv_import import parse_csv, resolve_duplicates
from app.catalogue.infrastructure.catalogue_repository import CatalogueRepository
from app.db import active_snapshot_id, connect, initialize


def workload(rows, keys):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(("part_number", "description", "list_price", "stock"))
    for i in range(rows):
        slot = i % keys
        part = f"PAD-{slot:03}" if slot else "BRK-1001"
        price = f"{12 + i // 100}.{i % 100:02}" if i < rows * 9 // 10 else ""
        writer.writerow((part, f'Brake pad, "touring" revision {i}', price, i % 37))
    payload = stream.getvalue().encode()
    assert len(payload) <= min(1_000_000, ImportCatalogue.MAX_UPLOAD_BYTES)
    return payload


def sample(path, payload, rows, keys, timings):
    def measure(name, fn, *args, **kwargs):
        start = perf_counter()
        result = fn(*args, **kwargs)
        timings[name].append((perf_counter() - start) * 1000)
        return result

    with closing(connect(path)) as db:
        initialize(db)
        parent = active_snapshot_id(db)
        repo = CatalogueRepository(db)
        preview = measure("parse", parse_csv, payload, max_rows=ImportCatalogue.MAX_ROWS)
        assert len(preview.rejected_rows) == rows // 10
        resolved = measure("resolution", resolve_duplicates, preview.accepted_rows)
        assert len(resolved.effective_rows) == keys
        batch = measure("persisted_preview", repo.create_preview_batch, preview, resolved, actor_id=1)
        assert active_snapshot_id(db) == parent
        child = measure("confirm", repo.confirm_batch, batch.id, actor_id=1)
        assert active_snapshot_id(db) == child != parent
        restored = measure("rollback", repo.rollback_active_snapshot)
        assert restored == active_snapshot_id(db) == parent


def profile_preview(path):
    preview = parse_csv(workload(5000, 100))
    resolved = resolve_duplicates(preview.accepted_rows)
    with closing(connect(path)) as db:
        initialize(db)
        profiler = cProfile.Profile()
        profiler.runcall(CatalogueRepository(db).create_preview_batch, preview, resolved, actor_id=1)
        stats = pstats.Stats(profiler)
    top = sorted(stats.stats.items(), key=lambda item: -item[1][2])[:8]
    return {"rows": 5000, "keys": 100, "operation": "persisted_preview",
            "total_seconds": stats.total_tt, "calls": stats.total_calls,
            "top_by_self_time": [
                {"file": Path(file).name, "line": line, "function": name, "calls": calls,
                 "self_seconds": own, "cumulative_seconds": cumulative}
                for (file, line, name), (_, calls, own, cumulative, _) in top]}


def deadline(*_):
    raise TimeoutError("120 second measurement budget exhausted")


def main():
    report = {
        "utc": datetime.now(UTC).isoformat(), "platform": platform.platform(),
        "machine": platform.machine(), "logical_cpus": os.cpu_count(),
        "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
        "method": "Single process, sequential samples. Fresh temporary SQLite file with three seeded "
                  "parts per sample. Final 10% of rows repeat keys with empty prices. "
                  "Persistence includes commit and excludes parsing and resolution. "
                  "Database initialization, workload generation and assertions excluded from stage timings.",
        "datasets": [], "status": "complete",
    }
    start = perf_counter()
    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(120)
    try:
        with tempfile.TemporaryDirectory() as directory:
            for rows in (1000, 5000, 10000):
                for keys in (1, 100):
                    payload = workload(rows, keys)
                    timings = defaultdict(list)
                    for trial in range(3):
                        sample(Path(directory) / f"{rows}-{keys}-{trial}.db", payload, rows, keys, timings)
                    report["datasets"].append({
                        "rows": rows, "keys": keys, "csv_bytes": len(payload),
                        "sha256": hashlib.sha256(payload).hexdigest(),
                        "accepted": rows * 9 // 10, "rejected": rows // 10,
                        "timings_ms": {name: {"median": statistics.median(values), "max": max(values),
                                              "samples": values} for name, values in timings.items()},
                    })
            report["cpu_profile"] = profile_preview(Path(directory) / "profile.db")
    except TimeoutError as error:
        report["status"] = str(error)
    finally:
        signal.alarm(0)
    report["wall_seconds"] = perf_counter() - start
    if report["status"] == "complete":
        findings = []
        for dataset in report["datasets"]:
            if dataset["rows"] == 10000:
                stages = dataset["timings_ms"]
                slowest = max(stages, key=lambda name: stages[name]["median"])
                findings.append(f"At 10000 rows and {dataset['keys']} keys, {slowest} had the highest median.")
        profile = report["cpu_profile"]
        hot = profile["top_by_self_time"][0]
        percent = hot["self_seconds"] / profile["total_seconds"] * 100
        findings.append(f"{hot['file']}:{hot['line']} ({hot['function']}) accounted for {percent:.1f}% "
                        "of profiled preview persistence time.")
        report["findings"] = findings
        if (hot["file"], hot["line"], hot["function"]) == ("catalogue_repository.py", 41, "<genexpr>"):
            report["recommendation"] = ("Evaluate indexing warnings by row number once, preserving the first "
                                        "matching warning. Verify warning parity and repeat these workloads.")
    Path("reports/verification/duplicate-performance.json").write_text(json.dumps(report, indent=2) + "\n")
    return 0 if report["status"] == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
