# Delivery note

I built a trade-parts catalogue using Python/Flask, Jinja, Tailwind/daisyUI and SQLite. Seeded staff and garage accounts share a session-based login system. Garages search by part-number or description prefix and see their own Bronze, Silver or Gold price, rounded to two decimals and labelled ex VAT, with stock status rather than quantity.

Staff can preview CSV uploads, inspect rejected rows and duplicate warnings, and confirm valid changes. The last valid duplicate wins; omitted parts remain available. Confirmed imports retain the previous snapshot for rollback, and previews with no valid rows cannot be confirmed. The interface includes a full-width staff workspace and tier-colored membership and price labels. Docker launch instructions, test logins and a sample CSV are included in the README.

Verification includes 117 passing host tests, Chromium/Firefox/WebKit screenshots, 96 passing Linux ARM64 container tests, a Docker browser/restart check and recorded security findings. Eight concurrent clients completed 800 reads without detected account isolation errors. These are bounded checks, not a full penetration test or production capacity assessment. No public deployment was created.

With more time, I would add a before-and-after upload comparison, login rate limiting, an audit trail, faster duplicate-warning lookup, and broader browser/accessibility coverage. Multiple-worker migration safety also needs work before enabling additional workers.

One AI mistake was adding acceptance criteria for staff to edit customer price levels, although levels were agreed to be preconfigured. I caught this during use-case review and removed that behavior from scope.

Three prompts that mattered:

- “Avoid anything that changes a business plan bring back to me to discuss.”
- “do that recommendation if no rows just reject”
- “follow same pattern as customer”
