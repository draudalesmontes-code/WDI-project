# UC-001 — Staff import parts CSV

> **Scope update.** UC-005 superseded the original development staff context with a shared password login and a server-resolved STAFF session. UC-006 defines the responsive workspace and tier display. Original slice estimates, approval notes and verification results below describe their historical checkpoints.


Status: **Implemented and verified: domain, SQLite, Flask and desktop/mobile Chromium tests passed.**
Priority: **P0**  
Scope: **Staff CSV upload, row validation, duplicate warnings, preview, confirm, merged immutable snapshots, active pointer, and immediate rollback.**

## 1. Objective and requirement traceability

Enable the authenticated staff user to safely refresh the parts catalogue from a CSV. The staff member must be able to identify malformed rows before activation, see duplicate resolution warnings, confirm a valid-row merge, and immediately restore the preceding catalogue without deleting snapshot history.

Traceability:

| Source | Covered behavior |
|---|---|
| REQ-001 | Upload CSV containing `part_number`, `description`, `list_price`, and `stock`. |
| REQ-002 | Invalid rows are reported without terminating the upload; valid rows remain usable. |
| REQ-003 | Demonstrate missing price, duplicate `BRK-1042` rows with different prices, and zero stock. |
| BR-006 | Missing/invalid required values are rejected per row and cannot alter the catalogue. |
| BR-007 | Duplicate part numbers are processed in file order; the last valid occurrence wins, invalid duplicates do not overwrite it, and duplicate occurrences are warned. |
| BR-009 | Accepted rows are merged into a new snapshot; omitted existing parts remain available. |
| BR-010 | Confirmation activates a retained child snapshot; rollback activates its parent without deletion. |
| BR-013 | A preview with zero effective valid rows cannot be confirmed. |
| BR-011 | Staff access requires the seeded STAFF session established in UC-005. |
| INV-004/INV-005 | Effective parts are valid; invalid input cannot crash the system or create invalid catalogue data. |
| NFR-001/002 | Fits the timebox and fails safely with actionable feedback. |

Out of scope: staff login/session implementation, staff price-level editing, customer login, signup, password reset, account editing, ordering, deployment, arbitrary snapshot selection, and production-scale administration. Customer price levels remain seeded and read-only.

## 2. Actors, preconditions and triggers

### Actors

- **Primary actor:** seeded Ballykeel staff user with a valid STAFF session.
- **Supporting actors:** Flask application, CSV validation/import domain functions, SQLite persistence, and browser UI.
- **Unauthorised/incorrect actors:** anonymous users and customer users must not execute staff mutations. UC-005 establishes the required staff session.

### Preconditions

- Flask is configured with the approved SQLite database and schema.
- Foreign keys are enabled and seed data includes one staff user, an initial catalogue snapshot, and `app_state.active_snapshot_id`.
- The staff request is established by the server-resolved STAFF session; browser-supplied role or user identifiers are ignored.
- The submitted file is a CSV within configured size, encoding, and row-count limits.
- Existing catalogue snapshots, if any, are immutable and have a valid parent chain.

### Triggers

1. Staff selects a CSV and submits the upload form.
2. Staff reviews a persisted preview and submits confirm or cancel.
3. Staff submits rollback for the current snapshot.

## 3. Main success flow

### Upload and preview

1. Staff opens `GET /staff/uploads` and receives the Jinja upload form.
2. Staff submits the multipart CSV to `POST /staff/uploads` with a CSRF token.
3. The route verifies the seeded staff identity and delegates to the import application service.
4. The service enforces file limits, decodes the CSV safely, validates the required headers, and validates every row independently:
   - non-empty part number and description;
   - non-negative list price with at most two decimal places, converted to integer cents;
   - non-negative integer stock quantity.
