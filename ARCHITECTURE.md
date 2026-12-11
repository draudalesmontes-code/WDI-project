# Ballykeel Motor Factors — Architecture

Status: **Approved**  
Source of truth: [BUSINESS_SPEC.md](BUSINESS_SPEC.md)

This design is intentionally small enough for the stated four-hour timebox. It is a server-rendered web application with SQLite, seeded identities, and no production-scale identity or deployment concerns.

## 1. Technical objectives and constraints

- Deliver the P0 flows: seeded customer identity, seeded staff authentication, customer catalogue search, staff CSV preview/confirm, and rollback.
- Keep customer pricing private and derive it from the authenticated customer’s current level.
- Treat malformed CSV rows as data-quality results, not application failures.
- Keep every confirmed catalogue version recoverable without deleting prior data.
- Store money as integer cents and calculate prices deterministically.
- Avoid introducing an API layer, background workers, external identity provider, or service container without a demonstrated need.

Confirmed requirements are in `BUSINESS_SPEC.md`. Assumptions introduced here are Python/Flask as the implementation stack, server-rendered HTML forms, a single process for the demo, and one SQLite database file. These assumptions are reversible and do not alter business behavior.

## 2. Technology stack

| Concern | Choice | Reason / trade-off |
|---|---|---|
| Backend language | Python 3.12+ | The application backend, domain logic, import validation, authentication, and persistence code are all Python. It has strong standard-library CSV and SQLite support. |
| Backend web framework | Flask | Small routing and request lifecycle surface; suitable for server-rendered pages. A larger framework would add setup not needed by this scope. |
| Templates | Jinja2 via Flask | Keeps presentation separate from route logic without a frontend build. |
| UI styling | Tailwind CSS + daisyUI | Provides a polished responsive interface with reusable accessible components. |
| Database | SQLite 3 | Transactional, zero-service persistence appropriate for a small demo; not a claim of multi-instance production scalability. |
| Database access | Python `sqlite3` with small explicit query functions | Avoids ORM configuration and makes snapshot transactions visible. Do not add a repository abstraction unless repeated access patterns justify it. |
| Customer identity | Seeded customer accounts with server-controlled identity | Supports deterministic customer-price testing without signup or password recovery. |
| Staff identity | Shared `authenticate_user` service | Verifies the stored PBKDF2-SHA256 hash and resolves the staff role with no customer association. |
| Sessions | Opaque HTTP-only, SameSite cookies | SQLite stores the token digest. Login rotates the presented session atomically, logout revokes it, and lookup enforces expiry. |
| Browser tests | Playwright | Exercises the real rendered UI across Chromium, Firefox, and WebKit, including responsive viewports. |
| Tests | pytest + Flask test client + Playwright + temporary SQLite database | Combines domain/request coverage with real browser workflow coverage. |
| Dependency management | `pyproject.toml` with a small runtime/dev dependency set | Reproducible local setup without a larger project tool. |

## 3. Architectural alternatives

| Alternative | Decision |
|---|---|
| Flask layered/modular monolith | **Selected.** One deployable application with route, application-service, domain-calculation, and persistence responsibilities. |
| Django | Rejected for this timebox: built-in admin/auth are broader than the required seeded model and would obscure the small workflow. |
| SPA + JSON API | Rejected: adds frontend tooling and an authorization surface without a requirement for rich client behavior. |
| SQLAlchemy ORM | Deferred: explicit SQLite queries and transactions are easier to inspect for this schema; adopt only if persistence complexity grows. |

## 4. Approved architecture

The application is a modular monolith with an explicit frontend/backend boundary and vertical slices around authentication, catalogue import, catalogue search, and rollback.

### Frontend/backend responsibility split

```text
FRONTEND: browser
  Jinja-rendered HTML, Tailwind/daisyUI, accessibility, forms,
  loading/error presentation, and small progressive-enhancement scripts
                              |
                   HTTP forms / HTML responses
                              v
BACKEND: Flask application
  authentication, authorization, validation, pricing, CSV processing,
  snapshot creation, rollback, persistence, and safe response data
```

The frontend never decides prices, discounts, stock status, permissions, snapshot state, or whether an upload is valid. It only submits user intent and renders the backend response. Any browser-side preview is advisory; the backend validates the CSV again before confirmation.

