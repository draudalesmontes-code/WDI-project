Subject: Ballykeel Motor Factors — your catalogue demo and safeguards

Hi,

It was a pleasure speaking with you about Ballykeel Motor Factors. Your concerns helped shape the demo, and I wanted to explain how we have addressed each one.

**Could one garage see what I charge another?**

Each garage signs in to its own account. The server uses that account’s assigned Bronze, Silver or Gold level to calculate its price; the browser cannot choose another garage or discount. Automated tests check account isolation and attempts to override pricing information. Customers see their own ex-VAT price and stock status.

**What if someone uploads the wrong spreadsheet on a Friday evening?**

Only a signed-in staff account can upload a catalogue. The system checks the four required columns—part number, description, list price and stock—and reports invalid rows and duplicates in a preview. Nothing changes until staff confirm. Valid rows are merged into the catalogue, while rejected rows leave existing data untouched. An upload with no valid rows cannot be confirmed.

Every confirmed import retains the previous catalogue snapshot, which staff can restore through rollback. A correctly formatted spreadsheet can still contain the wrong business data, so reviewing the preview remains essential.

**Should I worry about software built with AI?**

AI assistance does not replace engineering review. The implementation was checked against the agreed business rules and verified with automated tests, real browser journeys, screenshots, performance measurements and security checks. The final host suite passes 117 tests, including browser journeys in Chromium, Firefox and WebKit. The verification report records the findings and remaining improvements so you can assess the evidence yourself.

This is a demonstration rather than a guarantee of production security. Before using real customer data, the next steps include production account provisioning, login rate limiting, backup procedures and deployment checks.

I have included the README, demonstration logins, sample CSV and verification report so you can try the workflows yourself.

Kind regards,
Diego
