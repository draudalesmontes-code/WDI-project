# UC-004 — Verify critical behavior

> **Scope update.** UC-005 superseded the original development staff context with a shared password login and a server-resolved STAFF session. UC-006 defines the responsive workspace and tier display. Original slice estimates, approval notes and verification results below describe their historical checkpoints.


Status: **Implemented verification: executable tests, browser screenshots, performance baseline and security audit evidence collected.**

This use case is a cross-cutting verification slice. It defines the executable pytest and Playwright coverage required to establish confidence in every approved P0 flow. It does not add product behavior, a new route, or a new persistence model.

## 1. Objective and requirement traceability

### Objective

Give the developer reliable, repeatable evidence that the implemented Flask/Jinja application preserves the approved business rules across the domain, SQLite persistence, HTTP boundary, and real browser UI.

### Traceability

| Scope covered | Requirements | Rules/invariants | Source use case |
|---|---|---|---|
| Safe CSV upload, row validation, duplicates, preview | REQ-001–REQ-003, REQ-008, NFR-002 | BR-006–BR-010, INV-004–INV-005 | UC-001 |
| Seeded customer login and session isolation | REQ-004, REQ-008, NFR-003, NFR-006 | BR-005, BR-011–BR-012, INV-001–INV-002 | UC-002 |
| Entitled search result and price/stock projection | REQ-005–REQ-006, REQ-008, NFR-003, NFR-005 | BR-001–BR-005, BR-008, BR-012, INV-001–INV-004 | UC-003 |
| Cross-cutting automated verification | REQ-008, NFR-001 | All applicable P0 rules and invariants | UC-004 |

The current scope includes shared seeded staff login and read-only garage price levels. Signup, password reset, account editing, deployment, ordering, and payment behavior are intentionally outside this verification package.

## 2. Actors, preconditions and triggers

### Actors

- **Developer/maintainer** — runs pytest and Playwright and uses failures to identify regressions.
- **Trade customer/garage user** — browser actor used to verify login, customer isolation, search, price, and stock behavior.
- **Seeded staff session** — browser actor used to verify upload, confirmation, cancellation, and rollback. This actor signs in through UC-005.
- **System under test** — Flask routes, application services, domain functions, SQLite database, Jinja templates, Tailwind/daisyUI presentation, and seeded fixtures.

### Preconditions

- Approved `BUSINESS_SPEC.md` and `ARCHITECTURE.md` remain authoritative.
- The application can be created with a test configuration using a temporary SQLite database.
- Seed data includes one staff user and three garage accounts representing Bronze, Silver, and Gold, plus a known catalogue.
- The browser suite can start the Flask application against an isolated test database; it must not use a developer’s local database or external service.
- The domain contracts already documented in `tests/domain/` are retained and completed by the corresponding production implementation.

### Triggers

- A developer runs the focused pytest suite during implementation or review.
- A developer runs the Playwright suite against the local Flask application.
- A change touches import validation, snapshots, authorization/session lookup, pricing, stock presentation, templates, or database access.

## 3. Main success flow

1. The test harness creates an isolated temporary SQLite database and applies the schema/seed fixtures.
2. Pytest executes pure domain tests for CSV validation, duplicate resolution, pricing, rounding, stock status, and snapshot transitions.
3. Pytest executes integration tests using real SQLite persistence and Flask test clients for preview/confirm/cancel/rollback, customer authentication, route guards, customer-specific projections, and tamper resistance.
4. Playwright starts the real Flask/Jinja application with deterministic seeded data.
5. A browser logs in as a seeded customer, searches for known parts, and verifies the visible description, exact ex-VAT price, status-only stock display, and safe empty state.
6. A second customer repeats the search to prove that price entitlement is derived from the server-side account context.
7. A staff browser uploads the approved sample CSV, sees accepted/rejected rows and duplicate warnings, confirms the preview, verifies the changed catalogue, and rolls back to the parent snapshot.
8. Playwright captures screenshots at key checkpoints where the browser flow is visually meaningful.
9. Performance and vulnerability checks run against the local test application.
10. The verification report records pass/fail status, measurements, screenshots, findings, and future fixes, while distinguishing behavioral failures from missing infrastructure, import/configuration failures, or unavailable browser dependencies.

## 4. Alternate and error flows

