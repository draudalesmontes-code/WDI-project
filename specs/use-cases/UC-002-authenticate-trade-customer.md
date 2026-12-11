# UC-002 — Authenticate trade customer

> **Scope update.** UC-005 superseded the original development staff context with a shared password login and a server-resolved STAFF session. UC-006 defines the responsive workspace and tier display. Original slice estimates, approval notes and verification results below describe their historical checkpoints.


## 1. Status, objective and requirement traceability

**Status:** Implemented and verified: seeded customer authentication, SQLite session integration, Flask boundaries and browser login/logout journeys passed.

**Objective:** Allow a seeded trade customer to establish a server-controlled identity, use that identity for the customer catalogue, and end it safely through logout or session expiry. The use case establishes the identity boundary required for customer-specific pricing; it does not calculate prices or implement catalogue search.

**Primary actor:** Trade customer/garage user.

**Supporting actors and components:** Flask application, SQLite persistence, seeded customer account data, browser, and the seeded staff session.

| Reference | Relevance |
|---|---|
| REQ-004 | A seeded trade customer can log in and access only their own account context. |
| REQ-008 | Authentication, access isolation, and session behavior require automated verification. |
| NFR-003 | Customer price/account data must not be exposed across accounts. |
| NFR-006 | Passwords use salted hashes; authenticated sessions use HTTP-only, SameSite cookies. |
| BR-005 | Customer identity and pricing context are server-controlled. |
| BR-011 | Seeded staff and customer accounts are development fixtures; UC-005 authenticates the seeded staff user. |
| BR-012 | Customer price levels are seeded, read-only, and read server-side. |
| INV-001 | Every seeded customer has exactly one Bronze, Silver, or Gold level. |
| INV-002 | A customer cannot view another customer’s account or price entitlement. |

### Scope boundary

Included: seeded customer credentials, login, server-side session creation and lookup, logout/revocation, expiry handling, customer role guards, identity isolation, and STAFF/CUSTOMER isolation.

Excluded: signup, email verification, password reset, account editing, staff price-level editing, customer administration, checkout, deployment, and a production account-management system. UC-005 handles the staff branch of the same login.

## 2. Actors, preconditions and triggers

### Actors

- **Trade customer:** submits seeded credentials and accesses the catalogue as the associated customer.
- **Anonymous browser user:** may view the login form and submit credentials, but has no customer context.
- **Seeded staff session:** supports staff use cases during development. It is not a UC-002 customer actor and has no customer association.
- **Flask/SQLite system:** verifies credentials, creates/revokes sessions, resolves identity, and enforces role and customer association.

### Preconditions

- The SQLite schema exists and foreign-key enforcement is enabled.
- Seed data contains a staff user and three garage users.
- Each customer user has one customer association and that customer has one seeded price level: `BRONZE`, `SILVER`, or `GOLD`.
- Customer password values are stored only as salted password hashes.
- The catalogue route exists or is available as the protected downstream consumer of the customer session.
- A server-side session secret/configuration is present for the Flask application.

### Triggers and inputs

- `GET /login`: anonymous user requests the login page.
- `POST /login`: user submits `email`, `password`, and the CSRF token.
- `POST /logout`: authenticated user submits the CSRF-protected logout form.
- Any protected customer request: Flask resolves the session cookie and user/customer association before the route executes.
- An expired, revoked, malformed, or missing session is presented to a protected route.

The browser may submit an email and password only. It must not submit or select `customer_id`, `price_level`, discount, role, or entitlement data.

## 3. Main success flow

1. The browser requests `GET /login`; Flask renders the login form with an accessible email field, password field, CSRF token, and generic error area.
2. The customer submits seeded credentials to `POST /login`.
3. Flask validates basic input shape and retrieves the account by email using a parameterized query.
4. The authentication component verifies the password against the stored salted hash. It does not reveal whether the email or password was incorrect.
5. The backend confirms that the account is an active customer with a non-null customer association. The customer’s current price level remains in the database and is not copied from browser input.
6. In a database transaction, the backend creates an opaque session token, stores only a hash of that token in `sessions`, associates it with the user, and sets an HTTP-only, SameSite cookie.
7. Flask redirects the customer to `/catalogue` (or the approved safe post-login destination). The protected route resolves the session, user, customer association, and current seeded price level server-side.
8. The customer can now use downstream customer routes without supplying a customer identifier.
9. On `POST /logout`, Flask validates CSRF, revokes the current server-side session, clears the browser cookie, and redirects to `/login`.