5. Valid rows are retained; invalid rows receive row number and safe reason. One invalid row does not abort processing of other rows.
6. Duplicate part numbers are examined in file order. Each duplicate occurrence produces a visible warning; the last valid occurrence becomes the upload’s effective row. An invalid later duplicate is rejected and does not overwrite the last valid row.
7. The service persists an `upload_batches` record with `PREVIEWED` status and all `upload_rows` outcomes, including duplicate-warning details.
8. The service returns a preview containing counts, accepted/effective rows, rejected rows, warnings, and the batch identifier. `active_snapshot_id` is unchanged.
9. Jinja renders the preview with a summary, row-level errors, duplicate warnings, and confirm/cancel controls.

### Confirm

10. Staff submits `POST /staff/uploads/<batch_id>/confirm`.
11. The backend verifies staff authorization, CSRF, batch ownership/visibility, and that the batch is still `PREVIEWED`.
12. In one SQLite transaction, the service:
    - reads the current active snapshot;
    - creates a child snapshot with `parent_snapshot_id` set to the current snapshot;
    - copies all current parts into the child;
    - upserts only the effective valid rows from the preview;
    - updates `app_state.active_snapshot_id` to the child ID;
    - marks the batch `CONFIRMED` and records `confirmed_snapshot_id`.
13. Commit makes the child snapshot active. The response redirects to the staff result/preview page with accepted, rejected, warning, and snapshot information.

### Immediate rollback

14. Staff submits `POST /staff/rollback`.
15. The backend verifies staff authorization and CSRF, reads the active snapshot’s parent, and rejects rollback safely if no parent exists.
16. In one SQLite transaction, it updates `app_state.active_snapshot_id` to the parent ID. It does not modify or delete either snapshot or upload history.
17. The response confirms the restored snapshot and leaves the application ready for customer catalogue reads against the restored pointer.

## 4. Alternative and error flows

| ID | Condition and behavior |
|---|---|
| A1 | Missing file, empty file, unsupported encoding, oversized file, or row-limit breach: render a safe upload error; do not create a preview or change the active pointer. |
| A2 | Missing required header: reject the input as a file-level validation error naming the missing header; no catalogue mutation. |
| A3 | Missing required field, malformed price, more than two price decimals, negative price/stock, or non-integer stock: reject only that row with row number/reason; valid rows continue. |
| A4 | Duplicate part number: warn for each occurrence and show the winning valid row. A later invalid duplicate remains rejected and cannot overwrite a valid row. |
| A5 | Approved BR-013: persist/show a structurally valid preview with zero effective valid rows, disable confirmation, and reject direct confirmation requests without changing the active snapshot. |
| A6 | Preview batch is cancelled: mark it `CANCELLED`; no snapshot or pointer change. |
| A7 | Preview batch is already `CONFIRMED` or `CANCELLED`: reject repeat confirm/cancel without creating another snapshot or changing the pointer. |
| A8 | Batch is missing, belongs to another staff context, or has an invalid state: return a safe 404/409 response without exposing row data. |
| A9 | SQLite error or transaction failure during confirmation/rollback: roll back the transaction, keep the previous active pointer, show a generic safe error, and log upload/actor context without secrets. |
| A10 | Root snapshot has no parent: report rollback unavailable; retain the root as active and do not delete data. |
| A11 | Anonymous/customer request to any staff route: deny or redirect according to the shared route policy; never rely on hidden UI controls as authorization. |

The developer approved A5 under BR-013: zero-effective-row previews cannot be confirmed.

## 5. Backend responsibilities

- **Routes/presentation:** parse multipart/form data, invoke explicit staff guards, enforce POST for mutations, validate CSRF, select status/redirect responses, and render safe messages.
- **Application orchestration:** coordinate preview, confirm, cancel, and rollback; enforce state transitions and transaction boundaries; return an application result suitable for Jinja.
- **Domain:** implement pure CSV parsing, header/row validation, cents conversion, duplicate resolution, effective-row selection, and typed errors. No HTTP, session, or SQLite access.
- **Persistence:** use parameterized `sqlite3` queries, foreign keys, explicit transactions, and the approved schema. Persist upload row outcomes so a preview can be re-displayed and confirm uses the stored result rather than trusting browser data.
- **Observability:** log upload ID, actor ID, status/counts, and snapshot IDs; never log passwords, session tokens, raw file contents, or unnecessary customer prices.
- **Response safety:** escape/display CSV values through Jinja, expose only staff-authorized upload data, and avoid returning database paths or stack traces.