| Flow | Expected verification |
|---|---|
| CSV row has a missing field, malformed price, negative price/stock, or invalid stock integer | Upload remains usable; the row is rejected with row number/reason; valid rows survive; no invalid part is persisted. |
| CSV contains duplicate `BRK-1042` rows | Every duplicate is reported; the last valid occurrence wins; a later invalid duplicate cannot overwrite a valid row. |
| Preview is inspected before confirmation | Active snapshot and customer search results remain unchanged. |
| Preview is cancelled | Batch becomes cancelled; active snapshot is unchanged; confirmation is unavailable. |
| Confirm is submitted twice or for an already confirmed/cancelled batch | Second mutation is rejected safely; no second snapshot or duplicate activation is created. |
| Root snapshot is rolled back | Operation is rejected safely; root remains active and retained. |
| Child snapshot is rolled back | Parent becomes active; both snapshots and upload history remain persisted. |
| Invalid/expired customer session or wrong role accesses a protected route | Request is denied or redirected according to route policy; no catalogue/customer data is leaked. |
| Browser supplies `customer_id`, `price_level`, discount, price, or stock fields | Server ignores/rejects the values and derives identity, entitlement, price, and stock status from persisted state. |
| Customer searches for no matching part | Safe empty state is rendered without exposing catalogue internals. |
| Customer has zero-stock part | “Out of stock” is visible; numeric quantity is absent from the customer response and rendered HTML. |
| Staff attempts price-level editing or future account-management behavior | No current-scope route or test expectation is introduced; seeded levels remain read-only. |

## 5. Backend responsibilities

- Provide deterministic pytest fixtures for a temporary SQLite database, schema, seed users/customers/levels, root snapshot, and known parts.
- Keep pure business-rule tests independent of Flask and SQLite where domain behavior is the subject.
- Exercise real application services and parameterized SQLite queries for persistence and transaction behavior.
- Verify preview/confirm/cancel/rollback transaction boundaries and active snapshot pointer changes.
- Verify session creation/revocation, role guards, CSRF protection for state-changing forms, generic authentication errors, and expiry handling where implemented by UC-002.
- Verify customer identity and price level are loaded server-side on every search; never assert behavior based on hidden form fields or client-controlled values.
- Verify the customer response projection contains only part number, description, derived net price, and derived stock status; stock quantity and unrelated customer data must not be exposed.
- Return safe, observable error responses without requiring tests to depend on internal exception text.
- Expose a test-only application factory/configuration seam if needed; it must not alter production business semantics.

## 6. Frontend responsibilities

- Use Playwright against real rendered Jinja pages, not mocked HTML or direct service calls.
- Verify accessible labels, form submission, navigation, visible validation summaries, row-level upload outcomes, confirmation/cancel controls, rollback feedback, and empty states.
- Verify customer pages render exact two-decimal prices with the “ex VAT” label and only “In stock”/“Out of stock” status.
- Verify responsive usability at at least one desktop and one mobile viewport for login, catalogue search, and staff upload preview.
- Verify customer HTML does not contain stock quantities, another customer’s price, customer IDs, or price-level controls.
- Avoid asserting incidental CSS classes or DOM structure unless required for accessibility or a user-visible contract. Tailwind/daisyUI styling is not itself a business-rule test.

## 7. Persistence and transaction details

The tests must use an isolated SQLite file or connection per test/session as appropriate, with foreign keys enabled. No test may mutate shared development data.

### Required persistence assertions

- Preview persists `upload_batches` and `upload_rows`, including accepted/rejected outcomes, row numbers, reasons, and duplicate warnings, while leaving `app_state.active_snapshot_id` unchanged.
- Confirmation requires a `PREVIEWED` batch and, in one transaction, creates a child `catalogue_snapshots` row, copies the active parts, applies last-valid duplicate resolution, updates `app_state`, and marks the batch `CONFIRMED`.
- Invalid rows never enter `catalogue_parts`; omitted parts remain in the merged child snapshot.
- Confirmation is single-use and leaves the database in the prior valid state if it fails.
- Cancellation marks the batch `CANCELLED` without changing the active pointer.
- Rollback updates only the active pointer to the current snapshot’s parent, retains all snapshots/upload history, and rejects a root rollback.
- Customer search reads only the active snapshot and the customer’s current seeded level.

### Transaction and isolation expectations

Integration tests should inspect observable committed state through a separate connection where practical. They should verify that a failed mutation does not partially commit a snapshot, active pointer, or batch status. Tests may use rollback/cleanup fixtures, but must not weaken assertions to accommodate transaction leakage.

## 8. Authorization and security rules