## 4. Alternate and error flows

| ID | Situation | Required behavior |
|---|---|---|
| ALT-01 | Unknown email, wrong password, or inactive/malformed account | Return the login page with one generic authentication error; do not identify which credential failed; do not create a session. |
| ALT-02 | Missing, blank, or malformed credentials | Return a safe validation error; do not query with unsafe SQL; do not create a session. |
| ALT-03 | Missing, malformed, revoked, or expired session on `/catalogue` | Do not execute customer catalogue work; clear/reject the session and redirect to `/login` with a safe message. |
| ALT-04 | Session resolves to a staff user | Reject the customer-only route with the approved safe response (redirect or 403); never create a customer context from staff identity. Staff access requires the UC-005 session. |
| ALT-05 | Customer has no association or invalid price level | Treat the identity as invalid for customer access, log a diagnostic without secrets, and deny access; do not fall back to another customer or level. |
| ALT-06 | Customer tampers with query parameters, hidden fields, cookies, or form values containing another customer/level | Ignore/reject those values. Resolve identity and entitlement only from the authenticated session and database. |
| ALT-07 | Logout is repeated or session was already revoked | Complete safely as an idempotent signed-out result; no customer data is returned. |
| ALT-08 | CSRF token is absent or invalid on login/logout | Reject the state-changing request without changing session state; show a safe error or redirect according to the shared Flask error policy. |
| ALT-09 | Database/session persistence failure | Do not report a successful login or logout. Return a safe application error, preserve existing data, and log operational details without passwords or session tokens. |

## 5. Postconditions and invariants

### Successful login

- Exactly one valid server-side session is associated with the authenticated user for the login operation.
- The browser receives an opaque session cookie with HTTP-only and SameSite protections; `Secure` is enabled when served over HTTPS.
- The customer identity is the database association of the authenticated user.
- No customer ID, price level, discount, or password is trusted from the browser.

### Successful logout or expiry

- The current session is revoked or no longer accepted.
- Subsequent protected customer requests cannot access catalogue data until a new successful login.

### Preserved invariants

- `INV-001`: seeded customers retain exactly one valid level; this use case reads it and does not edit it.
- `INV-002`: no authenticated customer can use this flow to obtain another customer’s account or pricing context.
- `BR-011`: the seeded staff identity has no customer association.
- `BR-012`: price-level values remain seeded/read-only in the current scope.

## 6. Backend responsibilities

- Define Flask routes for `GET/POST /login` and `POST /logout`.
- Validate request shape and CSRF before changing authentication state.
- Retrieve users with parameterized SQLite queries and verify passwords with the approved Werkzeug-compatible salted-hash mechanism.
- Create opaque session tokens, persist only token hashes, associate sessions with user IDs, enforce expiry, and revoke sessions on logout.
- Implement reusable request-time identity resolution and explicit `customer_required`/`staff_required` guards.
- Resolve `user.customer_id` and `customers.price_level` server-side for every protected customer request; do not accept browser-selected identity or entitlement.
- Return generic authentication failures and safe authorization responses without account-enumeration details or customer data leakage.
- Preserve the architectural boundary: routes orchestrate; persistence owns SQL/transactions; downstream catalogue services receive an approved authenticated-customer context.
- Seed development staff and customer accounts. Do not add account administration, price-level editing, signup, reset, or account-editing behavior.

## 7. Frontend responsibilities

- Render a Jinja login page using Tailwind/daisyUI with labels, keyboard-accessible controls, focus states, responsive layout, CSRF token, and a generic error summary.
- Render logout as a CSRF-protected POST form/link for authenticated customer pages.
- Show only safe authentication and authorization messages; never render password hashes, session tokens, customer IDs, price levels, or another customer’s data.
- Preserve frontend/backend separation: client code may improve presentation only and must not validate identity, calculate entitlement, or decide authorization.
- The account login links to the staff entry defined by UC-005. Signup, reset and account editing remain outside scope.