- **Routes/presentation** parse forms and query parameters, enforce decorators, render templates, and translate domain/application errors into safe messages.
- **Application services** orchestrate use cases and transaction boundaries: authenticate, preview CSV, confirm import, search catalogue, and rollback.
- **Domain functions** own CSV row validation, duplicate resolution, stock status, discount selection, and cents-based pricing. They do not read HTTP state.
- **Persistence** owns schema setup, parameterized SQL, and database transactions. It stores snapshots and sessions; it does not calculate customer prices.
- **Templates** display only the fields allowed for the current actor. Customer templates never receive stock quantities or another customer’s level/price.
- The staff layout uses the available viewport width, a native file picker and responsive preview and recovery controls. Customer templates render a colored, text-labelled membership badge beside logout and label each price with the same server-resolved tier. Tailwind and daisyUI handle presentation.

### Service boundary decision

The business perspectives are separated as logical modules, not independent network microservices:

```text
[Access and identity]
          |
          +-------------------+
          |                   |
          v                   v
[Customer catalogue]   [Staff operations]
 search and pricing     import, preview,
                        confirm, rollback
          \                   /
           \                 /
            v               v
        [Shared domain and persistence]
        validation, snapshots, SQLite
```

Customer search belongs in the customer catalogue module. Login belongs in the shared access/identity module because both staff and customers authenticate through it. A separate search microservice would add an API and authorization boundary without providing value for this catalogue size.

Independent microservices are deliberately deferred. Import preview/confirm, snapshot creation, active-pointer updates, and rollback must be atomic in one SQLite transaction. Splitting staff and customer services would make that consistency harder and require service-to-service authentication, separate deployment, and shared data contracts. These module boundaries leave room to extract a service later if scale or team ownership justifies it.

Dependency direction:

![Application dependency flow](docs/architecture/system.svg)

No route may query SQLite directly for a multi-step use case. No template may calculate prices or decide authorization.

### Route map

| Method | Route | Access | Responsibility |
|---|---|---|---|
| GET | `/` | Any | Redirect to login, staff uploads or customer catalogue according to the resolved session. |
| GET/POST | `/login` | Any | Render Customer login; check CSRF, password and persisted CUSTOMER role before session creation. |
| GET/POST | `/staff/login` | Any | Render Staff login; check CSRF, password and persisted STAFF role before session creation. |
| POST | `/logout` | Authenticated | Revoke the current session and redirect to that role's login page. |
| GET | `/catalogue` | Customer | Search the active snapshot and render the customer’s derived price and stock status. |
| GET/POST | `/staff/uploads` | Staff | Upload a CSV, persist a preview batch, and show accepted/rejected row counts. |
| GET | `/staff/uploads/<batch_id>` | Staff | Re-display a stored preview and its row-level warnings. |
| POST | `/staff/uploads/<batch_id>/confirm` | Staff | Confirm exactly once and activate the new merged snapshot. |
| POST | `/staff/uploads/<batch_id>/cancel` | Staff | Cancel a preview without changing active catalogue data. |
| POST | `/staff/rollback` | Staff | Activate the current snapshot’s parent, if one exists. |

There is no customer-supplied `customer_id` or `price_level` on `/catalogue`; the authenticated user’s customer association and current database value are authoritative. A missing or unauthorized resource is returned as a safe 404/403 according to the route policy, without leaking another customer’s data.

## 5. System and component diagrams

![Logical business modules](docs/architecture/system.svg)

CSV import is staged before it changes the active catalogue:

![CSV import, confirmation, and rollback flow](docs/architecture/import-flow.svg)

## 6. Dependency rules

- Authentication is checked before all protected handlers; role checks are explicit (`customer_required`, `staff_required`).
- The customer identity and price level come from the server-side session and database, never from a customer-supplied ID or level.
- Customer search reads only the active snapshot and projects `part_number`, `description`, derived `net_cents`, and derived stock status.
- Staff-only operations are upload preview/confirm/cancel and rollback. Customer price levels are seeded and read-only in this scope.
- Import confirmation and active-snapshot changes are single SQLite transactions.
- All SQL is parameterized. CSRF protection is required for login/logout and all state-changing form submissions; state-changing forms use POST.

## 7. Directory structure

