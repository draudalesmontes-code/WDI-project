# Running and verifying Ballykeel

The implementation uses canonical context packages. The obsolete `app.domain` and `app.auth` compatibility packages have been removed.

## Setup

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
npm ci
npm run build:css
.venv/bin/python -m playwright install chromium firefox webkit
```

The browser tests create their own temporary databases and loopback servers. Install Chromium, Firefox and WebKit before running the browser matrix. A custom browser cache can be selected with `PLAYWRIGHT_BROWSERS_PATH`. Chromium screenshots are saved at the screenshot root; Firefox and WebKit evidence uses named subdirectories.

## Checks

```sh
.venv/bin/python -m pytest tests/domain tests/integration tests/web -q
.venv/bin/python -m pytest tests/browser -q
.venv/bin/python -m pytest -q --junitxml=reports/verification/pytest-results.xml
.venv/bin/python -m bandit -r backend -f json -o reports/verification/bandit.json
.venv/bin/python -m pip_audit --format json --output reports/verification/pip-audit.json
```

The HTML evidence dashboard is `reports/verification/index.html`. Browser screenshots use seeded demonstration data only. Performance measurements are local baselines, not production capacity guarantees.

Use `.venv/bin/python scripts/verify_performance.py` to regenerate the performance baseline. Numbered database changes live in `backend/app/database/migrations/`; successful applications are recorded in `schema_migrations`. Add a new migration rather than editing an already applied migration.

## Run locally

From the repository root with the project installed in `.venv` and the CSS built, run:

```sh
BALLYKEEL_DATA_DIR=./instance .venv/bin/flask --app app.runtime:create_runtime_app run --host 127.0.0.1 --port 8002 --no-debug --no-reload
```

The runtime keeps SQLite and its signing secret in `./instance`. Local entry points are [staff login](http://localhost:8002/staff/login), [garage login](http://localhost:8002/login) and the [authenticated upload workspace](http://localhost:8002/staff/uploads).

## UC-005 and UC-006 verification

Use the staff credentials in the README and a separate session for each garage. Check login destinations, role isolation, expiry, logout replay and rejected CSRF. At desktop and mobile widths, review file selection, preview, confirm/cancel and recovery. For each garage, compare its badge beside logout with its own ex-VAT result price.

**Final host verification:** 97 tests passed in 31.81 seconds across domain, integration, Flask and browser suites. Ruff passed. The recorded Linux ARM64 and emulated x86-64 container results (88 each) predate the current authentication and UI. Current container evidence requires a rebuild and rerun; Docker remains off.

## Domain contracts

```python
# app/catalogue/domain/pricing.py
class PriceLevel(Enum): BRONZE, SILVER, GOLD
net_price_cents(list_price_cents: int, level: PriceLevel) -> int
format_ex_vat(cents: int) -> str  # e.g. "12.34 ex VAT"
stock_status(quantity: int) -> str

# app/catalogue/domain/csv_import.py
parse_csv(csv_text: str) -> ImportPreview
resolve_duplicates(accepted_rows) -> DuplicateResolution
# ImportPreview.accepted_rows / rejected_rows; rejected rows have row_number/reason.
# DuplicateResolution.effective_rows is keyed by part_number; warnings have message.

# app/catalogue/domain/entities/catalogue_snapshot.py
SnapshotCatalog(initial_parts: Mapping[str, Part])
# preview(parts), confirm(preview), rollback(), active_snapshot(),
# get_snapshot(id), snapshot_count(), active_snapshot_id, root_snapshot_id.
# Snapshots expose id, parent_id, parts; preview exposes status.
```

Domain tests cover pricing, CSV validation and typed snapshot invariants. Integration tests exercise real SQLite transactions, session persistence, indexed search, and failure rollback. Web tests cover CSRF, role/identity boundaries and safe result projection. Browser tests use real Flask/Jinja pages to capture customer and staff journeys at desktop/mobile sizes.
