# UC-003 — Search and view entitled part

> **Scope update.** UC-005 superseded the original development staff context with a shared password login and a server-resolved STAFF session. UC-006 defines the responsive workspace and tier display. Original slice estimates, approval notes and verification results below describe their historical checkpoints.


Status: **Implemented and verified: pricing, active-snapshot search, projection, indexes and browser journeys passed.**

## 1. Objective and requirement traceability

Provide an authenticated trade customer with a safe catalogue search. The customer can find a part in the active catalogue and see its description, their own server-derived ex-VAT price, and a stock status without seeing stock quantity, list price, another customer’s entitlement, or another customer’s price.

| Requirement / rule | UC-003 application |
|---|---|
| REQ-005 | Search the active catalogue and display description, own price, and stock status. |
| REQ-006 | Apply the authenticated customer’s seeded Bronze, Silver, or Gold discount ex VAT. |
| REQ-004 | Require the customer identity established by UC-002. |
| REQ-008 | Cover pricing, isolation, search, projection, and stock behavior with automated tests. |
| BR-001–BR-004 | Use 10%, 15%, or 20% discount and display the result ex VAT. |
| BR-005 | Derive pricing only from the authenticated customer’s assigned level. |
| BR-008 | Render zero stock as “Out of stock” and positive stock as “In stock”; never expose quantity. |
| BR-012 | Read seeded price levels; provide no price-level editing. |
| INV-002 | Prevent access to another customer’s account or price entitlement. |
| INV-003 | Ensure the displayed net price is non-negative, no greater than list price, and calculated from the current level. |
| INV-004 | Read only valid parts from the active catalogue. |
| NFR-005 | Use deterministic integer-cent rounding and exactly two displayed decimals. |
| NFR-006 | Use the authenticated server-side session and protected customer route. |

Out of scope: staff price-level editing, production account administration, signup, password reset, account editing, ordering, checkout, payments, VAT calculation, quantity display, deployment, and arbitrary/fuzzy full-text search.

## 2. Actors, preconditions, and trigger

### Actors

- **Primary actor:** authenticated seeded trade customer/garage user.
- **Supporting actors:** Flask application, SQLite persistence, Jinja/Tailwind/daisyUI presentation, and the seeded customer/price-level data.
- **Excluded actor for this use case:** staff. Staff use a UC-005 session for UC-001, but UC-003 exposes no staff catalogue-management behavior.

### Preconditions

1. UC-002 has established a valid, non-expired server-side customer session.
2. The session resolves to exactly one customer account.
3. That customer has exactly one seeded level: `BRONZE`, `SILVER`, or `GOLD`.
4. An active catalogue snapshot exists and contains only validated parts with non-negative list price and stock.
5. The SQLite schema and active-snapshot/part-number indexes are available.

### Trigger and input

The customer opens `GET /catalogue` and optionally submits a search term as `q`, for example `GET /catalogue?q=BRK-1042`.

The backend trims surrounding whitespace and performs a bounded, parameterized search. Search is case-insensitive for customer usability and supports exact/prefix matching against part number and description within the active snapshot. A blank query renders the search page without result rows; it does not expose the whole catalogue by default. The query is never interpreted as SQL or as a customer/price-level selector.

## 3. Main success flow

1. The browser requests `GET /catalogue?q=<term>`.
2. Flask applies the customer authorization guard before invoking catalogue search.
3. The application resolves the session to the user and customer in SQLite, rejecting missing, expired, staff, or malformed customer context.
4. The application reads the single active snapshot ID and the customer’s current seeded price level in the same read operation boundary.
5. Persistence searches `catalogue_parts` constrained by `snapshot_id`, using the approved part-number/description indexes and parameterized normalized search values.
6. For each matching part, the backend calculates net cents from the stored list-price cents and the server-derived level:

   `net_cents = floor((list_price_cents * (100 - discount_percent) + 50) / 100)`

   with Bronze = 10%, Silver = 15%, and Gold = 20%.
