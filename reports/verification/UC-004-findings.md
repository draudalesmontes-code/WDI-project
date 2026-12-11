# UC-004 verification findings

**Host suite — 117 passed in 80.44s.** The authoritative JUnit file records 117 tests, zero failures, errors or skips, and 80.430s suite time. 21 browser tests passed, seven each in Chromium, Firefox and WebKit. [JUnit results](pytest-results.xml)

Customer login at /login accepts CUSTOMER identities and renders its own Customer login template. Staff login at /staff/login accepts STAFF identities and renders its own Staff login template. Both routes reuse password and session internals. authenticate_user checks required_role before creating or rotating a session. Wrong-portal credentials receive a generic 401 and preserve any existing valid session. Staff guards and staff logout lead to /staff/login. Customer logout leads to /login.

The previous full suite passed 97 tests in 31.81s. All 96 non-browser tests and 21 browser tests passed. Both portals reject the wrong role before session creation or rotation, preserving an existing valid session. The final XML covers both login portals, generic role rejection and session preservation.

[Staff authentication and portal tests](../../tests/web/test_uc005_staff_authentication.py) · [Customer authentication tests](../../tests/web/test_uc002_authentication.py) · [Staff browser tests](../../tests/browser/test_uc001_staff_import_browser.py) · [Customer browser tests](../../tests/browser/test_uc004_customer_catalogue.py)

The earlier host checkpoint passed 93 tests in 26.70s. The preceding migration and seeding checkpoint passed 85 tests in 19.42s.

```sh
PLAYWRIGHT_BROWSERS_PATH=/private/tmp/wdi-playwright-browsers .venv/bin/python -m pytest -q --junitxml=reports/verification/pytest-results.xml
```