## 8. Persistence and transaction details

Use the approved SQLite schema from `ARCHITECTURE.md`:

- `users`: unique email, salted `password_hash`, `role`, and nullable/constrained `customer_id`.
- `customers`: seeded name and one constrained price level.
- `sessions`: hashed opaque token as primary key, `user_id` foreign key, `expires_at`, and `created_at`.

Login transaction boundary:

1. Verify the submitted password before creating authentication state.
2. Generate a cryptographically random opaque token and hash it for persistence.
3. Insert the session row and commit atomically.
4. Set the raw token only in the response cookie after the commit succeeds.

Logout transaction boundary:

1. Resolve and validate the current session and CSRF token.
2. Delete/revoke the current session row in one transaction.
3. Commit, then clear the cookie in the response. Repeating logout is safe.

Request-time session lookup must reject expired sessions and must not resurrect them. Session cleanup may be opportunistic, but cleanup is not required for correctness. Passwords, raw session tokens, and unnecessary price data must not be logged. No migration or price-level editing transaction belongs to this use case.

## 9. Authorization and security rules

- Anonymous users may access only the login page and safe authentication responses.
- Customer routes require an unexpired, non-revoked session whose user role is `CUSTOMER` and whose `customer_id` is valid.
- Staff routes require a valid STAFF session from `/staff/login`. `/login` accepts only CUSTOMER accounts; neither login page can create a session for the other role.
- Customer identity and price level are always derived from the session’s user ID and current database row.
- Use parameterized SQL, generic login errors, CSRF protection for login/logout and all state-changing forms, HTTP-only cookies, SameSite cookies, and `Secure` cookies under HTTPS.
- Use safe post-login redirects; do not redirect to arbitrary user-supplied URLs.
- Do not expose stock quantities, password hashes, session identifiers, customer IDs, or other customer entitlements to the browser unless a later approved use case explicitly permits a field.

## 10. Reliable execution flow

```text
[Browser: GET /login]
          |
          v
[Flask renders CSRF-protected form]
          |
          v POST email + password + CSRF
[Validate input and CSRF]
          |
          +-- invalid --> [Generic error; no session] -- back to login
          |
          v
[Load user by email; verify salted hash]
          |
          +-- invalid credentials --> [Generic error; no session]
          +-- valid STAFF --> [UC-005 session and staff workspace]
          |
          v
[Transaction: insert hashed opaque session]
          |
          +-- database failure --> [Rollback; safe server error]
          |
          v
[Set HTTP-only/SameSite cookie; redirect /catalogue]
          |
          v
[Protected request resolves session -> user -> customer -> seeded level]
          |
          +-- missing/expired/revoked/tampered --> [Reject; clear cookie; login]
          |
          v
[Downstream customer use case receives server-controlled identity]
          |
          v POST /logout + CSRF
[Transaction: revoke session, commit, clear cookie]
```

## 11. Detailed acceptance criteria

