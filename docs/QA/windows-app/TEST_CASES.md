# Test cases: Windows app

**I** = installed app on the live server. **L** = local copy with test data. Automated tests are in `tests/desktop`.

| ID | Test | Where | Actual result | Status |
|---|---|---|---|---|
| ENV-1 | App starts and reaches the server | I | Opens and loads live data | Pass |
| AUTH-1 | Valid sign-in | I, L | Salman signed in as administrator; all four roles locally | Pass |
| AUTH-2 | Wrong password | L | "Incorrect email or password" | Pass |
| AUTH-3 | Sign out, then open a protected page | L | Returns to sign-in | Pass |
| AUTH-4 | Close and reopen the app | I | Still signed in | Pass |
| AUTH-5 | Session missing or expired | L | Sign-in page with "Your session expired" | Pass |
| AUTH-6 | Session cookie | L | Hidden from scripts. Ends with the app unless "Remember me" is ticked | Pass |
| ROLE-1 | Menu and buttons for each role | L | Match the role | Pass |
| ROLE-2 | Open User Management or Automations directly without permission | L | Access message, no data | Pass |
| ROLE-3 | Send forbidden requests directly | L | 403 from the server | Pass |
| ROLE-4 | Try to give yourself another role | L | Role unchanged | Pass |
| USER-1 | List accounts | I, L | Listed | Pass |
| USER-2 | Open and cancel Invite and Edit | I | Work, nothing sent | Pass |
| USER-3 | Create an account, reload | L | Still there | Pass |
| USER-4 | Duplicate email, different capitals | L | "An account with this email already exists" | Pass |
| USER-5 | Invalid email, short password | L | Refused with a message | Pass |
| USER-6 | Change role and deactivate, reload | L | Saved | Pass |
| USER-7 | Administrator deactivates themselves | L | Refused | Pass |
| USER-8 | Search and filter accounts | I | No such feature | Not supported |
| REC-1 | Required fields: companies, contacts, leads, tasks | L | Empty forms refused | Pass |
| REC-2 | Create, edit, reload: same four, and deals | L | Saved (deal edits checked by the browser suite) | Pass |
| REC-3 | Search with and without a match | L | Correct | Pass |
| REC-4 | Sort, page, filter by status | L | Correct with 25 companies | Pass |
| REC-5 | Delete disposable records | L | Deleted. A lead with linked records is refused with a clear message | Pass |
| REC-6 | Export CSV | L | File downloads | Pass |
| REC-7 | Negative amount | L | Refused | Pass |
| REC-8 | Script inside a company name | L | Shown as text, not run | Pass |
| REC-9 | Record details show names | L | Showed ids | Fail, fixed (BUG-03) |
| DEAL-1 | Change stage by editing | L | Saved | Pass |
| DEAL-2 | Drag to another stage | L | Works in Chromium | Pass |
| DEAL-3 | Drag on Windows | I | No deals to drag | Blocked (BUG-02) |
| LEAD-1 | Convert a lead | L | Converted, deal created | Pass |
| TASK-1 | Complete and reopen | L | Saved | Pass |
| AUTO-1 | Create, edit, delete an automation | L | Works | Pass |
| CAL-1 | Dates line up with weekdays | I | No weekdays | Fail, fixed (BUG-07) |
| REP-1 | Open Reports | I | Opened Dashboard | Fail, fixed (BUG-01) |
| REP-2 | End date before start date | L | Refused with a message | Pass |
| SET-1 | Save timezone; enter an invalid one | L | Saved; refused | Pass |
| PR7-1 | Notifications, search, audit log | I | Fail: server fix not live | Blocked until deployment |
| PR7-2 | The same | L | Load without redirects | Pass |
| PR7-3 | Requests at once, token refresh | L | 2.7 s to 0.6 s; one refresh | Pass |
| NET-1 | Lose and regain the connection | L | Message shown; warning stayed after recovery | Fail, fixed (BUG-04) |
| NET-2 | Save fails | L | Typed text kept, message shown | Pass |
| UI-1 | Four window sizes, 10 screens | L | No overflow; tables broke letter by letter at 900x640 | Fail, fixed (BUG-06) |
| UI-2 | Tab key from the top of the page | L | Landed on an invisible button | Fail, fixed (BUG-05) |
| UI-3 | Open a screen while the server is slow | I | Blank with "Loading CRM Pro…" | Fail, fixed (BUG-11) |
| FILE-1 | Attachments | L | Storage not configured | Blocked |