7. The backend derives `In stock` for positive stock and `Out of stock` for zero stock.
8. The backend returns an allowlisted result projection containing only part number, description, formatted net price such as `12.34 ex VAT`, and stock status. It does not pass list price, stock quantity, customer ID, price level, discount, or another customer’s data to the template.
9. Jinja renders the responsive catalogue page. Tailwind/daisyUI provides the form, result cards/table, status badges, and accessible empty state; no business calculation occurs in the browser.
10. The customer sees the results for their own entitlement.

## 4. Alternative and error flows

| Condition | Expected behavior |
|---|---|
| Missing, expired, revoked, or malformed session | Redirect to `/login` with a safe message; perform no catalogue query. |
| Authenticated staff session requests `/catalogue` | Reject with the project’s protected-route policy (redirect or safe 403); do not expose customer pricing. |
| Session user has no customer, or customer has an invalid/missing level | Treat as an authorization/data-integrity failure; return a safe error and log diagnostic identifiers without exposing pricing internals. No result is rendered. |
| No active snapshot | Render a safe catalogue-unavailable state; do not fail with a database traceback. |
| Blank or whitespace-only query | Render the search form and a clear prompt/empty state without returning the full catalogue. |
| No matching part | Render a safe no-results state that preserves the submitted term and does not reveal catalogue contents. |
| Query contains SQL wildcard/control characters or excessive length | Treat it as ordinary user input after trimming/bounding; parameterized SQL prevents injection. The route may return a validation message for over-limit input. |
| Stored invalid part or negative values are encountered | Do not render it; surface a safe catalogue error and log the integrity failure. Normal imports must prevent this state. |
| Browser submits `customer_id`, `price_level`, `discount`, `list_price`, `stock`, or similar tampering fields | Ignore those fields because the GET contract does not use them; derive identity, level, price, and status only from the session/database/catalogue. |
| SQLite read failure | Return a safe application error page/status, log the failure, and avoid partial or fabricated results. This use case has no write transaction. |

No customer can select a different customer’s level by changing the URL, form data, cookies, or client-side JavaScript.

## 5. Backend responsibilities

- Provide `GET /catalogue` in the customer catalogue module.
- Run the existing `customer_required` authorization guard before application logic.
- Resolve customer identity and current seeded price level server-side from the authenticated session and `customers` row.
- Read only the active snapshot; never search historical or inactive snapshots for customer results.
- Use parameterized SQL and the approved indexes. Do not query SQLite directly from a template or route for multi-step orchestration.
- Keep pricing, rounding, formatting, and stock-status rules in reusable domain functions represented by the TDD contracts: `net_price_cents`, `format_ex_vat`, and `stock_status`.
- Produce a narrow customer result projection. The projection should not contain raw list price, raw stock quantity, customer ID, price level, or discount percentage.
- Translate authentication, authorization, missing-catalogue, validation, and persistence failures into safe HTTP/template responses.
- Bound and normalize the search input, log operational failures without logging passwords, session tokens, or unnecessary customer prices, and preserve the query for a usable response.
- Keep the operation read-only. No catalogue, customer, price-level, or session mutation is permitted from this route.

## 6. Frontend responsibilities

- Render a Jinja search form with an accessible label, query value, submit control, and keyboard/focus states.
- Render result cards or a table with part number, description, formatted ex-VAT price, and stock status only.
- Use Tailwind CSS and daisyUI for responsive desktop/mobile presentation, semantic status badges, and safe empty/error states.
- Make “ex VAT” visible adjacent to every customer price or in a clearly associated price label.
- Render “In stock” / “Out of stock” only; never render the quantity or list price.
- Preserve the search term in no-results and validation responses without rendering it as unsafe HTML.
- Keep all pricing, discount, authorization, query interpretation, and stock decisions on the backend. Any progressive enhancement is advisory and cannot be authoritative.

## 7. Persistence and transaction details

### Read model

Use the approved SQLite schema:

- `sessions` resolves the opaque session to a `users` row.
- `users.customer_id` identifies the customer for a customer-role user.
- `customers.price_level` supplies the seeded current entitlement.
- `app_state.active_snapshot_id` identifies the effective catalogue snapshot.
- `catalogue_parts(snapshot_id, part_number, description, list_price_cents, stock_quantity)` supplies searchable catalogue data.

The catalogue query must include the active snapshot constraint. Exact/prefix part-number lookup is supported by `idx_catalogue_parts_part_number`; description prefix lookup is supported by `idx_catalogue_parts_description`. All SQL values are bound parameters. Search must not scan unrelated snapshots or accept a snapshot ID from the browser.

### Transaction and consistency

UC-003 performs no writes and therefore has no write transaction boundary. Use one request-scoped SQLite connection/read boundary for resolving the active snapshot, customer level, and matching parts so the response is internally consistent. Enable foreign keys on the connection as required by the architecture.

UC-001 confirmation or rollback may change the active snapshot concurrently with a later request. A search request uses the active snapshot selected for that read; it must not combine parts from multiple snapshots. The operation must not hold a long-lived lock or modify snapshot state.

### Data and projection rules

Prices remain stored as integer cents. The backend formats non-negative cents to exactly two decimals and adds the literal `ex VAT`. Stock quantity remains internal and is reduced to a status label before presentation. The database is the source of truth for price level and catalogue data; no browser field can override it.

## 8. Authorization and security rules

1. `/catalogue` is customer-protected and cannot be accessed anonymously.
2. The session is opaque, server-side, HTTP-only, SameSite, and validated for expiry/revocation according to UC-002. The browser never supplies the authoritative customer ID.
3. Only a user with the customer role and a valid customer association may receive catalogue results.
4. Price level is read from the associated customer row for every search; it is never accepted from query parameters, hidden inputs, cookies, or JavaScript.
5. Staff price-level editing is absent. Seeded levels are read-only in this scope.
6. Query input is bounded, normalized, escaped by Jinja, and passed through parameterized SQL. No SQL fragments, raw HTML, or template expressions are accepted from the customer.
7. The response projection excludes stock quantity, list price, discount percentage, customer ID, and other customers’ data. The absence of quantity and list price must be verified by tests, not only by visual inspection.
8. Authentication and authorization failures use safe responses that do not reveal whether another customer, level, part, or snapshot exists.
9. No state-changing action is exposed by this use case; if shared form/session controls are used, follow the application’s CSRF policy.

## 9. Execution flow diagram

```text
[Customer browser]
      |
      | GET /catalogue?q=<term>
      v
[Flask route: customer_required]
      |
      | validate session, role, customer association
      +-------------------- failure -------------------->
      |                                                   [safe redirect/403]
      v
[Catalogue application service]
      |
      | read active_snapshot_id + customer.price_level
      v
[SQLite read boundary]
      |
      | indexed, parameterized search scoped to active snapshot
      v
[Domain projection]
      |
      | integer-cent discount + ex-VAT formatting
      | zero/positive stock -> status label
      | remove list price, quantity, level, customer data
      +-------------------- no matches -----------------> [safe empty state]
      |
      | customer result projection
      v
[Jinja template + Tailwind/daisyUI]
      |
      v
[Customer sees part number, description, own ex-VAT price, stock status]
```

The flow is read-only. There is no confirm/commit path in UC-003; catalogue writes and snapshot transitions belong to UC-001.

## 10. Detailed acceptance criteria