| ID | Given / When / Then | Traceability |
|---|---|---|
| UC-002-AC-01 | **Given** a seeded customer with a valid password, **when** they submit `POST /login` with valid CSRF, **then** the response establishes a server-side session and redirects to the customer catalogue. | REQ-004, NFR-006 |
| UC-002-AC-02 | **Given** a wrong password, unknown email, invalid account, or malformed credentials, **when** login is submitted, **then** no session is created and the user receives a generic safe error that does not reveal account existence. | REQ-004, NFR-006 |
| UC-002-AC-03 | **Given** a successful login, **when** a protected customer request is made, **then** the backend resolves the customer from the session/user association and not from request parameters or browser state. | REQ-004, BR-005, INV-002 |
| UC-002-AC-04 | **Given** two seeded customers with different levels, **when** either customer tampers with a customer ID, price level, or discount value, **then** the request still uses only the authenticated customer’s server-side context and cannot expose the other customer’s entitlement. | REQ-004, NFR-003, BR-005, INV-002 |
| UC-002-AC-05 | **Given** a valid authenticated customer session, **when** logout is submitted with valid CSRF, **then** the session is revoked, the cookie is cleared, and later protected requests require login again. | REQ-004, NFR-006 |
| UC-002-AC-06 | **Given** a missing, malformed, revoked, or expired session, **when** `/catalogue` is requested, **then** the protected handler does not run and the user receives the approved safe unauthenticated response. | REQ-004, INV-002 |
| UC-002-AC-07 | **Given** a staff identity, **when** it accesses a customer-only route, **then** it is rejected as the wrong role; the staff login grants access only to staff workflows. | BR-011, INV-002 |
| UC-002-AC-08 | **Given** a seeded customer, **when** their session is resolved, **then** their current Bronze/Silver/Gold level is read from the database, is not editable through this use case, and remains exactly one valid level. | BR-012, INV-001 |
| UC-002-AC-09 | **Given** login/logout forms, **when** the CSRF token is missing or invalid, **then** authentication state is not changed and a safe failure is returned. | NFR-006 |
| UC-002-AC-10 | **Given** a database failure while creating or revoking a session, **when** the operation is attempted, **then** the transaction does not partially apply and the response does not claim success. | NFR-002, INV-005 |

## 12. Automated test matrix and responsibility allocation

Domain identity invariants are assigned to the TDD Agent. Application orchestration, SQLite integration, authorization, and rendered browser behavior are assigned to this Use-Case Specification Agent after approval. The matrix avoids duplicating the pricing and catalogue tests owned by UC-003.

| Test ID | Scenario and expected behavior | AC | Rule/invariant | Level | Priority | Responsible |
|---|---|---|---|---|---|---|
| UC-002-TDD-01 | Seeded customer fixture has exactly one valid price level and a valid customer association. | AC-08 | BR-012, INV-001 | Domain/fixture | P0 | TDD Agent |
| UC-002-TDD-02 | Customer identity cannot be constructed with a second customer association or invalid role/association combination. | AC-03, AC-08 | INV-001, INV-002 | Domain/model | P0 | TDD Agent |
| UC-002-FLOW-01 | Valid seeded customer login creates a persisted session and redirects to `/catalogue`. | AC-01 | REQ-004 | Flask integration | P0 | Use-Case Agent |
| UC-002-FLOW-02 | Wrong password and unknown email produce the same safe failure and no session row. | AC-02 | NFR-006 | Flask integration | P0 | Use-Case Agent |
| UC-002-FLOW-03 | Missing/invalid CSRF blocks login and logout without changing authentication state. | AC-09 | NFR-006 | Flask integration | P0 | Use-Case Agent |
| UC-002-FLOW-04 | Protected route redirects/rejects for missing, expired, malformed, and revoked sessions. | AC-06 | INV-002 | Flask integration | P0 | Use-Case Agent |
| UC-002-FLOW-05 | Logout revokes the session, clears the cookie, and repeated logout remains safe. | AC-05 | REQ-004 | Flask + SQLite integration | P0 | Use-Case Agent |
| UC-002-FLOW-06 | Customer A cannot obtain customer B’s context by changing query, form, cookie, or hidden identity values. | AC-03, AC-04 | BR-005, INV-002 | Flask authorization integration | P0 | Use-Case Agent |
| UC-002-FLOW-07 | Staff identity cannot pass the customer guard; the shared login preserves role isolation. | AC-07 | BR-011, INV-002 | Flask authorization integration | P0 | Use-Case Agent |
| UC-002-FLOW-08 | Session creation/revocation database failure rolls back and returns no false success. | AC-10 | INV-005 | SQLite integration | P1 | Use-Case Agent |
| UC-002-BROWSER-01 | Playwright customer login reaches catalogue, logout returns to login, and back-navigation cannot restore protected access. | AC-01, AC-05, AC-06 | INV-002 | Playwright browser | P0 | Use-Case Agent |
| UC-002-BROWSER-02 | Playwright sees accessible login labels, generic errors, and no account-enumeration detail for invalid credentials. | AC-02 | NFR-003, NFR-006 | Playwright browser | P1 | Use-Case Agent |
| UC-002-BROWSER-03 | Playwright verifies customer isolation using two seeded accounts through the real rendered flow. | AC-04, AC-08 | BR-005, BR-012, INV-002 | Playwright browser | P0 | Use-Case Agent |