Required backend contracts (names may follow established project naming):

```text
preview_upload(file_bytes, *, actor_id) -> UploadPreview
confirm_upload(batch_id, *, actor_id) -> ConfirmedImport
cancel_upload(batch_id, *, actor_id) -> CancelledUpload
rollback_active_snapshot(*, actor_id) -> RollbackResult
parse_csv(file_text_or_bytes) -> ParsedPreview
resolve_duplicates(accepted_rows) -> ResolvedRows
```

`UploadPreview` must include batch ID, status, accepted/effective rows, rejected rows with row numbers/reasons, duplicate warnings, and aggregate counts. `ConfirmedImport` must include previous/current snapshot IDs and counts. Domain contracts must remain independent of Flask.

## 6. Frontend responsibilities

- Jinja-rendered pages styled with Tailwind/daisyUI, with accessible labels, focusable controls, semantic tables, and clear success/error alerts.
- Upload form: CSV file input, accepted format/limits, submit control, and staff account and logout controls.
- Preview page: accepted/effective count, rejected count, warning count, row-level error table, duplicate warning table identifying part number and winning row, and explicit Confirm/Cancel actions.
- Confirmed result: active snapshot identifier or human-readable version timestamp, outcome counts, and rollback action when a parent exists.
- Rollback result/error: clear confirmation of restored parent or unavailable-root state.
- Use POST forms and CSRF tokens for confirm, cancel, and rollback. Browser-side validation/progress enhancement is advisory only; server results are authoritative.
- Do not calculate prices, discounts, stock status, permissions, snapshot state, or duplicate winners in JavaScript. Do not expose customer price levels or stock quantities in this staff slice unless already required by another approved view.

## 7. Persistence and transaction details

Use the approved SQLite tables: `catalogue_snapshots`, `catalogue_parts`, `app_state`, `upload_batches`, and `upload_rows`, with `users` for seeded actor attribution. Monetary values are integer cents; timestamps are UTC ISO-8601 text.

### Preview transaction

- Parse/validate in memory first, then insert one `upload_batches` row and all `upload_rows` outcomes in a short transaction.
- Set batch status to `PREVIEWED` only after all row outcomes are stored.
- Do not insert into `catalogue_snapshots`/`catalogue_parts` and do not update `app_state`.
- A failure rolls back the batch and leaves the active pointer unchanged.

### Confirm transaction

```text
BEGIN IMMEDIATE
  verify batch.status = PREVIEWED
  read active_snapshot_id and current parent data
  INSERT child catalogue_snapshots(parent_snapshot_id, source_upload_id, actor)
  copy current catalogue_parts into child
  apply each effective valid upload row to child
  UPDATE app_state.active_snapshot_id = child.id
  UPDATE upload_batches SET status = CONFIRMED, confirmed_snapshot_id = child.id
COMMIT
```

Any failure rolls back the child, parts, pointer, and batch status together. The active pointer is read and updated in the same transaction so a confirmation cannot publish a partially written snapshot. A confirmed batch cannot be confirmed twice.

### Rollback transaction

```text
BEGIN IMMEDIATE
  read current active snapshot and parent_snapshot_id
  fail safely if parent is NULL
  UPDATE app_state.active_snapshot_id = parent_snapshot_id
COMMIT
```

Rollback is one-step to the immediate parent, preserves all snapshots/upload history, and must be tested after both one and multiple confirmations. Concurrent writers are outside the single-process demo scope; SQLite write locking and transaction checks must still prevent partial state.

## 8. Authorization and security rules

