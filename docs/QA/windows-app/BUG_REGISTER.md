# Bug register: Windows app

Found on 29 December 2026. "Fixed" means fixed in code and tested in a local copy, not yet in the installed app.

| ID | Issue | Severity | Root cause | Fix | Verification |
|---|---|---|---|---|---|
| BUG-01 | Reports opens the Dashboard | High | The app serves `/reports.html`, but the code looked only for `/reports` | Ignore `.html` when choosing the screen (`dashboard.js`) | Seen twice in the installed app. New test failed before, passes now |
| BUG-02 | Deals cannot be dragged between stages on Windows | High | Tauri replaces WebView2's drop handler unless told not to, as its own configuration reference states | `dragDropEnabled: false` (`tauri.conf.json`) | Found from the configuration, not seen: the live board is empty. Tests cover the setting and the page's own dragging. **Check on Windows with the next installer** |
| BUG-03 | Records show "Company: 1" instead of the company name | Medium | The page printed the database id | Show a link with the name, or "View company" if the server sends only an id (`entities.js`) | Seen locally. New tests |
| BUG-04 | The connection warning covers the search box and stays after the connection returns | Medium | Fixed at the top, and nothing ever hid it | Moved to the bottom; hides when the server answers (`desktop_navigation.js`, `api.js`, `desktop.css`) | Seen in the installed app. New test |
| BUG-05 | The first Tab press lands on an invisible Retry button | Medium | The hidden warning was only made transparent | Properly hidden (`desktop.css`) | Button found in the installed app's accessibility list. New test |
| BUG-06 | In a small window, table buttons and words break letter by letter | Medium | Cells could shrink without limit | Words stay whole; wide tables scroll and can be reached by keyboard (`app.css`, `ui.js`) | Seen locally at 900x640. New test |
| BUG-07 | Calendar has no weekday names, and every month starts in the first column | Medium | The weekday was ignored | Weekday headings and correct offset (`calendar.js`, `app.css`) | Seen in the installed app. New test |
| BUG-08 | Dashboard stays empty until all seven reports have loaded | Medium | The page waited for the slowest request | Each card appears as it loads (`dashboard.js`) | Seen in the installed app. New test |
| BUG-09 | "Set up sign-in" and "Edit user" buttons touch | Low | Missing button group | Added spacing (`workspace_users.js`) | Seen in the installed app. New test |
| BUG-10 | A stage with one deal says "1 opportunities" | Low | Fixed plural | Correct wording (`pipeline.js`) | Seen locally. Covered by the dragging test |
| BUG-11 | Every screen is blank except for "Loading CRM Pro…" until the server answers | Medium | Nothing was drawn before two server requests finished, one after the other | The menu and page frame are drawn at once, and the text is gone (`app.js`, `auth.js`, `app.css`, the page files) | Seen in the installed app and reported by Salman. Three new tests |

## Not in the app's screens
| ID | Issue | Severity | Status |
|---|---|---|---|
| ENV-01 | Notifications, search and audit log fail on the live server | High | Fixed in PR 7, **not live** |
| ENV-02 | Signed-in pages are slow | Medium | Likely cause fixed in PR 7, **not live** |
| DEP-01 | Vite 8.3.4, a build tool, has a critical advisory (GHSA-p4f5-76q4-ffq7). It affects a network-exposed development server, not the installed app | Medium | Updated to 8.3.8 |
| TEST-01 | The existing deals test failed 8 of 15 runs | Low | It read the deal before the save finished. It now waits, and passed 15 of 15 |

Backend and web defects are in the web audit's own register, `PHASE_06_DEFECT_REGISTER.md`.
