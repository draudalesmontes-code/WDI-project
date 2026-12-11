# Development log

## 2026-12-11 — Portable demo, membership clarity and duplicate-heavy verification

- Added multi-stage Dockerfile, Compose local demo, persistent SQLite/signing-secret volume and non-root Gunicorn runtime. Docker never enables the Flask debugger.
- Added README launch, seeded login, prefix-search, CSV/rollback, backup, shutdown, reset, test and hosting instructions.
- Verified Linux ARM64: 88 non-browser tests passed (37.67s); Linux x86-64 under emulation: 88 passed (78.80s). Host suite: 93 passed (26.70s), including real Chromium journeys.
- Verified the running Compose app on localhost:8088: customer login, own membership beside logout and prices, prefix search, staff preview/confirm/rollback, and session persistence after container restart.
- Added six duplicate-heavy lifecycle tests and a reproducible 1,000/5,000/10,000-row benchmark. Preview persistence is about 1 second at 10,000 rows; repeated warning scans dominate. No optimization or policy change was introduced.
- Container runtime dependency audit reports no known vulnerabilities across its eight third-party runtime packages.
- Recorded BR-014 for own-tier display only. Larger upload UI proposals and multi-worker migration hardening remain deferred under the developer's time budget. No public hosting resource was created.

## 2026-12-11 — Final readability and SQL organization

- Removed unused imports; Ruff's unused/undefined/wildcard and complexity checks pass.
- Split CSV header/row validation into small named steps and simplified typed identity mapping.
- Catalogue confirmation now reads as explicit validation, snapshot copy, merge and activation steps.
- Extracted larger parameterized repository queries into `catalogue/infrastructure/queries/catalogue/*.sql`.
- Moved initial schema into `database/migrations/001_initial.sql`, added applied-version tracking and migration rollback tests.
- Startup seeding now retains existing seeded accounts without creating duplicate customer rows.
- Package metadata includes repository SQL and migration resources.

## 2026-12-11 — Sequential use-case implementation and verification

- UC-001: persisted preview, duplicate warnings, valid-row merge, confirm-once, cancellation, retained snapshots, rollback and zero-effective-row rejection verified across domain/SQLite/Flask/browser layers.
- UC-002: seeded customer login/logout, salted password verification, hashed opaque sessions, atomic rotation, expiry, CSRF, cookie isolation and rollback tested in dedicated web and integration files.
- UC-003: canonical pricing rules, `to_customer_search_result`, active-snapshot search, case-insensitive prefix indexes and client-override protection tested.
- Removed unused legacy domain/auth/search/import-service compatibility source files after migrating callers to canonical context packages.
- Built Tailwind/daisyUI locally; added real customer/staff Playwright tests and captured 18 desktop/mobile screenshots.
- UC-004: full suite before security follow-ups passed 79 tests in 19.23 seconds, without skips. Final XML/report supersedes that checkpoint.
- Dependency audit found no known vulnerabilities; Bandit reported one low-confidence algorithm-name alert for review (raw output retained).
- Security review led to supported numeric-range rejection per row, safe CSV parser errors, and comparable password verification for unknown accounts. Added four parser regression tests.
- Performance evidence uses temporary SQLite databases and 3/5,003 parts. All findings, measurements, screenshots and current limitations are linked from the HTML report.

## 2026-12-11 — UC-001 canonical import cleanup

- Confirmed all import callers use `ImportCatalogue` directly.
- Removed the obsolete `ImportService` alias and its two unused shim files.
- Fixed distinct CSRF/auth cookie names and verified domain/SQLite/web UC-001 contracts: 50 passed.
- UC-002 authentication agent verified 7 focused tests and a regression run of 61 passed, 2 opt-in browser skips.

## 2026-12-11 — Initial domain TDD package

- Read approved `BUSINESS_SPEC.md`, `ARCHITECTURE.md`, and all three use-case reports.
- Added P0 RED tests for pricing, stock status, CSV validation/duplicates, and snapshot transitions.
- Added `specs/testing/domain-tests.json` traceability and `TESTING_NOTES.md` provisional module contracts.
- No production application code was added.

## 2026-12-11 — Shared Flask integration

- Added the Flask factory, SQLite lifecycle/seed setup, customer routes, and development-only staff-context routes.
- Added server-rendered login and staff upload preview templates and project test configuration.
- Customer identity and price level remain session/database-derived; browser role fields are not accepted.

## 2026-12-11 — Domain entity and value-object refactor