- All staff routes use an explicit `staff_required` guard before application work.
- Staff routes require a live STAFF session from `/staff/login`, which accepts staff accounts only.
- Never trust hidden fields, query parameters, CSV values, or browser-supplied role/user/snapshot IDs to establish authority.
- Batch reads/mutations are constrained to the server-authorized staff context. Unknown or unauthorized batches return a safe response without revealing existence or contents beyond the established route policy.
- All state changes use POST plus CSRF protection. No GET endpoint mutates catalogue state.
- Limit upload bytes, decoded size, encoding, and rows before expensive processing. Reject unsafe file-level input without exposing stack traces.
- Use parameterized SQL, enabled foreign keys, Jinja autoescaping, and safe content handling. Do not execute or render CSV fields as HTML/JavaScript.
- Log operational identifiers only; never log secrets or raw session tokens.
- No staff price-level editing, account editing, signup, reset, deployment hardening, or production authentication is part of this implementation.

## 9. Reliable execution flow diagram

```text
[Seeded staff identity]
          |
          v
[GET /staff/uploads: render form]
          |
          v
[POST CSV + CSRF]
          |
          v
[staff_required -> file limits/encoding/header checks]
          |
          v
[Validate every row] --invalid--> [row error retained; continue]
          |
          v
[Resolve duplicates in file order]
          |                         \\
          |                          \\ duplicate
          v                           v
[Effective valid rows]        [warnings + winning row]
          \\                         /
           v                       /
      [Persist PREVIEWED batch + row outcomes]
           |
           v
      [Render preview; active pointer unchanged]
           |
       +---+------------------+
       |                      |
       v                      v
[Cancel]                 [Confirm]
       |                      |
 [CANCELLED; no change]  [BEGIN IMMEDIATE]
                              |
                              v
                [copy active snapshot -> child]
                              |
                [apply effective valid rows]
                              |
                [update active pointer + batch]
                              |
                         [COMMIT]
                              |
                              v
                    [New immutable snapshot active]
                              |
                              v
                       [POST rollback]
                              |
                  [parent exists?] --no--> [safe unavailable message]
                              |
                             yes
                              v
                [transaction updates pointer to parent]
                              |
                              v
                 [Parent active; snapshots retained]
```

## 10. Acceptance criteria

| ID | Given / When / Then | Traceability |
|---|---|---|
| UC-001-AC-01 | **Given** a seeded staff identity and valid CSV headers, **when** staff uploads the file, **then** the backend accepts the multipart request, persists a `PREVIEWED` batch, and displays accepted rows/counts. | REQ-001, REQ-002 |
| UC-001-AC-02 | **Given** rows with missing fields, missing price, malformed numeric values, negative price/stock, or non-integer stock, **when** preview runs, **then** each invalid row is rejected with row number and reason, valid rows remain visible, and the request does not crash. | REQ-002, BR-006, INV-004/005 |
| UC-001-AC-03 | **Given** duplicate part numbers including `BRK-1042` with valid different prices and an invalid later duplicate, **when** preview runs, **then** every duplicate occurrence is warned, the last valid occurrence is the effective row, and the invalid occurrence cannot overwrite it. | REQ-003, BR-007 |
| UC-001-AC-04 | **Given** a persisted preview, **when** staff views it again, **then** the same row outcomes and warnings are shown from server-side persisted data; browser edits cannot change confirmation input. | BR-006/007, NFR-002 |
| UC-001-AC-05 | **Given** an unchanged active snapshot and a valid preview, **when** staff confirms, **then** one child immutable snapshot is created, effective valid rows are merged, omitted parts remain, and the active pointer moves to the child atomically. | BR-009/010, INV-004/005 |
| UC-001-AC-06 | **Given** invalid upload rows, **when** confirmation completes, **then** invalid rows are absent from the child snapshot and cannot create an invalid effective part. | BR-006/009, INV-005 |
| UC-001-AC-07 | **Given** a preview batch, **when** staff cancels it, **then** it becomes `CANCELLED` and the active pointer and snapshot count remain unchanged. | State transition, BR-009 |
| UC-001-AC-08 | **Given** a confirmed batch, **when** staff attempts to confirm it again, **then** the request is rejected safely and no second snapshot or pointer change occurs. | BR-010, idempotency invariant |
| UC-001-AC-09 | **Given** an active child snapshot with a parent, **when** staff rolls back, **then** the parent becomes active immediately, both snapshots and upload history remain, and customer reads would use the restored snapshot. | BR-010 |
| UC-001-AC-10 | **Given** the root snapshot is active, **when** staff rolls back, **then** the operation reports unavailable, leaves the root active, and deletes nothing. | BR-010, failure flow |
| UC-001-AC-11 | **Given** a database failure during confirm or rollback, **when** the transaction fails, **then** all writes roll back, the prior active pointer remains, and the user receives a safe error. | NFR-002, transaction invariant |
| UC-001-AC-12 | **Given** an anonymous or customer request, **when** it targets a staff mutation route, **then** the request is denied/redirected by server-side role authorization and no upload, confirmation, or rollback occurs. | BR-011, security rules |
| UC-001-AC-13 | **Given** a valid CSV with zero stock, **when** it is confirmed, **then** the stored stock quantity is zero and downstream catalogue behavior can render “Out of stock”; no customer-visible quantity policy is changed here. | REQ-003, BR-008 |
| UC-001-AC-14 | **Given** an oversized, undecodable, empty, or structurally invalid file, **when** staff submits it, **then** a safe actionable error is rendered, no preview is activated, and the active pointer is unchanged. | NFR-002, INV-005 |
| UC-001-AC-15 | **Given** a persisted preview has zero effective valid rows, **when** staff attempts to confirm it, **then** confirmation is rejected, no child snapshot is created, and the active pointer remains unchanged. | BR-013, INV-005 |

