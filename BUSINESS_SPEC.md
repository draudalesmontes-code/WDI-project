# Ballykeel Motor Factors — Business Specification (DRAFT)

Status: Approved. This document is the source of truth for the code implementation.

## 1. Business overview

Ballykeel Motor Factors currently serves approximately 150 trade customers by phone. Counter staff manually look up spreadsheet data and apply each garage’s Bronze, Silver or Gold price level. The task is to demonstrate a small, reliable self-service catalogue that reduces lookup effort while keeping customer-specific pricing private.

## 2. Objectives

### Stated by the brief

- Let staff load parts from CSV without a bad row crashing the upload.
- Let a trade customer log in and search the catalogue.
- Show each customer their own price and stock status.
- Apply the customer’s assigned discount, excluding VAT.
- Use seeded customer price levels for the current implementation.
- Demonstrate automated tests for important behavior.

### Recommendation

For the assessment, optimize for a credible end-to-end demonstration and clear handling of malformed data rather than production-scale administration. The success measure is that a garage can safely find a part and see only its entitled price, while staff can recover from a flawed upload.

## 3. Actors

- **Trade customer/garage user** — logs in, searches parts, views own net price and stock status.
- **Ballykeel staff user** — uploads a parts CSV and manages catalogue snapshots. Customer price levels are seeded for now.
- **System** — authenticates users, validates/imports rows, calculates prices, isolates customer data, and reports upload outcomes.

## 4. Scope and exclusions

### In scope (brief)

- The demo includes three seeded garages and one seeded staff account.
- Shared customer and staff login with role-specific landing pages.
- Staff CSV upload of part number, description, list price and stock.
- Search by part; display customer-specific price and stock status.
- Bronze 10%, Silver 15%, Gold 20% discounts, ex VAT.
- Seeded Bronze, Silver, and Gold customer levels.
- Automated tests for important parts.
- Submission-only documentation and presentation artefacts are outside this code-focused specification.

### Explicit exclusions/recommendations for the timebox

- No customer self-registration, password recovery, checkout, ordering, payments, invoicing, VAT calculation, order history, or general CRM.
- No requirement to support all 150 customers in the demo; the data model should not prevent it, but seeded fixtures are sufficient.
- Deployment and live-link work are outside this code-focused specification.
- Recommendation: use a simple staff/customer role distinction and a minimal upload result summary; these are enabling product decisions, not separately stated brief requirements.

## 5. Functional requirements

- **REQ-001 [P0, stated]** Staff can upload a CSV containing part number, description, list price and stock.
- **REQ-002 [P0, stated]** Invalid rows do not crash the upload; valid rows remain usable or the result clearly reports what was rejected.
- **REQ-003 [P0, stated]** The sample data demonstrates valid rows, a missing list price, duplicate `BRK-1042` rows with different prices, and zero stock.
- **REQ-004 [P0, stated]** A seeded trade customer can log in; each customer can access only their own account context.
- **REQ-005 [P0, stated]** A logged-in customer can search for a part and see its description, own price and stock status.
- **REQ-006 [P0, stated]** Prices are calculated from list price using Bronze 10%, Silver 15% or Gold 20% discount, ex VAT.
- **REQ-008 [P0, stated]** The app includes automated tests for critical import, access, pricing and stock behavior.
- **REQ-009 [approved extension]** Seeded staff can sign in and out using the shared session lifecycle.
- **REQ-010 [approved extension]** Staff can use the full-width responsive workspace. Garages see a colored, labelled tier badge beside logout and their own tier-labelled result price.

## 6. Non-functional requirements

- **NFR-001 [P0, stated]** The build must fit the practical task’s maximum 4-hour timebox; target is 3 hours.
- **NFR-002 [P0, stated]** Malformed input must fail safely and informatively rather than terminate the upload flow.
- **NFR-003 [P0, recommended]** Customer price data must not be exposed across accounts in normal use; test this explicitly.
- **NFR-005 [P1, decided]** Monetary display uses standard two-decimal rounding and labels prices as ex VAT.
- **NFR-006 [P0, decided]** Passwords are stored only as salted hashes; authenticated sessions use HTTP-only, same-site cookies.

## 7. Domain entities

- **Customer** — a trade garage account and its assigned price level.
- **User account** — login identity associated with either a customer or staff; needed to enforce actor access.
- **Price level** — Bronze, Silver or Gold entitlement.
- **Part** — catalogue item with part number, description, list price and stock quantity/status.
- **Upload result** — summary of accepted and rejected rows, including reasons; recommended to make safe recovery visible.

### Current identity model

- Seed one staff account and one garage for each of Bronze, Silver and Gold.
- Store each account’s role and customer association where applicable.
- Customer identity and customer pricing must be derived server-side; browser input cannot select a customer or price level.
- Customers use **Customer login** at `/login`; staff use **Staff login** at `/staff/login`. The pages accept only their respective stored account roles, with generic rejection before creating or rotating a session. Both reuse password verification and session persistence. Successful staff sessions open `/staff/uploads`; garage sessions open `/catalogue`. Logout returns to the corresponding login page.
- Every protected route resolves the opaque session against SQLite and enforces the stored role.
- Signup, password reset, email verification, and account editing are excluded for now.

## 8. Value objects

- **Money** — non-negative list/net amount in the app’s currency, excluding VAT.
- **Stock status** — derived presentation state from stock quantity; exact labels require approval.
- **CSV row error** — row number and validation reason; recommended for actionable feedback.

## 9. Entity relationships

