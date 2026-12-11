# Ballykeel Motor Factors

A small trade-parts price checker built with Python/Flask, Jinja, Tailwind CSS, daisyUI and SQLite. Customers sign in and see their own tier's ex-VAT prices and stock status. Staff can preview a CSV, publish valid changes as a new catalogue snapshot, and roll back.

**Running locally on port 8002**

- [Staff login](http://localhost:8002/staff/login): `http://localhost:8002/staff/login`
- [Garage login](http://localhost:8002/login): `http://localhost:8002/login`
- [Catalogue upload](http://localhost:8002/staff/uploads): `http://localhost:8002/staff/uploads` (staff login required)
- [Sample CSV](examples/parts-sample.csv): `examples/parts-sample.csv`

## Run locally

From the repository root with the project installed in `.venv` and the CSS built, run:

```sh
BALLYKEEL_DATA_DIR=./instance .venv/bin/flask --app app.runtime:create_runtime_app run --host 127.0.0.1 --port 8002 --no-debug --no-reload
```

Open `http://localhost:8002/staff/login` for staff or `http://localhost:8002/login` for a garage. The command keeps SQLite and its signing secret in `./instance`.

## Launch with Docker

Docker serves the app on **port 8000** by default; the separate local Python process above uses **port 8002**.

Install and start Docker Desktop on Windows/macOS, or Docker Engine with Compose on Linux. Windows must use Linux containers (normally via WSL2). You do not need Python, Node or SQLite installed on the host.

From the project directory:

```sh
docker compose up --build -d
docker compose ps
```

Open:

- Garage login: **http://localhost:8000/login**
- Staff login: **http://localhost:8000/staff/login**
- Staff landing page after login: **http://localhost:8000/staff/uploads**

The first build downloads dependencies and compiles CSS. Subsequent starts reuse the image. The Linux base images support ARM64 and x86-64; building on each machine selects its architecture. This requires a supported Docker installation, available disk space and internet access for the initial build.

Compose binds to loopback. **Customer login** at `/login` accepts garage accounts only; **Staff login** at `/staff/login` accepts staff accounts only. Each page has its own heading and instructions. Using the wrong page returns the same generic error as incorrect credentials and does not create or replace a session. Staff land on the upload workspace and customers on their catalogue. Logout returns each role to its own login page.

**Verification.** The final host suite passed **117 tests in 80.44 seconds**, including 21 browser cases across Chromium, Firefox and WebKit. Rebuilt containers passed **96 tests on Linux ARM64 (42.27 seconds)** and **96 on emulated x86-64 (91.91 seconds)**. The real Docker browser flow passed customer login/search, staff login/upload/confirmation/rollback, and session persistence after restart. Docker launch, status, logs and stop/start were also checked. [Container evidence](reports/verification/container-tests.json) · [README flow](reports/verification/readme-flow.json)

### Demo accounts

| Account | Email | Password | Tier |
|---|---|---|---|
| Staff | `staff@example.com` | `staff-development-password` | Staff workspace |
| Bronze Garage | `bronze@example.com` | `bronze-password` | Bronze: 10% off |
| Silver Garage | `silver@example.com` | `silver-password` | Silver: 15% off |
| Gold Garage | `gold@example.com` | `gold-password` | Gold: 20% off |

The four accounts are fictitious development fixtures. Existing volumes retain the seeded staff password.

### Stop, restart and inspect

```sh
docker compose logs --tail=100 app
docker compose stop
docker compose start
docker compose down
```

`down` removes the container but keeps the named `catalogue-data` volume. Catalogue snapshots, sessions, migration history and the generated session-signing secret survive recreation. Never commit that data or secret to Git.

If port 8000 is occupied, create a local `.env` file containing `BALLYKEEL_PORT=8080`, then run `docker compose up -d` and visit port 8080. Docker must be running; otherwise Compose reports a daemon/socket error.

To rebuild after changing source code:

```sh
docker compose up --build -d
```

To deliberately reset **all demo catalogue data, snapshots and sessions**, run `docker compose down -v`, then launch again. This deletes the volume; there is no undo without a backup.

## Operate the app

Supporting documents: [customer email](docs/customer-email.md), [short delivery note and key prompts](docs/delivery-note.md), and [verification report](reports/verification/index.html). Rebuild after source changes so Docker serves the version you are reviewing.

### Customer lookup

1. Sign in with a demo customer account.
2. A colored, text-labelled Bronze, Silver or Gold membership badge beside **Log out** identifies the garage’s tier.
3. Enter the **start** of a part number or description. Matching is case-insensitive: `brk`, `BRK-10`, `Brake` and `Oil` work against the initial sample catalogue.
4. Each result shows **Your Bronze/Silver/Gold price**, exactly two decimal places and **ex VAT**. Stock is shown only as **In stock** or **Out of stock**.
5. Use **Log out** to revoke the session before trying another garage.

Search matches prefixes, not arbitrary substrings or spelling mistakes. A blank query does not list the catalogue. Results are limited to 100; use a longer prefix to narrow them. Pricing and membership always come from the server-side account, not browser-supplied values.

### Staff CSV upload and rollback

1. Open `/staff/login` or follow the **Staff login** link from `/login`. Sign in with the staff account; garage credentials cannot sign in here. Use a separate browser profile to keep a garage session open alongside it.
2. In the full-width workspace, select `examples/parts-sample.csv` with the native file picker, then choose **Preview upload**. The preview and recovery controls adapt to narrow screens.
3. Review accepted/rejected rows and duplicate warnings. Preview does not change customer prices.
4. **Confirm import** merges valid changes into a new snapshot. Existing parts omitted from the CSV remain; invalid rows change nothing. For duplicate part numbers, the **last valid row wins**.
5. **Cancel preview** leaves the catalogue unchanged. Confirmation is disabled and rejected when there are zero valid effective rows.
6. To undo a confirmed import, return to **Catalogue upload** and choose **Restore previous catalogue**. The parent snapshot becomes active; both snapshots remain stored. Root snapshots cannot be rolled back further.

Required UTF-8 CSV format:

```csv
part_number,description,list_price,stock
BRK-1042,Front brake pads,48.50,22
WPR-2400,Wiper blade 24 inch,14.20,0
```

Prices must be nonnegative and have at most two decimal places. Stock must be a nonnegative integer. Inputs must fit SQLite's integer range. The file limit is 1 MB / 10,000 rows; oversized fields, invalid encoding or structural errors return a safe error. Missing values are reported with row numbers.

Try [the sample CSV](examples/parts-sample.csv). It intentionally includes a missing price and duplicate `BRK-1042`: its winning list price is 52.00. Expect six accepted rows, one rejected row, and five effective parts, including an out-of-stock wiper blade. Row rejection and duplicate warnings are expected.

### Backup

For a consistent SQLite backup while the local container is running:

```sh
docker compose exec app python -c "import sqlite3; s=sqlite3.connect('/data/ballykeel.sqlite3'); d=sqlite3.connect('/data/catalogue-backup.sqlite3'); s.backup(d); d.close(); s.close()"
docker compose cp app:/data/catalogue-backup.sqlite3 ./catalogue-backup.sqlite3
```

A catalogue rollback is not a full database backup. Keep downloaded backups private.

## Tests and verification

Run the domain, SQLite and Flask suites inside the same Linux/Python environment used by the app:

```sh
docker build --target tests -t ballykeel-tests .
docker run --rm ballykeel-tests
```

For local development and real-browser screenshots:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test,serve]'
npm ci
npm run build:css
.venv/bin/python -m playwright install chromium firefox webkit
.venv/bin/python -m pytest -q --junitxml=reports/verification/pytest-results.xml
.venv/bin/python scripts/verify_performance.py
.venv/bin/python scripts/verify_duplicate_imports.py
# Run only against your local Docker demo:
.venv/bin/python scripts/verify_concurrent_http.py --url http://localhost:8000
```

On Windows, use `.venv\Scripts\python.exe` instead of `.venv/bin/python` for native development; Docker commands are the same across hosts.

Open [the HTML verification report](reports/verification/index.html) for actual test results, security findings, timings and screenshots. Browser tests start isolated loopback servers and temporary databases. The Docker test image runs domain, integration and web tests; browser engines use the documented host setup. Single-client baselines and an 800-request, eight-client concurrent-read check are local measurements, not public-server capacity guarantees. See [concurrent-read evidence](reports/verification/concurrent-http.json) and [security findings and limits](reports/verification/final-security.md). A full penetration test and container image vulnerability scan were not performed.

For a real browser check against a running local container, including session persistence after restart:

```sh
.venv/bin/python scripts/verify_container.py --url http://localhost:8000 --restart
```

This command uses fixture accounts and the sample CSV. It confirms an import and rolls back, retaining the test snapshot as history. Run it only against the local demo. The resulting evidence is `reports/verification/container-smoke.json`.

## Runtime configuration

| Variable | Purpose |
|---|---|
| `PORT` | Container HTTP port; defaults to 8000. |
| `BALLYKEEL_DATA_DIR` | Writable persistent directory; defaults to `/data`. |
| `BALLYKEEL_SECRET_KEY` | Optional externally managed signing secret. If omitted, one is generated privately in the data volume. |
| `BALLYKEEL_SECURE_COOKIES` | Set `true` when the service is served through HTTPS. |

The container runs as UID/GID 10001, uses one Gunicorn worker with four threads, and migrates the database on startup. A hosting volume must be writable by that user. It does not expose Flask's development debugger. Multi-worker deployment is not enabled; migration serialization must be hardened and tested before enabling it.

## Structure and scope

### Proposed follow-ups

These are recommendations, not new behavior in the current release:

- **Upload review:** show counts for additions, changes and unchanged parts, plus old/new prices and stock statuses; highlight large changes before confirmation. This helps detect a valid but incorrect spreadsheet. Keep the existing valid-row merge and rollback policy.
- **Duplicate-heavy performance:** 10,000-row cases pass. Preview persistence takes about a second locally; a row-number-to-warning lookup could replace repeated warning scans while preserving the first warning chosen for each row.
- **Multiple workers:** moderate effort, estimated 1–2 hours including concurrent startup tests. Run migrations once before workers start, move the version check inside the migration lock, share signing secrets, and exercise concurrent SQLite reads/writes. This change is deferred under the requested time budget. Separate machines/replicas would need additional database and storage design.

### Code organization

- `backend/app/identity/`: shared seeded-account authentication and server-side sessions.
- `backend/app/catalogue/`: validation, pricing, snapshots, repository and parameterized SQL query files.
- `backend/app/database/migrations/`: numbered schema changes, recorded in `schema_migrations`.
- `backend/app/shared/domain/value_objects/`: shared typed concepts.
- `frontend/`: Jinja pages and locally built CSS.
- `tests/`: domain, integration, web and browser verification.

See [BUSINESS_SPEC.md](BUSINESS_SPEC.md) and [ARCHITECTURE.md](ARCHITECTURE.md). Customer tiers are seeded and read-only. Signup, password reset and account administration are outside scope.
