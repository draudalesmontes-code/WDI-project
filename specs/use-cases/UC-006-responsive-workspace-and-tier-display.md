# UC-006 — Use the full-width staff workspace and garage tier display

## 1. Status, objective and traceability

Presentation implemented and verified through browser journeys; current counts and screenshots are recorded in `reports/verification/index.html`. Staff need room to review imports and recover the catalogue. Garage customers need to identify the tier behind each quoted price. Traces to REQ-010, REQ-001–002, REQ-005–006 and NFR-003/005.

## 2. Actors, preconditions and triggers

Staff sign in through UC-005 and open the upload workspace. A Bronze, Silver or Gold garage signs in through UC-002 and searches the active catalogue. UC-001 supplies upload, preview and rollback state. UC-003 supplies entitled search results.

## 3. Main success flows

1. Staff land on the full-width upload workspace. They choose a local CSV through the native file picker and submit **Preview upload**.
2. The responsive preview exposes row counts, errors, duplicate warnings and permitted actions. Staff can confirm or cancel a preview. Recovery controls allow rollback when the active snapshot has a parent.
3. On the customer catalogue, a colored membership badge beside **Log out** names the signed-in garage’s tier.
4. Each matching part shows its own tier-labelled price to two decimal places, ex VAT, and stock status. For a list price of 100.00 the respective quotes are 90.00 Bronze, 85.00 Silver and 80.00 Gold.

## 4. Alternative and error flows

| Condition | Observable outcome |
|---|---|
| Narrow viewport | Staff can reach file selection, preview actions and recovery controls. Garage tier and logout remain visible and usable. |
| Invalid upload rows or duplicate keys | UC-001 row errors and duplicate warnings remain visible. A zero-effective-row preview cannot be confirmed. |
| Cancelled preview or rollback at root | Cancellation leaves the active catalogue intact. Root rollback reports that recovery is unavailable. |
| Empty search or no results | Membership badge remains visible. The page shows no result prices. |
| Client supplies another tier | The badge and quoted price continue to use the resolved garage entitlement. |

## 5. Postconditions and boundaries

Screen width and badge color affect presentation only. Tier names are readable as text. Customers receive their own price and stock status. Signup, reset and editing the assigned price level are outside scope.

## 6. Responsibilities, persistence and dependencies

Jinja staff templates and CSS own the workspace and responsive layout. Customer templates render the backend’s membership label, formatted price and stock status. Import, confirm, cancel and rollback use UC-001’s existing transactions and CSRF checks. Rendering a badge or resizing the page requires no persistence operation.

## 7. Execution sequence

```text
Staff session → upload workspace → native file selection → preview → confirm or cancel
Staff session → recovery control → UC-001 rollback → updated status
Garage session → stored tier → catalogue search and price calculation → tier badge and own price
```

## 8. Acceptance criteria and test matrix

| Criterion | Acceptance check | Verification layer |
|---|---|---|
| UC-006-AC-01 | At desktop width the staff workspace uses available width. On mobile a staff member can choose a file and preview it. | Browser, desktop and mobile |
| UC-006-AC-02 | Row feedback, confirm/cancel and recovery remain usable at both widths. | Browser and UC-001 web flows |
| UC-006-AC-03 | Each seeded garage sees its named and colored Bronze, Silver or Gold badge beside logout. | Browser with independent garage sessions |
| UC-006-AC-04 | The same part shows each garage only its own tier-labelled, two-decimal ex-VAT price and stock status. | Domain, Flask and browser |
| UC-006-AC-05 | Empty results preserve the membership indication. Text identifies the tier independently of color. | Browser |

## 9. Implementation, risks and handoff

The staff layout, upload and preview templates, customer catalogue templates and compiled styles implement the presentation. Review desktop width and mobile overflow, badge placement, tier text and price consistency using the same sample part in three independent sessions. Main owns browser verification and the evidence report.