```text
backend/
  app/
    __init__.py            # Flask app factory and configuration
    db.py                  # SQLite connection, schema/migrations, transactions
    database/
      migration_runner.py # numbered SQL application and version history
      migrations/001_initial.sql
    shared/domain/value_objects/
                            # single-authority Role, PriceLevel, Money,
                            # StockStatus, and CsvSchema
    identity/
      domain/entities/     # UserIdentity and Customer
      application/         # authentication/session boundary
      infrastructure/      # server-side SQLite session persistence
    catalogue/
      domain/entities/     # CataloguePart, CatalogueSnapshot, UploadBatch
      domain/value_objects/# typed PartNumber
      application/         # search_catalogue, import_catalogue, rollback_catalogue
      infrastructure/      # CatalogueRepository and SQLite persistence adapter
    customer_catalogue/
      presentation/       # SearchResult customer read model/DTO
      routes.py            # customer login, shared session handling and catalogue routes
    staff_catalogue/
      routes.py            # staff login and session-protected staff routes
    fixtures/              # SeedAccount data and development seed operation
frontend/
  templates/
    base.html              # shared layout/navigation
    auth/customer_login.html
    auth/staff_login.html
    auth/_login_form.html   # reusable fields; role enforced before session creation
    catalogue/search.html
    staff/upload.html
    staff/upload_preview.html
  static/
    css/app.css            # Tailwind output and small project overrides
    js/                     # only progressive-enhancement scripts
    icons/                 # reviewed, locally bundled icons if needed
tests/
  domain/                  # pricing and CSV/domain rules
  integration/             # SQLite transaction and snapshot behavior
  web/                     # Flask route and authorization behavior
  browser/                 # Playwright login, import, search, rollback, responsive flows
specs/architecture/        # additional approved ADRs, if needed
docs/architecture/         # rendered SVG architecture diagrams
BUSINESS_SPEC.md
ARCHITECTURE.md
DEVELOPMENT_LOG.md         # approval and material decision history
pyproject.toml
package.json               # Tailwind/daisyUI build tooling, if using a local CSS build
Dockerfile                 # multi-stage CSS/runtime/test build, ARM64 and x86-64
compose.yaml               # loopback-only local demo with a persistent data volume
gunicorn.conf.py           # one process, four request threads
README.md                  # launch, accounts, upload, rollback and hosting notes
```

Feature directories depend on canonical shared value objects and context-owned modules. All imports and tests use the canonical paths; obsolete `app.domain.*`, `app.auth.*`, `app.catalogue.search`, and import-service compatibility shims have been removed. Customer conversion is named `to_customer_search_result` and accepts a validated `CataloguePart`. Tests use isolated SQLite databases.

## 8. Persistence strategy

SQLite foreign keys are enabled on every connection. IDs are integer primary keys; timestamps are UTC ISO-8601 text. Monetary values are integer cents.

```sql
CREATE TABLE customers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL,
  price_level TEXT NOT NULL CHECK (price_level IN ('BRONZE','SILVER','GOLD'))
);

CREATE TABLE users (
  id INTEGER PRIMARY KEY,
  email TEXT NOT NULL UNIQUE,
  password_hash TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('STAFF','CUSTOMER')),
  customer_id INTEGER UNIQUE REFERENCES customers(id),
  CHECK ((role = 'CUSTOMER' AND customer_id IS NOT NULL) OR
         (role = 'STAFF' AND customer_id IS NULL))
);

CREATE TABLE sessions (
  id_hash TEXT PRIMARY KEY,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);

CREATE TABLE catalogue_snapshots (
  id INTEGER PRIMARY KEY,
  parent_snapshot_id INTEGER REFERENCES catalogue_snapshots(id),
  source_upload_id INTEGER,
  created_at TEXT NOT NULL,
  created_by_user_id INTEGER NOT NULL REFERENCES users(id)
);

CREATE TABLE catalogue_parts (
  snapshot_id INTEGER NOT NULL REFERENCES catalogue_snapshots(id) ON DELETE CASCADE,
  part_number TEXT NOT NULL,
  description TEXT NOT NULL,
  list_price_cents INTEGER NOT NULL CHECK (list_price_cents >= 0),
  stock_quantity INTEGER NOT NULL CHECK (stock_quantity >= 0),
  PRIMARY KEY (snapshot_id, part_number)
);

CREATE TABLE app_state (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE upload_batches (
  id INTEGER PRIMARY KEY,
  created_by_user_id INTEGER NOT NULL REFERENCES users(id),
  status TEXT NOT NULL CHECK (status IN ('PREVIEWED','CONFIRMED','CANCELLED')),
  created_at TEXT NOT NULL,
  confirmed_snapshot_id INTEGER REFERENCES catalogue_snapshots(id)
);

CREATE TABLE upload_rows (
  id INTEGER PRIMARY KEY,
  batch_id INTEGER NOT NULL REFERENCES upload_batches(id) ON DELETE CASCADE,
  row_number INTEGER NOT NULL,
  part_number TEXT,
  description TEXT,
  list_price_cents INTEGER,
  stock_quantity INTEGER,
  accepted INTEGER NOT NULL CHECK (accepted IN (0,1)),
  error_reason TEXT,
  duplicate_warning TEXT
);

CREATE INDEX idx_catalogue_parts_part_number
  ON catalogue_parts (snapshot_id, part_number);

CREATE INDEX idx_catalogue_parts_description
  ON catalogue_parts (snapshot_id, description);
```