The gallery links 75 screenshots, 24 per browser engine and three current Docker captures. [Chromium staff](index.html#staff-gallery) · [Chromium customer](index.html#customer-gallery) · [Wrong-role pages](index.html#portal-gallery) · [Firefox](index.html#firefox-gallery) · [WebKit](index.html#webkit-gallery) · [Docker](index.html#docker-gallery)

**UC-001 Playwright — 2 passed in 9.35s.** The staff import journey passed at desktop (1280 px) and mobile (390 px) widths. Six screenshots show preview, confirmation and rollback. [Open the screenshot gallery](index.html#staff-gallery)

**Earlier full suite — 61 passed, 2 skipped.** This run followed the import alias cleanup and preceded the staff Playwright run. Both skips were browser tests.

**UC-002 authentication — 12 passed in 4.64s.** Five SQLite session tests and seven Flask tests cover session persistence, rotation, expiry, failure handling and route behavior. [Session integration](../../tests/integration/test_uc002_sessions.py) · [Authentication routes](../../tests/web/test_uc002_authentication.py)

**UC-003 catalogue search — 8 passed in 2.24s.** These integration and web tests exercise indexed search, projection, session pricing and error handling. The separate pricing unit matrix covers levels, rounding and stock status. [Search integration](../../tests/integration/test_uc003_search.py) · [Catalogue routes](../../tests/web/test_uc003_catalogue.py) · [Pricing matrix](../../tests/domain/test_pricing.py)

## Earlier focused run

**50 passed in 3.20s** in the focused pytest run supplied on 2026-12-11. The selection covers the domain suite, UC-001 SQLite integration and staff Flask routes.

```sh
.venv/bin/python -m pytest -q tests/domain tests/integration/test_uc001_catalogue_import.py tests/web/test_uc001_staff_import.py
```

The report inspection found uncommitted changes on branch `main` at HEAD `63a16a7`. The handoff supplied the command and aggregate result. Its exact execution time and working-tree fingerprint are unavailable.

## BR-014 · Membership display

Browser tests verified the signed-in customer’s own membership tier beside logout and alongside part prices for Bronze, Silver and Gold. [Membership browser tests](../../tests/browser/test_uc004_customer_catalogue.py)

## Current Docker and README verification

The README Compose build and startup flow succeeded. The rebuilt Linux ARM64 image passed 96 domain, integration and Flask tests in 42.27s. The running application at localhost:8000 passed customer login, membership, prefix search, staff CSV preview, confirmation, rollback and session persistence after restart. Compose status, logs, stop and start were verified. Destructive reset, backup/restore and native Windows installation were outside this pass. The rebuilt Linux AMD64 image passed the same 96 tests in 91.91s under ARM64 emulation. Both container runs used Python 3.12 and finished with zero failures or skips. [README flow](readme-flow.json) · [Current browser and restart evidence](container-smoke.json) · [README](../../README.md) · [Dockerfile](../../Dockerfile) · [Compose](../../compose.yaml)

[Final host and container matrix](container-tests.json). The earlier eight-package runtime audit recorded zero known vulnerabilities. [Runtime package audit](container-audit.json)

## Duplicate-heavy import

Six lifecycle tests passed across 1,000, 5,000 and 10,000 rows with one or 100 distinct keys. The final 10% of rows repeated keys with invalid empty prices. At 10,000 rows, persisted preview took a median 1.036 s with one key and 0.992 s with 100 keys across three sequential samples on local ARM64 SQLite. The persistence stage includes commit and excludes parsing and resolution. A separate 5,000-row, 100-key profile attributed 94.5% of CPU time to scanning for the next duplicate warning. The repository scans warnings for each accepted row. A lookup indexed by row number is a proposed optimization and remains unimplemented. [Warning lookup source](../../backend/app/catalogue/infrastructure/catalogue_repository.py) [Duplicate lifecycle tests](../../tests/integration/test_duplicate_heavy_import.py) · [Timings and profile](duplicate-performance.json)

[Docker screenshot gallery](index.html#docker-gallery)

## BR-013 passed

A preview with zero effective valid rows cannot be confirmed. The SQLite test checks that no child snapshot is created, the active catalogue stays in place and the batch remains previewed. The Flask route test checks that confirmation is disabled and a direct submission is rejected. [SQLite tests](../../tests/integration/test_uc001_catalogue_import.py) · [Flask tests](../../tests/web/test_uc001_staff_import.py)

## Staff authentication and display specifications

[UC-005 staff authentication](../../specs/use-cases/UC-005-authenticate-seeded-staff.md) · [UC-006 responsive workspace and tier display](../../specs/use-cases/UC-006-responsive-workspace-and-tier-display.md)

## Cleanup and migrations

The cleanup introduced named CSV validators, typed identity mapping and explicit import confirmation steps. At the earlier checkpoint, Ruff passed F401, F403, F405, F821 and C901.

The migration runner records applied versions and rolls back failed schema changes. The integration tests cover failure atomicity and repeated startup, including stable customer counts. [Initial schema](../../backend/app/database/migrations/001_initial.sql) · [Migration runner](../../backend/app/database/migration_runner.py) · [Migration tests](../../tests/integration/test_database_migrations.py)

Larger catalogue queries now live in seven SQL files. [Catalogue SQL directory](../../backend/app/catalogue/infrastructure/queries/catalogue/)

## Change log

- Removed the unused CustomerContext and UserContext aliases, their identity shim files, and the Snapshot alias. Callers use the canonical names. The handoff describes this as an alias-only cleanup.
- Removed obsolete domain, auth, search and import service compatibility modules after checking callers. Updated the [architecture document](../../ARCHITECTURE.md).
- Compiled Tailwind CSS and daisyUI locally into [app.css](../../frontend/static/css/app.css).
- Removed the `ImportService` alias and both unused `import_service.py` compatibility modules after a repository search confirmed all callers use the canonical implementation. [ImportCatalogue](../../backend/app/catalogue/application/import_catalogue.py)

- Flask now uses the cookie name `ballykeel_csrf` to avoid a collision with the authentication cookie. [Application factory](../../backend/app/__init__.py)
- The snapshot preview stores its parts in an immutable tuple. [Snapshot model](../../backend/app/catalogue/domain/entities/catalogue_snapshot.py)
- SQLite fixture assertions compare returned row values as tuples. [Integration tests](../../tests/integration/test_uc001_catalogue_import.py)

## Concurrent HTTP reads

800 of 800 measured reads passed across 8 clients, with 0 failed clients. Median latency was 10.453 ms, p95 20.497 ms and maximum 66.419 ms. Elapsed time including setup was 1.751s. The checks verified customer tier and price isolation on the small seeded catalogue. This run covers concurrent reads. Capacity, sustained load and concurrent writes remain unmeasured. [Measurements](concurrent-http.json)

## Final security review

The final security review audited 44 host dependencies with zero known vulnerabilities and skipped the editable application. Bandit scanned 1,427 lines with zero errors and one low-severity, medium-confidence B105 alert. The public hash algorithm identifier was reviewed as a false positive, leaving zero confirmed scanner findings. Authentication regression tests passed 14 cases in 5.89s, including generic wrong-role failures and session preservation. Login rate limiting remains absent. The review excludes penetration testing and container image vulnerability scanning. [Review](final-security.md) · [Structured results](final-security.json)

## Earlier quality evidence

- pip-audit reported zero known vulnerabilities in 44 audited dependencies. It skipped the local project because it is unavailable on PyPI. [Audit JSON](pip-audit.json)
- The earlier boundary suite passed 20 tests in 6.21s. The final scanner results and triage appear in the final security review above. [Bandit output](bandit.json)
- All three earlier findings are closed. CsvSchema.max_integer bounds prices and stock before persistence. Invalid rows are rejected individually, preserving valid rows. Strict CSV parsing translates csv.Error into a safe file-level ValueError. Headers are trimmed and validated, including duplicate detection. Unknown-user login now selects _DUMMY_HASH and performs equivalent password verification. Remote timing equivalence remains unmeasured. Four parser regressions passed at the earlier checkpoint. The focused CSV suite passed 23 tests in 3.05s. [Reviewed findings and corrections](security-findings.json)

## Local performance baseline

Sequential in-process client, concurrency 1, on macOS 26.6.2 ARM64 with 8 logical CPUs. Python 3.15.3, Flask 3.1.3, SQLite 3.55.0. Login and setup excluded. Import timings include redirects and template rendering. The selective query plan uses both prefix indexes. Measurements recorded at 2026-12-11 18:46:48 UTC. [Measurements](performance.json)

Median / maximum latency in milliseconds.

| Operation | Samples per size | 3 parts | 5,003 parts |
|---|---:|---:|---:|
| Selective search | 21 | 0.426 / 3.892 | 0.522 / 6.389 |
| Prefix search | 21 | 0.427 / 0.708 | 2.137 / 2.489 |
| CSV preview | 5 | 1.575 / 8.212 | 48.788 / 60.374 |
| Import confirmation | 5 | 1.308 / 2.967 | 61.995 / 67.648 |
| Rollback | 5 | 1.115 / 1.322 | 1.547 / 1.891 |

## Release scope

The handoff records ignore rules for the instance directory, session secret, database and environment files to keep local runtime data out of Git.

The earlier Ruff check passed. The refreshed dependency audit includes Ruff 0.17.7. The handoff also records successful pip check, compileall and git diff --check.

Current application code uses seeded staff and customer credentials with shared authentication. Fixed demo accounts must be separated from production provisioning before using real data. The local Python app runs at localhost:8002. The README Docker Compose flow and restart persistence passed. The Compose application is healthy at localhost:8000. The user cancelled public deployment.

The final host suite verifies role-specific login. The ARM64 Docker suite and restart smoke passed. Both current container architectures passed all 96 tests.

## Future recommendations

Before using real customer data, separate production provisioning from demo seeding. Future work includes rate limiting, an audit trail, accessibility testing and sustained load verification. A before-and-after diff preview remains a recommendation. Role-specific login verification passed on the host. Multi-worker testing remains deferred under the assessment time budget.
