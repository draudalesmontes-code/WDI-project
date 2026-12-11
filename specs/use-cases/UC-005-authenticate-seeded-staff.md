# UC-005 — Authenticate seeded staff

## 1. Status, objective and traceability

Implemented separate staff and customer login pages using shared password and session services. This extension supersedes the original UC-001/002 development staff context. It lets staff reach the import workspace through a verified STAFF session. Traces to REQ-009, BR-011 and NFR-006. Current verification is recorded in `reports/verification/index.html`.

## 2. Actors, preconditions and trigger

The primary actor is the seeded staff user, `staff@example.com`, with development password `staff-development-password`. SQLite contains its password hash, STAFF role and null customer association. Existing volumes use the same credentials. The trigger is opening **Staff login** from the account login page or visiting `/staff/login` directly.

## 3. Main success flow

1. Flask renders the email/password form with CSRF protection. The staff entry uses the **Staff login** heading.
2. The staff route validates CSRF and calls `authenticate_user` with the server-selected STAFF role. The service verifies the stored salted hash and persisted role before creating or rotating a session.
3. SQLite atomically replaces any presented prior session with a new session. The response sets an opaque HTTP-only, SameSite cookie.
4. Flask redirects STAFF to `/staff/uploads`. Subsequent staff requests resolve the session before executing. The root route sends a signed-in staff user to the same workspace.
5. The staff member selects **Log out**. A CSRF-protected POST revokes the session, clears the cookie and redirects to `/staff/login`.

## 4. Alternative and error flows

| Condition | Observable outcome |
|---|---|
| Garage credentials at `/staff/login`, or staff credentials at `/login` | Generic credential error, HTTP 401. No session is created or rotated; an existing valid session remains usable. |
| Bad password or unknown account | Generic credential error, HTTP 401. |
| Missing or incorrect CSRF on login or logout | HTTP 400. Session state is preserved. |
| Absent, expired or revoked session | Staff routes redirect to `/staff/login`; customer routes redirect to `/login`. |
| Customer requests staff action, or staff requests catalogue | Guard redirects to login before exposing data or changing state. |
| Session persistence fails | Safe error response. A failed rotation preserves the previous session. |

## 5. Postconditions and security

Each new session belongs to one stored user. SQLite stores only the token digest. Legacy flags and client-supplied roles, tiers and customer IDs cannot grant access. Staff have no garage entitlement. Signup, reset and tier editing are outside scope.

## 6. Responsibilities and dependencies

Separate staff and customer templates provide role-specific headings and instructions, reusing a form-fields partial. Their separate routes select the required role on the server. The identity service owns password and role verification, the session store owns rotation, expiry and revocation, and route guards own authorization. Both use the existing seed, sessions table and CSRF mechanism.

## 7. Execution sequence

```text
Browser → staff login route → CSRF check → authenticate_user → SQLite user, password hash and STAFF role
Matching role → session rotation transaction → opaque cookie → staff uploads
Staff workspace request → session lookup → staff guard → upload workspace
Logout POST → CSRF check → delete session digest → clear cookie → Staff login
```

## 8. Acceptance criteria and test matrix

| Criterion | Acceptance check | Verification layer |
|---|---|---|
| UC-005-AC-01 | Each login page accepts only its own account role and opens that role's landing page. Wrong-role credentials produce generic HTTP 401 without creating or replacing a session. | Flask and browser |
| UC-005-AC-02 | Anonymous and garage requests cannot execute staff actions, including with legacy flags or role overrides. Staff cannot read garage prices. | Flask |
| UC-005-AC-03 | Rotation invalidates the replaced token. Expiry and logout prevent replay while independent garage sessions continue working. | SQLite and Flask |
| UC-005-AC-04 | Bad credentials produce a generic failure. Invalid CSRF prevents login or logout. | Flask |
| UC-005-AC-05 | Root sends staff to uploads, customers to catalogue and unauthenticated users to login. | Flask |

## 9. Implementation, risks and handoff

The implementation extends the UC-002 service and removes the app, runtime and Compose bypass. The primary regression risks are wrong-portal session creation and fixtures obtaining staff access without signing in. The UC-001 fixture and performance/container verifiers sign in through `/staff/login`. See `tests/web/test_uc005_staff_authentication.py`, `tests/browser/test_uc005_separate_login_pages.py` and `tests/integration/test_uc002_sessions.py`. Current host and container evidence is linked from the verification report.