`app_state` contains exactly one `active_snapshot_id` value after seed data exists. The first seed catalogue is snapshot 1 with no parent. Each confirmed import creates a new snapshot by copying the active snapshot, then applying the last valid occurrence for each uploaded part number. Invalid rows never enter `catalogue_parts`; omitted parts remain because the operation is a merge.

Preview parses and validates the whole file, stores row-level outcomes, and leaves `active_snapshot_id` unchanged. Confirm requires the batch to be `PREVIEWED`, then in one transaction creates the child snapshot, copies/applies rows, updates `app_state`, and marks the batch confirmed. Cancel marks a preview cancelled without changing the catalogue. A confirmed batch cannot be confirmed twice.

Rollback sets `active_snapshot_id` to the current snapshot’s `parent_snapshot_id` in a transaction. It does not delete snapshots or upload history. If there is no parent, the staff action reports that rollback is unavailable. This provides one-step rollback to the immediately preceding active snapshot, including after a sequence of imports.

### Pricing and stock

```text
discount_percent = {BRONZE: 10, SILVER: 15, GOLD: 20}[customer.price_level]
net_cents = floor((list_price_cents * (100 - discount_percent) + 50) / 100)
```

The `+50` implements standard nearest-cent rounding for non-negative amounts. The application rejects negative money and stock at validation/database boundaries. It renders `net_cents / 100` with exactly two decimals and the label “ex VAT”; it renders stock quantity `0` as “Out of stock” and any positive quantity as “In stock”, never the quantity itself.

Customer price levels are seeded before use and read from `customers.price_level` on every search; no staff level-edit transaction exists in this scope. Future account administration may add that operation.

### Search strategy and indexes

Catalogue searches always constrain by the active `snapshot_id` first. The composite part-number index supports exact and prefix searches without scanning unrelated snapshots. The description index supports simple prefix searches. If the UI later requires arbitrary substring or fuzzy description search, add SQLite FTS5 as a deliberate extension; do not introduce a separate search service for this application size.

## 9. Engineering and naming conventions

- Python modules/functions/variables: `snake_case`; classes: `PascalCase`; constants: `UPPER_SNAKE_CASE`.
- SQL tables/columns: `snake_case`; enum-like values are uppercase strings constrained by `CHECK` clauses.
- Routes use lowercase hyphen-separated paths; HTML forms use POST for mutations.
- Domain errors are typed where useful (`CsvRowError`, `InvalidUploadState`, `AuthorizationError`) and become safe user-facing messages at the route boundary.
- Log upload ID, actor ID, outcome counts, and snapshot IDs; never log passwords, session tokens, or customer prices unnecessarily.
- Test files are `test_*.py`; test names describe behavior, for example `test_invalid_row_does_not_change_active_snapshot`.

## 10. Git branching and commit conventions

The repository currently has no Git metadata, so this is a future convention rather than an operation performed here.

- Stable branch: `main`.
- Short-lived branches: `feature/<use-case>`, `fix/<issue>`, `refactor/<area>`.
- Commits use imperative Conventional Commit-style prefixes: `feat:`, `fix:`, `test:`, `docs:`, `refactor:`.
- Checkpoints: approved specifications → RED tests → verified implementation. Merge requires passing focused tests and review of authorization and money changes.
- The developer/Git Manager controls branch creation, staging, commits, merges, and pushes.

## 11. Architecture decision records

### ADR-001 — Flask modular monolith with SQLite