| ID | Given | When | Then | Traceability |
|---|---|---|---|---|
| UC-003-AC-01 | A seeded Bronze customer is authenticated and the active catalogue contains a part priced at 1000 cents | The customer searches for that part | The result shows a net price of `9.00 ex VAT` | REQ-005/006, BR-001/004, INV-003 |
| UC-003-AC-02 | Seeded Silver and Gold customers are authenticated and search the same part | Each customer performs the same search | Silver receives 15% off and Gold receives 20% off; each result is derived from that customer’s own seeded level | REQ-006, BR-002/003/005, INV-001/003 |
| UC-003-AC-03 | A matching part has a list price whose discounted result is fractional at cent precision | The customer searches for it | The backend applies deterministic nearest-cent integer rounding and displays exactly two decimals | NFR-005, INV-003 |
| UC-003-AC-04 | A matching part has zero stock | The customer searches for it | The result shows exactly “Out of stock” and does not show the quantity | BR-008, REQ-005 |
| UC-003-AC-05 | A matching part has positive stock | The customer searches for it | The result shows exactly “In stock” and does not show the quantity | BR-008, REQ-005 |
| UC-003-AC-06 | The active catalogue contains a valid part in the current snapshot and an older value in a historical snapshot | The customer searches for the part | Only the active snapshot value is returned | REQ-005, architecture snapshot rule |
| UC-003-AC-07 | A customer is authenticated with a seeded level | The customer submits a query containing a different customer ID, price level, discount, price, or stock field | The extra values do not affect identity, price, or status, and are not rendered | BR-005/012, INV-002, NFR-003 |
| UC-003-AC-08 | Customer A and Customer B have different seeded levels | Each customer searches for the same part | Each sees only the price calculated for their own level; neither response exposes the other level or customer context | REQ-004/006, BR-005, INV-002 |
| UC-003-AC-09 | A valid customer searches by exact or prefix part number or description | The request is submitted | Matching active-snapshot results are returned without SQL injection or wildcard interpretation changing authorization | REQ-005, indexed lookup, NFR-002/003 |
| UC-003-AC-10 | A customer searches for a term with no match | The request completes | The page preserves the term and shows an accessible no-results state without leaking catalogue contents | REQ-005, safe error behavior |
| UC-003-AC-11 | No authenticated customer session exists, or the session is expired/revoked | The browser requests `/catalogue` | No catalogue data is returned and the user is redirected or rejected according to the approved auth policy | REQ-004, NFR-006, INV-002 |
| UC-003-AC-12 | A staff/development identity requests the customer catalogue | The request completes | The route does not expose customer-priced results | Architecture role guard, INV-002 |
| UC-003-AC-13 | The query is blank or whitespace-only | The customer opens/submits the catalogue page | The form and safe prompt/empty state render; the route does not enumerate the full catalogue by default | Scope decision, data exposure constraint |
| UC-003-AC-14 | A valid customer searches while the catalogue has an active snapshot | The response is rendered | The page contains the part number, description, own formatted price, and stock status, and contains neither raw quantity nor raw list price | REQ-005/006, BR-004/008, INV-003 |

## 11. Automated test matrix and responsibility allocation

Critical domain pricing and stock invariants are assigned to the TDD Agent. UC-003 flow, persistence, authorization, and browser tests are assigned to this Use-Case Specification Agent after approval. UC-004 may aggregate these tests but must not replace focused assertions.