## 11. Automated test matrix and responsibility allocation

Domain invariants and pure business rules belong to the TDD Agent. Application orchestration, SQLite integration, HTTP authorization, and complete browser flows belong to this Use-Case Specification Agent. The same critical transition may be checked at both levels where the boundary itself is material.

| Test ID | Scenario / expected behavior | AC | Rule/invariant | Level | Priority | Responsible |
|---|---|---|---|---|---|---|
| UC-CSV-D-01 | Parse required fields and numeric values; reject malformed rows while retaining valid rows. Existing `tests/domain/test_csv_import.py`. | AC-02, AC-14 | BR-006, INV-004/005 | Domain | P0 | TDD Agent |
| UC-CSV-D-02 | Last valid duplicate wins; every duplicate warns; invalid later duplicate cannot overwrite. Existing `tests/domain/test_csv_import.py`. | AC-03 | BR-007, INV-005 | Domain | P0 | TDD Agent |
| UC-CSV-D-03 | Confirm creates immutable child, merges valid rows, retains omitted parts, and moves active pointer. Existing `tests/domain/test_snapshots.py`. | AC-05, AC-06 | BR-009/010 | Domain | P0 | TDD Agent |
| UC-CSV-D-04 | Confirming a confirmed preview is rejected without a second snapshot. Existing `tests/domain/test_snapshots.py`. | AC-08 | BR-010 | Domain | P0 | TDD Agent |
| UC-CSV-D-05 | Rollback activates parent without deleting snapshots; root rollback is rejected. Existing `tests/domain/test_snapshots.py`. | AC-09, AC-10 | BR-010 | Domain | P0 | TDD Agent |
| UC-001-I-01 | Temporary SQLite preview persists batch/rows and leaves `active_snapshot_id`, snapshot count, and catalogue parts unchanged. | AC-01, AC-04 | BR-009 | Integration | P0 | Use-Case Agent |
| UC-001-I-02 | Temporary SQLite confirm atomically creates child, copies omitted parts, applies effective rows, updates pointer, and marks batch confirmed. | AC-05, AC-06 | BR-009/010 | Integration | P0 | Use-Case Agent |
| UC-001-I-03 | Inject persistence failure during confirm; assert no child, part rows, pointer update, or batch status mutation remains. | AC-11 | INV-005 | Integration | P0 | Use-Case Agent |
| UC-001-I-04 | Cancel preview and repeat confirm/cancel; assert state transitions and no unintended snapshots. | AC-07, AC-08 | State transition | Integration | P1 | Use-Case Agent |
| UC-001-I-05 | Confirm two successive imports, rollback once, and assert immediate parent activation with all snapshots retained. | AC-09 | BR-010 | Integration | P0 | Use-Case Agent |
| UC-001-W-01 | Flask client can open/upload as seeded staff and receives preview summary, row errors, duplicate warnings, and CSRF-protected controls. | AC-01–04 | REQ-001/002, BR-006/007 | Web | P0 | Use-Case Agent |
| UC-001-W-02 | Flask client denies anonymous/customer access to upload, preview, confirm, cancel, and rollback routes. | AC-12 | BR-011 | Web | P0 | Use-Case Agent |
| UC-001-W-03 | Flask client confirms once, reports active snapshot change, rejects repeat confirmation, and exposes no stack trace. | AC-05, AC-08, AC-11 | BR-010, NFR-002 | Web | P0 | Use-Case Agent |
| UC-001-W-04 | Flask client rollback restores parent and reports root rollback unavailable. | AC-09, AC-10 | BR-010 | Web | P0 | Use-Case Agent |
| UC-001-B-01 | Playwright staff journey uploads sample CSV, sees valid/rejected rows and `BRK-1042` warning, confirms, and sees success state. | AC-01–06 | REQ-003, BR-006/007/009 | Browser | P0 | Use-Case Agent |
| UC-001-B-02 | Playwright cancel journey leaves catalogue unchanged; repeat-confirm journey cannot create another active snapshot. | AC-07, AC-08 | BR-010 | Browser | P1 | Use-Case Agent |
| UC-001-B-03 | Playwright rollback journey confirms an import, rolls back, and sees restored-parent feedback; root state shows unavailable feedback. | AC-09, AC-10 | BR-010 | Browser | P0 | Use-Case Agent |
| UC-001-B-04 | Playwright responsive/accessibility smoke check confirms upload/preview tables and alerts remain usable at mobile and desktop widths. | AC-01, AC-04 | NFR-001/002 | Browser | P1 | Use-Case Agent |