- **Context:** Small, server-rendered assessment app with a four-hour implementation target and no deployment requirement.
- **Alternatives:** Django, SPA/API, or a larger service architecture.
- **Decision:** Flask, explicit SQLite access, feature modules, server-rendered templates.
- **Justification:** Minimal setup and transparent behavior for the required workflows.
- **Trade-offs:** Less built-in administration and less future horizontal scalability; appropriate for the stated scope.
- **Consequences:** Keep boundaries clear so persistence or UI can be replaced later.
- **Approval:** Pending developer approval.

### ADR-002 — Immutable catalogue snapshots with active pointer

- **Context:** Confirmed imports must be recoverable and rollback must not delete data.
- **Alternatives:** Mutate one parts table, or keep only CSV files.
- **Decision:** Store immutable per-snapshot parts, parent links, upload outcomes, and one active snapshot pointer.
- **Justification:** Makes merge, auditability, restart behavior, and immediate rollback deterministic.
- **Trade-offs:** Copies the small catalogue per confirmed upload; acceptable for the demo and simpler than diff storage.
- **Approval:** Pending developer approval.

### ADR-003 — Integer cents for money

- **Context:** Prices require two-decimal display and deterministic discounting.
- **Alternatives:** Floating point, decimal strings, or a decimal database type.
- **Decision:** Store and calculate non-negative amounts as integer cents with explicit nearest-cent rounding.
- **Justification:** Avoids binary floating-point errors and makes tests exact.
- **Approval:** Pending developer approval.

## 12. Initial technical setup plan

The implementation agent should create only the minimum foundation needed for the first vertical slice:

1. `pyproject.toml`, Flask/pytest dependencies, app factory, and test configuration.
2. SQLite connection helper, initial migration, foreign-key setup, and seed command/fixture for one staff plus three garages and an initial catalogue snapshot.
3. Login/logout/session middleware and role guards.
4. Domain functions and tests for cents pricing, CSV validation, duplicate resolution, and stock status.
5. Upload preview/confirm and snapshot persistence, then customer search and role-specific presentation.

The container builds CSS with Node and serves Flask on Python 3.12/Gunicorn as UID/GID 10001. Compose binds to loopback and persists SQLite and the signing secret in `/data`. The runtime disables Flask debug and uses the same session guards as local runs. Single-worker operation remains the supported configuration. Historical container architecture checks predate UC-005/006 and require a rebuilt image for current verification.

## 13. Known risks and trade-offs

- SQLite is suitable for the demo but should not be presented as a high-concurrency production catalogue service.
- One-step parent rollback is deliberately narrow; a future requirement for arbitrary snapshot selection would need a staff snapshot-history UI and a revised authorization decision.
- Session expiry cleanup can be opportunistic during login/request handling; there is no worker.
- CSV parsing needs explicit size/encoding limits and upload filename/content checks to avoid resource abuse, while preserving row-level rejection behavior.
- Seed credentials are for demonstration only and must be documented as non-production fixtures.

## 14. Approval status

This architecture is **approved** for implementation with:

1. Flask + Jinja + Tailwind/daisyUI + explicit SQLite access as the implementation stack.
2. Playwright for real browser and responsive UI testing.
3. The schema and immutable snapshot/active-pointer model.
4. The route boundaries, server-side session model, and authorization rules.
5. Integer-cent pricing and nearest-cent rounding.
6. The focused test plan below.

Approval and material changes should be recorded in `DEVELOPMENT_LOG.md` as implementation proceeds.

### Focused automated test plan

- Pricing: Bronze/Silver/Gold exact cents, rounding edge cases, and no price above list.
- CSV: missing fields, malformed prices/stock, negative values, valid rows surviving invalid rows, duplicate last-valid-wins behavior, and row-level warnings.
- Snapshots: preview does not change active data; confirm merges and activates; omitted parts remain; invalid rows do not enter a snapshot; repeated confirm is rejected; rollback restores the parent and preserves both snapshots.
- Authentication: hashed password login, invalid login, logout/session expiry, and seeded customer/staff identities.
- Authorization: anonymous redirect, customer blocked from staff routes, staff blocked from customer-only assumptions, and customer search cannot select another customer or submit a different level.
- Catalogue behavior: active snapshot search, ex-VAT two-decimal display, zero/positive stock labels, and seeded customer price levels.