## 13. Dependencies and expected files

### Dependencies

- Approved SQLite schema and connection/transaction helper from `backend/app/db.py`.
- Seed fixture data for `users`, `customers`, and password hashes.
- Flask application factory/configuration and shared CSRF/error policy.
- Customer catalogue route from UC-003 as the protected consumer.
- Seeded staff identity and the shared role guards used by UC-005.
- pytest/Flask test client and Playwright browser setup.

### Expected implementation files (not created by this document)

- `backend/app/auth/routes.py` — login/logout request orchestration and safe responses.
- `backend/app/auth/session.py` — password verification, session token lifecycle, session lookup, and role guards.
- `backend/app/auth/seed.py` or existing seed module — deterministic staff/customer fixtures and password hashes.
- `backend/app/db.py` and ordered migration/schema file — session tables, constraints, and transaction helpers if not already present.
- `frontend/templates/auth/customer_login.html`, `auth/staff_login.html`, and `auth/_login_form.html` — separate login pages with shared accessible form fields.
- `tests/web/test_authentication.py` — Flask flow, CSRF, session, expiry, role, and isolation tests.
- `tests/integration/test_auth_sessions.py` — SQLite commit/rollback and session persistence tests where separate from route tests.
- `tests/browser/test_customer_authentication.py` — Playwright login/logout/isolation flow.

Only this use-case specification file is modified in the current planning task. No production application code or executable flow tests are added before approval.

## 14. Concrete implementation sequence

1. Confirm this specification, the seeded-account decision, and the staff/customer role boundary with the developer.
2. Inspect/reuse the approved app factory, SQLite connection, schema migration, CSRF policy, and existing seed conventions.
3. Add or verify `users`, `customers`, and `sessions` constraints and deterministic development fixtures; do not add account administration.
4. Write the P0 Flask integration tests for valid/invalid login, session lookup, logout, expiry, role guard, CSRF, and tampering before production auth code.
5. Implement password verification, opaque hashed sessions, request-time resolution, and explicit customer/staff guards.
6. Implement login/logout routes and Jinja form/navigation using the existing Tailwind/daisyUI conventions.
7. Write and run the Playwright happy path, logout protection, generic-error, and two-customer isolation tests against a temporary SQLite database.
8. Verify that UC-003 receives only a server-controlled customer context and that customer templates do not receive unauthorized fields.
9. Run focused tests plus the existing regression suite; record actual results and any infrastructure failures.
10. Request approval of the completed use-case package before handing it to the Implementation Agent. Production implementation remains outside this document task.

## 15. Risks, complexity and time budget

**Estimated complexity:** Medium. The business behavior is small, but session revocation, CSRF, expiry, role separation, and two-customer isolation are security-sensitive.

**Recommended budget:** 35–45 minutes after approval: 10 minutes schema/fixtures and test setup, 15 minutes backend auth/session flow, 10 minutes templates/routes, and 10 minutes focused Flask/Playwright verification.

**Minimum viable implementation:** seeded customer login, hashed-password verification, server-side hashed sessions, customer role guard, logout/revocation, expiry handling, generic errors, and one real-browser isolation test.

**Deferred improvements:** production account provisioning and administration, session-management UI, password rotation, rate limiting, email verification, password reset, remember-me sessions, multi-device session listing, and deployment hardening.

**Key risks:** accidental trust of browser-supplied customer or price-level values; account enumeration through distinct errors; cookies without required flags; stale/expired sessions reaching catalogue code; conflating seeded staff access with production authentication; and tests relying on a developer’s local database.

## 16. Approval status

**Specification:** Approved for implementation by the developer.

**Sequence/flow:** Implemented for seeded customer login/logout, role guards and session lifecycle.

**Tests:** Dedicated SQLite integration and Flask authentication tests pass. Real customer browser journeys exercise login/logout for Bronze, Silver and Gold accounts.

**Implementation handoff:** Completed; results and screenshots are in `reports/verification/index.html`. UC-005 subsequently added a separate staff login page using the shared password and session services.
