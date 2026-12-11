# Final security verification

| Check | Result |
|---|---|
| Host Python dependencies | pip-audit 2.10.1 found **0 known vulnerabilities across 44 packages**. The editable application was skipped. [Raw audit](pip-audit.json) |
| Backend static analysis | Bandit 1.9.4 scanned 1,427 lines with zero scan errors. It returned one low-severity alert, zero medium and zero high. [Raw scan](bandit.json) |
| Authentication regression tests | **14 passed in 5.89 seconds** across the UC-002 and UC-005 Flask test modules. |

**Bandit triage.** B105 flagged the public algorithm identifier in `PASSWORD_SCHEME = "pbkdf2:sha256"`. The authentication service uses it to encode and validate the stored hash format. This accounts for Bandit’s exit code 1. The scan yielded zero confirmed security findings. [Authentication implementation, line 21](../../backend/app/identity/application/authentication.py#L21)

**Role enforcement.** The customer and staff handlers supply their required role to the shared authentication service. It verifies the persisted role before creating or rotating a session. Tests exercised both directions. Valid credentials at the wrong portal returned the same HTTP 401 body as unknown credentials. The failed login created zero session rows for an anonymous client and preserved an existing session for a signed-in client. The tests also exercised CSRF, cookie policy, expiry and logout replay. [Staff portal tests](../../tests/web/test_uc005_staff_authentication.py) · [Session tests](../../tests/web/test_uc002_authentication.py)

**Broader verification.** The main run reported 117 host tests passed in 80.44 seconds (including 21 browser cases across Chromium, Firefox and WebKit), 96 Docker Linux tests passed in 42.27 seconds, and a passing Docker browser flow through restart.

**Limitations.** Login rate limiting is absent. The demo uses published seeded credentials and lacks production account provisioning. Scope was limited to host Python dependencies, backend source scanning and existing authentication tests. A full penetration test and container image vulnerability scan were outside this review. [Machine-readable results](final-security.json)