| Test ID | Scenario / expected behavior | Acceptance criterion | Rule/invariant | Level | Priority | Responsible |
|---|---|---|---|---|---|---|
| UC003-DOM-01 | Bronze/Silver/Gold discounts produce the correct net cents | AC-01, AC-02 | BR-001–003, INV-003 | Domain | P0 | TDD Agent |
| UC003-DOM-02 | Fractional cents use nearest-cent integer rounding and never exceed list price | AC-03 | NFR-005, INV-003 | Domain | P0 | TDD Agent |
| UC003-DOM-03 | Ex-VAT formatter emits exactly two decimals and the `ex VAT` label | AC-01–03, AC-14 | BR-004, NFR-005 | Domain | P0 | TDD Agent |
| UC003-DOM-04 | Zero and positive quantities map to approved status labels; negative stock is rejected | AC-04, AC-05 | BR-008, INV-004/005 | Domain | P0 | TDD Agent |
| UC003-WEB-01 | Authenticated Bronze, Silver, and Gold customers receive their own calculated result | AC-01, AC-02, AC-08 | BR-005, INV-001/002 | Flask integration | P0 | Use-Case Agent |
| UC003-WEB-02 | Search query is scoped to the active snapshot and returns exact/prefix matches | AC-06, AC-09 | Active snapshot/index rules | SQLite integration | P0 | Use-Case Agent |
| UC003-WEB-03 | Result projection excludes list price, quantity, level, discount, customer ID, and other customer data | AC-07, AC-08, AC-14 | INV-002/003, BR-008 | Flask integration | P0 | Use-Case Agent |
| UC003-WEB-04 | Client-supplied identity/pricing/status fields cannot alter the server-derived result | AC-07 | BR-005/012, INV-002 | Flask integration | P0 | Use-Case Agent |
| UC003-WEB-05 | Anonymous, expired, malformed, or staff sessions cannot access customer results | AC-11, AC-12 | NFR-006, INV-002 | Flask web | P0 | Use-Case Agent |
| UC003-WEB-06 | No-match and blank-query states are safe and do not enumerate the catalogue | AC-10, AC-13 | Data exposure constraint | Flask web | P1 | Use-Case Agent |
| UC003-WEB-07 | Read failure or missing active snapshot produces a safe response without traceback/data fabrication | Error flows | NFR-002 | Flask integration | P1 | Use-Case Agent |
| UC003-BRW-01 | Seeded customer logs in, searches a known part, and sees own price/status | AC-01, AC-02, AC-14 | REQ-004–006 | Playwright desktop | P0 | Use-Case Agent |
| UC003-BRW-02 | Browser response shows “ex VAT” and status labels but no list price or quantity | AC-04, AC-05, AC-14 | BR-004/008 | Playwright desktop | P0 | Use-Case Agent |
| UC003-BRW-03 | Two seeded customer sessions searching the same part see different entitled prices where levels differ | AC-08 | BR-005, INV-002 | Playwright/web | P0 | Use-Case Agent |
| UC003-BRW-04 | No-match search and narrow/mobile viewport render accessible safe states | AC-10, AC-13 | Frontend responsibility | Playwright responsive | P1 | Use-Case Agent |

The existing domain contracts in `tests/domain/test_pricing.py` are the initial RED tests for the TDD-owned rows. UC-003 flow tests should use temporary SQLite fixtures and real Flask/Jinja components; mock only external dependencies, of which this use case has none.

## 12. Dependencies

- **UC-002:** seeded customer authentication, session lookup, role guard, session expiry/revocation, and server-controlled customer association.
- **UC-001:** active catalogue snapshot with valid parts, active-snapshot pointer, and part-number/description indexes.
- **Shared domain contracts:** pricing, formatting, and stock-status functions represented in `tests/domain/test_pricing.py`.
- **SQLite schema:** `users`, `customers`, `sessions`, `catalogue_snapshots`, `catalogue_parts`, and `app_state` from `ARCHITECTURE.md`.
- **Presentation setup:** Flask/Jinja templates and Tailwind/daisyUI build conventions.
- **Test setup:** pytest, Flask test client, temporary SQLite database, and Playwright browser fixtures.

No new runtime dependency, API, background worker, ORM, search service, or customer administration abstraction is required.

## 13. Expected files and implementation impact

Only this specification file is changed by the current planning task. The following are the expected implementation/test files for the later approved slice; they are not being created now.

| File | Expected responsibility |
|---|---|
| `backend/app/catalogue/routes.py` or existing catalogue route module | Define `GET /catalogue`, invoke customer guard/service, and render safe responses. Use the actual project module path once implementation structure is established. |
| `backend/app/catalogue/service.py` or existing catalogue application module | Orchestrate session/customer resolution, active-snapshot read, search, and result projection. |
| `backend/app/domain/pricing.py` | Reuse/complete integer-cent pricing, ex-VAT formatting, and stock-status contracts; domain tests are TDD-owned. |
| `backend/app/db.py` and catalogue persistence module | Parameterized active-snapshot search and read boundary; no route-level SQL bypass. |
| `frontend/templates/catalogue/search.html` | Search form, result projection, empty/error states, and accessible responsive markup. |
| `frontend/templates/base.html` and `frontend/static/css/app.css` | Reuse shared layout and Tailwind/daisyUI styles only if required. |
| `tests/web/test_catalogue_search.py` | Authorization, query scope, projection, tampering, empty/error behavior, and customer isolation. |
| `tests/integration/test_catalogue_search.py` | Temporary SQLite active-snapshot/index/read-consistency behavior, if separated by project convention. |
| `tests/browser/test_catalogue_search.py` | Playwright login/search, price/status display, isolation, no-results, and responsive checks. |

