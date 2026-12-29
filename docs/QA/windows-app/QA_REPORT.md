# QA report: B2B CRM Windows app

29 December 2026. Tested build: installer from commit 855adcc (PR 5), confirmed by behaviour: User Management works and Subscription is hidden, which no earlier build did.

## Result
The installed app starts, signs in and opens every screen on the live server. Notifications, search and the audit log still fail there, because the server fix (PR 7) is not live. Eleven defects were found in the app and fixed in code. The fixes are **not in the installed app** until a new installer is built and installed. Nothing has been deployed.

**Status: usable for viewing. Not ready for wider release** until the server update is live and the new build has been retested on Windows.

## Environment
| Item | Finding |
|---|---|
| Installed app | Tauri 2 / WebView2 on THINKPADX13, version 1.0.0, uses https://b2-b-crm.vercel.app/api/v1 |
| Live server and database | Readiness check returned 200 in 0.9 s. Live code is hotfix 22fc222 according to project records, a single-company version |
| PR 7 in the installed app | No. PR 7 is server code. It is merged into PR 4's branch, PR 4 is open, and the live server still redirects /notifications, /search and /audit-logs (307) |
| Live data | 0 leads, contacts, companies, deals and tasks; 2 accounts (1 administrator, 1 sales representative with no linked sign-in) |
| App logs and console | Not readable in the installed app: its developer tools are off. Console and network errors were checked in the local copy instead |
| Local copy | Desktop build of the same source, in Chromium, with PR 4 + PR 7's backend on PostgreSQL 16 and throwaway accounts for all four roles |

## How it was tested
- **Installed app:** view, search and filter only, as administrator. No live record was created, changed, exported or deleted.
- **Local copy:** everything that writes data.
- **Other thread:** results marked † come from "Audit, test and fix the CRM", which tested the web version and backend.

## Modules
| Module | Installed app (live) | Local copy |
|---|---|---|
| Sign-in, sign-out, wrong password | Signed in; session survived closing and reopening the app | Pass |
| Dashboard, Analytics, Team | Pass, but slow (see Performance) | Pass |
| Reports | **Fail:** opened the Dashboard | Pass after fix |
| Leads, Contacts, Companies | Lists open (data was empty). Leads filter and Add Lead form also tried | Create, edit, delete, search, sort, paging, validation, export: pass |
| Deals | Opens | Create, edit, stage change: pass. Dragging on Windows: see BUG-02 |
| Tasks, activities, calendar | Open | Pass; calendar fixed |
| Notifications, search | **Fail:** server fix not live | Pass |
| Audit log | **Fail:** shown as unavailable | Pass |
| User Management | Lists accounts; Invite and Edit forms open and cancel | Create, edit, role change, deactivate, duplicate and invalid input: pass |
| Automations, Settings | Open | Pass |
| CSV import | Not opened | File selection and column mapping work. The final import passes in the browser suite |
| Attachments | Not tested | Blocked: needs file storage |

## Roles (local copy)
Permissions come from the server. Direct requests that a role may not make were refused (403), and a request to change one's own role was ignored.

| Role | Users | Change workspace | Create company | Delete company | Audit log |
|---|---|---|---|---|---|
| Administrator | Yes | Yes | Yes | Yes | Yes |
| Sales Manager | No | No | Yes | Yes | Read only, through the API |
| Sales Representative | No | No | Yes | No | No |
| Viewer | No | No | No | No | No |

Viewers and representatives can open the Team page by its address, although it is not in their menu. A representative sees only their own figures; a viewer sees everyone's. Please confirm that viewers should.

## PR 7
| Check | Result |
|---|---|
| Notifications, search and audit log load without a redirect | Pass locally |
| 8 requests at once, simulated 0.3 s identity check | 2.7 s before, 0.6 s after |
| The same with an expiring token | 2.5 s before, 0.7 s after, one refresh |
| Backend tests with PR 7 | 150 of 150 pass |
| The same checks on the live server | **Blocked** until PR 4 is deployed |

## Performance and reliability
- Installed app, live server: lists showed within 8 to 9 s. Dashboard and User Management took more than 12 s and 6 s. After a restart, the app was still on its loading screen at 10 s. These are upper or lower bounds from screenshots, not exact timings.
- Losing the connection shows a clear message, and a failed save keeps what was typed (local copy).
- Expired session returns to sign-in with a message (local copy).
- No sideways overflow on 10 screens at 900x640, 1100x700, 1366x868 and 1920x1080 (local copy).
- † Lists meet a 500 ms target with 5,000 of each record; the deals board does not. A lost database now gives an error after 10 s.

## Automated tests
| Suite | Found | Passed | Failed | Skipped |
|---|---|---|---|---|
| Backend, PR 4 + PR 7 | 150 | 150 | 0 | 0 |
| Desktop app (17 new) | 30 | 30 | 0 | 0 |
| Browser suite, desktop and phone Chromium | 120 | 118 | 0 | 2, both limited to desktop Chromium |

Firefox and WebKit were not run here because those browsers are not installed. † The web version passed in Firefox and WebKit.

## Remaining issues
1. Notifications, search, the audit log and slow pages need PR 4 on the live server.
2. The web audit's 17 fixes are on a different version of the code. Its interface fixes do not reach the Windows app until they are merged there. Both sides changed the calendar, tables and deals board, so that merge needs care.
3. The installer is unsigned, so Windows may warn about an unknown publisher.

## Not supported by the app
- Search and filters in User Management.
- Stakeholder types such as Decision Maker or Champion. Contacts have a free-text job title and link to a company, and deals link to one contact. Contacts are not login accounts.
- Dark mode. Only a light theme exists.

## Blocked or not tested
| Test | Why |
|---|---|
| Other three roles in the installed app | No live accounts with passwords |
| Creating, editing, deleting, exporting in the installed app | It uses live data |
| Deal dragging and the other fixes on Windows | Needs a new installer |
| Invitations, password reset, uploads | Need live email and storage |
| Network loss, resizing, display scaling, keyboard use in the installed app | Would take over the PC; checked in the local copy, except scaling |
| 8-hour session expiry | Simulated by removing the session, not by waiting |