The existing domain tests are RED contracts and are not claimed as executed by this planning document. Flow tests are to be added only after developer approval and the required Flask/SQLite contracts exist.

## 12. Dependencies and expected files

### Dependencies

- Approved `BUSINESS_SPEC.md` and `ARCHITECTURE.md`.
- Seeded staff identity, initial catalogue snapshot, and database initialization.
- SQLite schema/migrations and transaction helper with foreign keys enabled.
- Domain contracts for CSV parsing, duplicate resolution, and snapshot transitions.
- Flask app factory, route guards/CSRF convention, Jinja base layout, Tailwind/daisyUI assets.
- pytest and Flask test client; Playwright environment for browser tests.
- UC-002/UC-003 are downstream consumers of the active snapshot and seeded identities, but this slice does not implement their customer flows.

### Expected implementation files

Paths follow the approved architecture and should be reconciled with the actual repository before implementation:

| File/path | Responsibility |
|---|---|
| `backend/app/db.py` and/or `migrations/*` | Schema, foreign keys, seed initial snapshot, transaction/connection helpers. Modify only as needed for this slice. |
| `backend/app/catalogue/domain/csv_import.py` | Pure header/row parsing, cents/stock validation, duplicate resolution. |
| `backend/app/catalogue/domain/snapshots.py` | Pure snapshot merge/state rules if not already present. |
| `backend/app/catalogue/imports.py` or approved catalogue application module | Preview, confirm, cancel, rollback orchestration and transaction boundaries. |
| `backend/app/staff/routes.py` | Staff upload, preview, confirm, cancel, rollback HTTP handlers and authorization integration. |
| `frontend/templates/staff/upload.html` | Native CSV picker and staff workspace controls. |
| `frontend/templates/staff/upload_preview.html` | Summary, row outcomes, warnings, confirm/cancel/rollback actions. |
| `tests/integration/test_catalogue_import.py` | SQLite persistence, atomicity, merge, state transitions. |
| `tests/web/test_staff_import.py` | Flask route authorization and response contracts. |
| `tests/browser/test_staff_import.py` | Playwright end-to-end staff flow and responsive smoke checks. |