- Customer identity, role, customer association, and price level are authoritative only when resolved by the backend session/database.
- Customer routes require an authenticated customer; staff routes require the seeded staff session for this slice.
- A customer cannot view another customer’s account or pricing, including by changing query parameters, form fields, cookies, or request payloads.
- Login failures are generic and do not reveal whether an account exists. Passwords are never asserted in plaintext or logged by tests.
- Session cookies must be HTTP-only and SameSite; state-changing forms require POST and CSRF protection as specified by the approved architecture.
- Upload batch IDs and snapshot IDs must be authorization-checked; a customer or unrelated actor must not read or mutate staff resources.
- SQL assertions should include parameterized inputs and search strings that attempt injection; the expected result is safe handling, not a database error or data leak.
- Tests must not introduce staff price-level editing, staff account management, signup, password reset, account editing, or deployment behavior.

## 9. Browser evidence and visual verification

Playwright should capture PNG screenshots for the primary browser journeys when possible. Screenshots are evidence of the rendered experience, not a substitute for functional assertions.

Required checkpoints include:

- customer login;
- Bronze, Silver, and Gold customer search results;
- zero-stock “Out of stock” result with quantity absent;
- staff CSV preview with accepted rows, rejected rows, and duplicate warnings;
- confirmed import result;
- rollback result showing the previous catalogue restored;
- responsive customer and staff views at desktop and mobile widths;
- material empty and error states.

Store evidence under `reports/verification/screenshots/` using deterministic names such as `customer-gold-search.png` and `staff-rollback.png`. The findings report must link each screenshot to its test and acceptance criterion. Do not capture passwords, session tokens, or unnecessary personal data.

## 10. Performance and vulnerability verification

These are proportionate checks for the practical task, not production certification or a full penetration test.

### Performance checks

- Measure representative response times for customer search, CSV preview, confirmation, and rollback using an isolated local database.
- Run search with the seeded catalogue and a larger synthetic fixture to detect obvious row-by-row regressions.
- Verify SQLite query plans use the approved snapshot/part-number indexes.
- Record median and slowest timings, fixture size, environment, and whether each result is a baseline rather than a service-level objective.
- Record visible browser loading or layout problems at desktop and mobile viewports.

### Vulnerability and security checks

- Run `pip-audit` against the Python environment and Bandit where compatible.
- Test anonymous access, wrong-role access, forged customer IDs, forged price levels, CSRF failures, session expiry, and upload-batch ownership.
- Test oversized files, malformed encodings, unexpected headers, formula-like cell content, negative values, and excessive row counts.
- Test parameterized search and upload inputs for injection safety; expected behavior is safe handling without SQL errors or data leakage.
- Review cookies, error pages, logs, password handling, and rendered HTML for secrets or unnecessary customer data.
- Record tool versions and checks that could not run. A clean tool result is evidence, not a guarantee of security.

## 11. Verification findings report

Every verification run must produce or update:

`reports/verification/UC-004-findings.md`

The report must include:

| Field | Required content |
|---|---|
| Run metadata | Date/time, commit or working-tree identifier, Python/browser/tool versions, environment, fixture size |
| Scope | Tests, browser journeys, performance checks, vulnerability checks, and checks not run |
| Results | Passed, failed, blocked, and not-run counts with links to output |
| Browser evidence | Links to screenshots and the journey/checkpoint they prove |
| Performance | Measurements, query-plan observations, and comparison with the previous baseline when available |
| Findings | ID, severity, affected use case, reproduction steps, evidence, and current impact |
| Future fixes | Proposed remediation, priority, owner, and whether it is inside or outside current scope |
| Limitations | Test-only assumptions, seeded staff identity, and why results are not production certification |

Use severity levels `Critical`, `High`, `Medium`, `Low`, and `Informational`. Findings must be recorded even when the fix is deferred.

## 12. Reliable execution flow diagram

```text
[pytest domain]
  | CSV rules, pricing, stock, snapshot contracts
  v
[pytest integration: isolated SQLite + Flask test client]
  | auth/authorization, persisted preview, atomic confirm, rollback,
  | customer projection, tamper resistance
  v
[start Flask app with same isolated fixture]
  |
  +--> [Playwright customer flow]
  |      login -> search -> entitled price/status -> logout/denial checks
  |
  +--> [Playwright staff flow]
         upload -> preview warnings -> confirm -> visible change
                    -> rollback -> previous catalogue restored
  |
  v
[test report]
  pass/fail + behavioral failure vs infrastructure/configuration failure
```