Potentially affected existing behavior: customer route registration, session guards, seed fixtures, active snapshot reads, and shared templates. No staff pricing or catalogue mutation behavior should be changed by this slice.

## 14. Concrete implementation sequence

1. Confirm UC-002 exposes a customer-only guard and a server-side user/customer lookup with seeded Bronze/Silver/Gold fixtures.
2. Confirm UC-001/schema work exposes one active snapshot, valid catalogue rows, and the approved indexes; seed a known part with positive stock, zero stock, and a price useful for rounding tests.
3. Make the TDD Agent’s domain pricing/status contracts green without changing their expected behavior.
4. Add a read-only catalogue search application operation that accepts only the normalized query and authenticated user context; keep customer/price-level resolution inside the backend.
5. Add parameterized active-snapshot exact/prefix lookup and map database rows to an allowlisted customer result projection.
6. Add the Flask route and safe authorization/error handling for anonymous, staff, invalid-context, blank, and no-result requests.
7. Add the Jinja/Tailwind/daisyUI search page and verify that templates receive no raw list price or stock quantity.
8. Write and run the focused Flask/SQLite integration tests, then the Playwright desktop/mobile flows. Record actual results; do not weaken assertions for missing infrastructure.
9. Run regression tests for UC-002 and UC-001 route/schema behavior and update `DEVELOPMENT_LOG.md` only after the developer approves the specification and material decisions.

## 15. Risks, complexity, and time budget

**Estimated complexity:** Medium, approximately 35–45 minutes of implementation plus 15–20 minutes of focused test execution/debugging within the four-hour project timebox.

**Minimum viable implementation:** authenticated customer route, active-snapshot indexed search, server-derived seeded pricing, integer-cent formatting, status-only stock display, safe empty/error states, Flask authorization/projection tests, and one Playwright customer search flow.

**Optional improvements that can be deferred:** richer result pagination, arbitrary substring/FTS5 search, advanced filters, result sorting controls, caching, and production authentication/session administration.

**Key risks and mitigations:**

- Customer data leakage through a hidden field or broad SQL row: derive identity server-side, constrain by active snapshot, use an allowlisted projection, and assert response absence in tests.
- Rounding drift between domain and template: calculate integer cents once in the backend and test boundary values.
- Stock quantity leakage through templates or serialized context: pass status only and assert rendered HTML does not contain quantity/list-price fields.
- Search returning stale data: require the active snapshot constraint and integration-test historical/current values.
- Empty-query enumeration: define blank query as a prompt/empty state and test it.
- Dependency readiness: UC-002 identity and UC-001 active catalogue are hard dependencies; keep flow tests pending rather than fabricating infrastructure if either is unavailable.

## 16. Approval status

**Specification:** Approved for implementation by the developer.

**Implemented approved decisions:**

- Customer search is exact/prefix, case-insensitive, trimmed, parameterized, and scoped to the active snapshot; blank query does not enumerate the catalogue.
- The use case is read-only and has no write transaction; one request-scoped read boundary keeps the selected active snapshot, customer level, and rows consistent.
- Customer responses contain only part number, description, formatted ex-VAT net price, and “In stock”/“Out of stock”.
- Seeded customer price levels are read-only; no staff price-level editing or account provisioning is introduced.
- Domain pricing/stock tests remain assigned to the TDD Agent; this agent owns orchestration, persistence, authorization, projection, and browser-flow tests.

**Implementation handoff:** Completed with focused integration/web tests, canonical pricing rules, NOCASE index range lookups and real customer browser evidence. See `reports/verification/index.html`.