No files outside this assigned report are changed by the current planning task. Production files above are expected implementation targets, not created here.

## 13. Concrete implementation sequence

1. Obtain developer approval for this specification, the A5 no-effective-row policy, route responses, and test allocation.
2. Inspect existing app/db/module conventions and reuse existing schema or domain contracts where present.
3. Add/verify migration and seed fixtures for immutable snapshots, active pointer, upload batches/rows, and seeded staff identity.
4. Implement or complete domain RED contracts for row validation, duplicate resolution, and snapshot state transitions; run focused domain tests.
5. Implement SQLite persistence helpers and the preview transaction; add integration tests proving the pointer is unchanged.
6. Implement confirm/cancel/rollback application services with explicit state checks and atomic transactions; add failure/atomicity integration tests.
7. Add staff Flask routes and authorization/CSRF handling; add Flask client tests for safe errors, role denial, and response data.
8. Add Jinja/Tailwind/daisyUI upload and preview templates with accessible summaries and warning/error presentation.
9. Add Playwright tests for upload preview, duplicate warning, confirmation, cancellation, rollback, repeat confirmation, root rollback, and responsive presentation.
10. Run focused pytest and Playwright suites, record actual results, inspect changed files, and request final approval before handing the package to the Implementation Agent.

## 14. Risks, complexity and time budget

Estimated complexity: **medium/high for the P0 slice**, primarily because preview persistence, immutable merge semantics, active-pointer consistency, and rollback must agree across domain, SQLite, HTTP, and browser layers.

Recommended budget within the approved four-hour target:

| Work | Budget |
|---|---:|
| Schema/seed verification and domain contracts | 25 min |
| Preview parsing/persistence and tests | 30 min |
| Confirm/merge/rollback transactions and tests | 45 min |
| Flask routes/authorization/CSRF and web tests | 30 min |
| Jinja/Tailwind/daisyUI preview UI | 25 min |
| Playwright critical journeys | 25 min |
| Focused verification and documentation | 20 min |
| **Total** | **200 min** |

Minimum viable implementation: valid-row preview, row errors, duplicate warnings, persisted preview, atomic confirm with merged immutable child, active pointer, one-step rollback, staff authorization, and focused pytest/Flask tests. Deferred improvements: richer upload history UI, arbitrary snapshot selection, background processing, CSV export, production account provisioning, and fuzzy search.

Primary risks and mitigations:

- **Pointer/snapshot inconsistency:** use one SQLite write transaction and failure-injection integration tests.
- **Browser tampering with preview data:** persist row outcomes server-side and confirm only by batch ID/state.
- **Duplicate ambiguity:** preserve file order, distinguish invalid from valid rows, and show winning row explicitly.
- **Large/malformed files:** enforce limits before full processing while retaining row-level errors for accepted input.
- **Scope drift into authentication/admin:** use UC-005 for identity and keep price-level editing outside the import workflow.
- **Test infrastructure not yet present:** record tests as pending only when dependencies are genuinely unavailable; never report unexecuted tests as passing.

## 15. Approval status

**Specification status:** Approved for implementation by the developer.
**Business scope:** Approved in `BUSINESS_SPEC.md`.  
**Architecture:** Approved in `ARCHITECTURE.md`.  
**Material decision confirmed:** A5/BR-013 rejects confirmation when a structurally valid upload has no effective valid rows, preserving the active catalogue.
**Implementation status:** Implemented using canonical catalogue domain/application/infrastructure and staff routes.
**Flow-test status:** SQLite, Flask, and real desktop/mobile Playwright tests pass. See `reports/verification/index.html` for results and screenshots.