The stages are ordered so domain contracts expose rule failures early, integration tests prove persistence and authorization, and browser tests prove the user-visible end-to-end flows. Browser tests may run in parallel only when each worker receives an isolated database and port.

## 13. Detailed acceptance criteria

| ID | Given | When | Then | Traceability / invariant |
|---|---|---|---|---|
| UC-004-AC-01 | A valid sample CSV and a known active snapshot exist | A staff actor previews the CSV | Accepted rows are shown/persisted, rejected rows and reasons are shown, and the active snapshot remains unchanged | REQ-001–003; BR-006, BR-009; INV-005 |
| UC-004-AC-02 | The sample contains malformed rows and zero stock | The upload is previewed and confirmed | Invalid rows are excluded without crashing; valid rows are usable; zero stock remains representable as “Out of stock” | REQ-002–003; BR-006, BR-008; INV-004–005 |
| UC-004-AC-03 | The CSV contains duplicate `BRK-1042` rows with different prices | The file is parsed/resolved | Every duplicate emits a warning and the last valid occurrence is the effective row; an invalid duplicate cannot overwrite it | REQ-003; BR-007; INV-005 |
| UC-004-AC-04 | A preview has valid and invalid outcomes | Staff confirms once | One child snapshot is committed, valid rows merge into it, omitted parts remain, the active pointer moves, and invalid rows are absent | REQ-002; BR-009; INV-004–005 |
| UC-004-AC-05 | A batch is already confirmed or cancelled | Staff retries confirmation | The retry is rejected safely and creates no additional snapshot or active-pointer change | REQ-008; BR-010; INV-005 |
| UC-004-AC-06 | A current child snapshot has a parent | Staff rolls back | The parent becomes active, all snapshots remain queryable, and customer search reflects the restored catalogue | REQ-008; BR-010; INV-005 |
| UC-004-AC-07 | The root snapshot is active | Staff requests rollback | The request fails safely and the root remains active | REQ-008; BR-010 |
| UC-004-AC-08 | Seeded Bronze, Silver, and Gold customers have sessions | Each customer searches the same priced part | Net prices are respectively 90%, 85%, and 80% of list price, rounded to cents, and labeled ex VAT | REQ-005–006; BR-001–004; INV-003 |
| UC-004-AC-09 | A customer has a zero-stock or positive-stock part | The customer views search results | Only “Out of stock” or “In stock” is displayed; stock quantity is not exposed | REQ-005; BR-008; INV-004 |
| UC-004-AC-10 | Customer A is authenticated | A request attempts to select Customer B or another price level | The backend ignores/rejects the override and returns only Customer A’s entitlement and allowed projection | REQ-004–006; NFR-003; BR-005, BR-012; INV-002 |
| UC-004-AC-11 | No valid customer session exists | An anonymous, expired, or wrong-role actor requests `/catalogue` | Access is denied/redirected according to route policy and no catalogue/customer data is leaked | REQ-004, REQ-008; INV-002 |
| UC-004-AC-12 | A seeded customer or staff actor uses the real browser UI | The login/search or upload/rollback flow is completed at desktop and mobile viewports | The expected pages, controls, messages, and results are usable and visible without relying on mocked frontend behavior | REQ-004–008; NFR-001–003 |
| UC-004-AC-13 | The application is configured for tests | The focused suites run | Tests use isolated deterministic data and report infrastructure/configuration failures separately from behavioral failures | REQ-008; NFR-001–002 |

## 14. Automated test matrix and responsibility allocation

Priority P0 applies to all rows below. “TDD Agent” owns pure domain rules and state-transition contracts; this use-case agent owns application orchestration, SQLite integration, Flask boundary, and Playwright flow tests.