- Extracted `UserIdentity`, `CustomerContext`, `SearchResult`, and `SeedAccount` into dedicated entity modules.
- Moved canonical `PriceLevel`, `Role`, `Money`, `StockStatus`, and `CsvSchema` definitions into dedicated value-object modules.
- Preserved legacy imports, including `PriceLevel` from `app.domain.pricing`, and made CSV parsing consume an immutable schema object.
- `python3 -m compileall -q backend tests` passed. Full tests and application smoke imports are blocked because this environment lacks `pytest` and Flask.

## 2026-12-11 — Context-based package organization

- Established canonical shared value objects under `app.shared.domain.value_objects`; legacy domain value-object imports re-export the same classes.
- Established identity entities/authentication boundary, catalogue entity/application boundaries, customer search read model, and fixture seed-account ownership.
- Preserved compatibility shims for `app.domain.identity`, `app.domain.price_level`, `app.domain.value_objects`, `app.domain.entities`, `app.catalogue.search`, and `app.auth.seed`.
- Added explicit setuptools discovery limited to the `backend/app` package tree so editable installation does not treat frontend/specs/reports as Python packages.
- Updated `ARCHITECTURE.md` to document the resulting ownership and compatibility boundaries.

## 2026-12-11 — Approved bounded-context organization completed

- Made the requested shared, identity, catalogue, customer-catalogue, staff-catalogue, and fixture paths authoritative; moved existing implementations behind those boundaries without adding UC-001 behavior.
- Added typed catalogue `PartNumber`, `CatalogueSnapshot`/`SnapshotPreview`, and repository/application boundaries; snapshot previews now hold typed `CataloguePart` values rather than `Mapping[str, Any]` records.
- Reduced legacy `app.domain.*`, `app.auth.*`, and legacy catalogue modules to compatibility re-exports and updated imports, tests, packaging, and architecture documentation.
- Preserved seeded read-only price levels, seeded staff development context, and the deferred production staff login limitation.

## 2026-12-11 — Structural verification

- `python3 -m compileall -q backend tests` passed.
- `pytest` and Flask application smoke tests are blocked because the environment has neither `pytest` nor `Flask` installed; no test result is being claimed for those suites.

## 2026-12-11 — UC-003 catalogue search

- Verified both active-snapshot prefix index ranges with 5,000 synthetic parts. The implementation uses a 100-result bound.
- Kept session lookup failures on the existing UC-002 error path after the full suite identified an authentication contract regression. Catalogue read failures return a generic 503.
- Moved pricing rules to the catalogue domain. The final focused run passed 33 tests and the full virtual-environment pytest run passed 74, including the browser fixtures.

## 2026-12-11 — UC-005 and UC-006

- UC-005 superseded the original development staff context. The existing staff account now uses the same password verification, session rotation, CSRF and logout flow as the three garages. Staff and customers land on their respective protected pages.
- UC-006 added a full-width staff upload workspace with a native file picker and responsive preview and recovery. Garage accounts see their colored tier badge beside logout and their own tier-labelled ex-VAT price.
- At this checkpoint, the local review instance used port 8002 and the host suite passed 97 tests in 31.81 seconds. The Docker and browser-matrix refresh below supersedes these results. Public deployment was excluded by request.

## 2026-12-11 — Separate login pages and final verification

- Customer login at `/login` accepts only CUSTOMER accounts; Staff login at `/staff/login` accepts only STAFF accounts. Separate page templates share form fields and password/session services. Role validation precedes session creation or rotation, and a rejected login preserves the current session.
- Staff authorization redirects and logout return to Staff login. Customer logout returns to Customer login. Wrong-role credentials use the same generic error as unknown accounts.
- Extended browser verification to Chromium, Firefox and WebKit, with separate screenshot directories. Added bounded concurrent HTTP reads and refreshed security scans. Actual counts, timings and limitations are recorded in the HTML report and structured evidence.
- Exercised README Docker build/start, status, logs, stop/start and browser restart/session persistence. The service remains available at `http://localhost:8000`; the separately started Python instance uses port 8002.
- Added ignore rules for local runtime directories, signing secrets, database files and environment variants. No runtime secrets or databases belong in commits.
- Final results: 117 host tests passed in 80.44 seconds, including 21 browser cases across Chromium, Firefox and WebKit. Linux ARM64 and emulated x86-64 each passed 96 container tests in 42.27 and 91.91 seconds respectively. All 800 concurrent reads passed. Refreshed dependency auditing found zero known vulnerabilities across 44 packages; Bandit's single low alert was triaged as a public algorithm constant, with no confirmed finding. A full penetration test and container image vulnerability scan remain outside the bounded pass.

## 2026-12-11 — Local delivery commits

The developer authorized local commits on main from baseline 63a16a7 after final verification. The delivery groups cover the application and Docker runtime, automated tests and release evidence, and project documentation. The verified suites passed 117 host tests and 96 tests on each Linux architecture.