- A User account belongs to either staff or one Customer.
- A Customer has exactly one current Price level.
- A Part has one unique part number in the effective catalogue.
- A customer’s displayed net price is derived from Part list price and the Customer’s Price level; it is not independently authored.
- An Upload result contains accepted/rejected row outcomes and affects the effective Part catalogue only according to the duplicate policy below.

## 10. Business rules

- **BR-001 [stated]** Bronze discount is 10%.
- **BR-002 [stated]** Silver discount is 15%.
- **BR-003 [stated]** Gold discount is 20%.
- **BR-004 [stated]** Displayed customer prices are ex VAT.
- **BR-005 [stated]** A customer sees pricing for their own assigned level, not another customer’s level.
- **BR-006 [decided]** Rows missing a required field, including list price, are rejected with a row-level reason and do not alter the catalogue.
- **BR-007 [decided]** Duplicate part numbers are processed in file order. The last valid occurrence wins, invalid duplicates do not overwrite a valid occurrence, and every duplicate is reported in the preview.
- **BR-008 [decided]** Zero stock displays “Out of stock”; positive stock displays “In stock”. Stock quantity is not shown to customers.
- **BR-009 [decided]** Valid rows are staged as a new catalogue snapshot. Invalid rows are excluded and reported. The new snapshot merges accepted changes into the previous catalogue; parts absent from the upload remain available.
- **BR-010 [decided]** A confirmed import becomes the current snapshot. The previous snapshot is retained and can be activated immediately through rollback.
- **BR-011 [decided]** Both roles authenticate with the seeded password hash through separate customer and staff login pages. Each page rejects the other role before session creation or rotation. Staff have no garage or price tier.
- **BR-012 [decided]** Customer price levels are preconfigured in seeded data and are read server-side for every search. Staff price-level editing is future work.
- **BR-013 [decided]** A preview with zero effective valid rows cannot be confirmed and must leave the active catalogue unchanged.
- **BR-014 [decided]** Display the signed-in customer's own membership tier beside logout and alongside their part prices; do not expose other customers' tiers or prices.

## 11. Invariants

- **INV-001** A customer has exactly one of Bronze, Silver or Gold.
- **INV-002** A customer cannot view another customer’s account or price entitlement.
- **INV-003** A displayed net price is no greater than list price and is calculated ex VAT from the current level.
- **INV-004** A catalogue Part has a non-empty part number, description and valid non-negative list price/stock after import.
- **INV-005** A failed/invalid row cannot crash the system or create an invalid effective Part.

## 12. State transitions

- **Upload:** received → validated → previewed → confirmed/cancelled; confirmed upload creates a new active snapshot while retaining the previous snapshot.
- **Rollback:** current snapshot active → previous snapshot active; no catalogue data is deleted.
- **Customer price level:** Each seeded customer has exactly one of Bronze, Silver or Gold. No price-level editing is included in the current implementation.
- **Stock:** positive quantity → in stock; zero quantity → out of stock. Negative stock is invalid unless explicitly approved.

## 13. Prioritized use-case catalog

- **UC-001 Import parts CSV** — Staff; safely refresh catalogue and learn about bad rows. REQ-001–003, BR-006–009. Priority P0. Depends on catalogue fixtures/validation.
- **UC-002 Authenticate trade customer** — Customer; access own catalogue view. REQ-004, INV-002. Priority P0. Depends on seeded accounts.
- **UC-003 Search and view entitled part** — Customer; find availability and own ex-VAT price. REQ-005–006, BR-001–005, INV-003–004. Priority P0. Depends on UC-002 and a valid catalogue.
- **UC-004 Verify critical behavior** — Developer; establish confidence through automated tests for import, access, seeded pricing, stock, snapshots, and rollback. REQ-008. Priority P0. Depends on UC-001–003.

- **UC-005 Authenticate seeded staff** — Staff access to import and recovery. REQ-009, BR-011, NFR-006.
- **UC-006 Use the responsive workspace and tier display** — Staff and garages. REQ-010, REQ-005–006, NFR-003/005.

## 14. Decisions and deferred questions

1. **Duplicate `BRK-1042` — decided:** last valid row wins, with a visible warning and row-level details.
2. **Bad upload — decided:** valid rows are merged into a new staged snapshot; invalid rows are excluded; the previous snapshot remains available for immediate rollback.
3. **Stock display — decided:** show only “In stock” or “Out of stock”; do not expose quantities.
4. **Authentication — decided:** UC-005 supersedes the earlier development staff context with a shared password login and role-checked session.
5. **Currency/rounding — decided:** standard two-decimal monetary display; no VAT calculation.
6. **Account administration — deferred:** no price-level editing, account editing, signup, password reset, or customer-management UI. Price levels are seeded only.

## 15. Requirement change history

- 2026-12-11 — Initial draft created from the provided Ballykeel Motor Factors practical-task brief. No prior approved specification exists.
- 2026-12-11 — Decisions recorded: valid-row merge with versioned snapshots and rollback, status-only stock display, two-decimal prices, seeded development identities, future staff login, and deferred account administration.
- 2026-12-11 — Decision added: previews with zero effective valid rows are rejected at confirmation.
- 2026-12-11 — Business specification approved by the developer for implementation.

- 2026-12-11 — UC-005 superseded the original staff-login deferral. UC-006 added the full-width staff workspace and tier-specific display.

## Code-scope decision

The approved scope includes shared seeded login, CSV validation and preview, versioned merge and rollback, own-tier two-decimal ex-VAT pricing, status-only stock, responsive role-specific screens and automated tests. Deployment, signup, reset and price-level editing remain outside scope.