| Test ID | Scenario | Expected behavior | AC | Rule/invariant | Level | Responsible |
|---|---|---|---|---|---|---|
| UC004-D-01 | Required CSV fields/numeric values | Valid rows accepted; malformed/missing/negative values rejected with row reasons | 01–02 | BR-006; INV-004–005 | pytest domain | TDD Agent |
| UC004-D-02 | Duplicate `BRK-1042` resolution | Last valid row wins; all duplicates warn; invalid later row cannot win | 03 | BR-007; INV-005 | pytest domain | TDD Agent |
| UC004-D-03 | Bronze/Silver/Gold cents pricing and rounding | Correct net cents, never above list price, exact two-decimal ex-VAT formatting | 08 | BR-001–004; INV-003 | pytest domain | TDD Agent |
| UC004-D-04 | Stock status | Zero/positive quantities map to approved labels; negative quantity rejected | 09 | BR-008; INV-004 | pytest domain | TDD Agent |
| UC004-D-05 | Snapshot preview/merge/immutability | Preview is non-mutating; confirm creates child, merges valid rows, retains omitted parts | 01, 04 | BR-009; INV-004–005 | pytest domain | TDD Agent |
| UC004-D-06 | Confirm-once and rollback state transitions | Reconfirm/root rollback fail safely; parent rollback retains snapshots | 05–07 | BR-010; INV-005 | pytest domain | TDD Agent |
| UC004-I-01 | Persist preview and row outcomes | Batch/rows persist; active pointer and effective parts are unchanged | 01 | BR-006, BR-009 | pytest + SQLite integration | Use-case agent |
| UC004-I-02 | Atomic confirmation | One committed transaction creates child, applies valid rows, moves pointer, confirms batch | 04 | BR-009; INV-004–005 | pytest + SQLite integration | Use-case agent |
| UC004-I-03 | Failed confirmation/cancel/reconfirm | No partial state; cancellation and duplicate confirmation are safe | 02, 05 | BR-010; INV-005 | pytest + SQLite integration | Use-case agent |
| UC004-I-04 | Rollback persistence | Parent becomes active without deleting snapshots/history; root rollback is rejected | 06–07 | BR-010 | pytest + SQLite integration | Use-case agent |
| UC004-I-05 | Login/session and role guards | Seeded credentials establish customer session; invalid/expired/wrong-role requests are denied; logout revokes session | 08, 11 | INV-002; NFR-006 | Flask integration | Use-case agent |
| UC004-I-06 | Customer projection and tamper resistance | Search derives customer/level server-side, scopes active snapshot, excludes quantity and other customer data | 08–10 | BR-005, BR-012; INV-002–003 | Flask integration | Use-case agent |
| UC004-I-07 | CSRF and safe error behavior | State-changing requests require CSRF; malformed upload and invalid IDs produce safe responses | 01–02, 05, 11 | NFR-002; INV-005 | Flask integration | Use-case agent |
| UC004-B-01 | Customer login and catalogue search | Real browser sees entitled price, ex-VAT label, status-only stock, and empty state | 08–12 | BR-001–005, BR-008; INV-002–004 | Playwright | Use-case agent |
| UC004-B-02 | Cross-customer isolation | Bronze/Silver/Gold sessions see their own prices; URL/form tampering cannot change entitlement; quantity is absent from HTML | 08–10 | BR-005, BR-012; INV-002 | Playwright | Use-case agent |
| UC004-B-03 | Staff upload preview/confirm | Real UI shows accepted/rejected rows, reasons, duplicate warnings, and confirmation result | 01–04, 12 | BR-006–009; INV-005 | Playwright | Use-case agent |
| UC004-B-04 | Staff cancel and rollback | Cancel preserves catalogue; confirm then rollback restores prior visible result and retains history | 05–07, 12 | BR-009–010 | Playwright | Use-case agent |
| UC004-B-05 | Responsive/accessibility smoke coverage | Login, catalogue, preview, and feedback remain usable at desktop/mobile viewports | 12 | NFR-001–003 | Playwright | Use-case agent |

Existing RED domain contracts in `tests/domain/test_csv_import.py`, `tests/domain/test_pricing.py`, and `tests/domain/test_snapshots.py` are the starting point for the TDD Agent. UC-004 adds the integration/browser rows above; it must not duplicate pure domain assertions unless the second level independently verifies a critical boundary.

## 15. Dependencies

- Approved UC-001, UC-002, and UC-003 behavior and their seeded fixtures.
- Flask application factory and route modules.
- SQLite schema/migrations, seed data, active snapshot pointer, and session persistence.
- Domain contracts for CSV parsing, pricing, stock status, and snapshots.
- pytest, Flask test client, temporary database fixtures, and Playwright/browser binaries.
- Test configuration that binds the browser application to an isolated database and predictable base URL.
- No external APIs, identity provider, deployment target, or production staff authentication system.

## 16. Expected files

Only this specification is changed by this planning task. During approved implementation, the minimum expected test/configuration files are:

| Path | Responsibility |
|---|---|
| `tests/domain/test_csv_import.py` | Existing pure CSV validation and duplicate contracts; maintained by TDD Agent. |
| `tests/domain/test_pricing.py` | Existing pure pricing/rounding/stock contracts; maintained by TDD Agent. |
| `tests/domain/test_snapshots.py` | Existing pure snapshot state-transition contracts; maintained by TDD Agent. |
| `tests/integration/test_catalogue_persistence.py` | SQLite preview, confirmation, cancellation, merge, immutability, atomicity, and rollback. |
| `tests/web/test_auth_and_catalogue.py` | Flask login/session, role guards, customer isolation, projection, CSRF, safe errors. |
| `tests/web/test_staff_import.py` | Flask upload preview/confirm/cancel/rollback contracts and authorization. |
| `tests/browser/test_customer_catalogue.py` | Playwright seeded login, search, price/stock projection, isolation, empty state, responsive checks. |
| `tests/browser/test_staff_catalogue.py` | Playwright upload preview/confirm/cancel/rollback and visible feedback. |
| `tests/conftest.py` | Isolated SQLite/application fixtures shared by pytest tests. |
| `playwright.config.*` or `pyproject.toml` | Browser base URL, startup command, browser projects, and test reporting. |

The implementation must reuse the approved directory structure and existing conventions. No generic test framework, repository layer, or speculative production abstraction is required by UC-004.

## 17. Concrete implementation sequence

1. Preserve and complete the existing TDD Agent domain contracts; verify their traceability to the acceptance criteria above.
2. Add isolated SQLite/application fixtures with seeded staff identity, Bronze/Silver/Gold customers, root snapshot, and known sample parts.
3. Implement integration tests for preview persistence, active-pointer stability, confirmation merge, invalid-row exclusion, cancellation, confirm-once, and rollback.
4. Implement Flask boundary tests for login/session lifecycle, role guards, CSRF, safe error responses, customer projection, active-snapshot scope, and tamper resistance.
5. Add Playwright application startup and deterministic test-data reset.
6. Add the customer browser flow at desktop and mobile viewports, including all three seeded price levels, status-only stock, empty results, logout, and denial checks.
7. Add the staff browser flow for the approved sample CSV, preview warnings, confirm, cancel, and rollback.
8. Run focused pytest and Playwright suites, classify failures, and record actual results in the implementation handoff. Do not mark infrastructure failures as behavioral passes.
9. Review coverage against every P0 acceptance criterion and remove tests for excluded features.

## 18. Risks, time budget and scope control

### Risks and mitigations

- **Shared mutable test data** can make browser results order-dependent. Mitigate with per-test/per-worker SQLite databases and deterministic seed reset.
- **Testing only domain functions** could miss authorization or projection leaks. Require Flask integration and browser assertions for server-controlled identity and rendered output.
- **SQLite transaction leakage** could leave an active pointer or batch half-updated. Use separate-connection checks and explicit failure-path assertions.
- **Browser tests may be brittle** if they depend on styling markup. Select accessible labels/roles and user-visible text; avoid incidental classes.
- **Fixtures could mask missing authorization.** Sign in through `/staff/login` before exercising staff operations. Verify each login page rejects the other account role before creating a session.
- **Timebox pressure** may tempt broad coverage of excluded account features. Keep all effort on P0 flows and the matrix above.

### Recommended budget

Target **45–60 minutes** within the approved implementation timebox: 15 minutes for fixtures/integration setup, 15 minutes for Flask boundary tests, 15–25 minutes for Playwright flows, and 5 minutes for focused execution/traceability review. If time is constrained, retain all domain contracts and the minimum browser smoke flows for customer search and staff import-confirm-rollback; defer extra browser-engine permutations while preserving the acceptance criteria.

### Minimum viable package

All P0 domain contracts, real SQLite transaction tests for import/rollback, Flask authorization/projection tests, and one desktop plus one mobile Playwright path for customer search and staff import/rollback.

### Deferred improvements

Cross-browser matrix expansion, accessibility automation beyond smoke assertions, large-scale load testing, mutation testing, production account provisioning, customer account administration, and deployment verification. Baseline performance and vulnerability checks are current-scope verification; production-grade certification is deferred.

## 19. Approval status

**Approved for implementation by the developer.** Verification covers:

- the cross-cutting scope and traceability to REQ-008 and UC-001–UC-003;
- the split of pure domain tests to the TDD Agent and integration/browser flow tests to this use-case agent;
- the isolated SQLite and real Flask/Jinja/Playwright test strategy;
- the acceptance criteria, security assertions, and concrete expected test files;
- the explicit exclusion of staff price-level editing, staff account provisioning, signup, password reset, account editing, and deployment.

Actual results, screenshots, baseline measurements and findings are recorded in `reports/verification/index.html`. Unperformed browser-engine/load/certification checks remain explicitly excluded from the results.
