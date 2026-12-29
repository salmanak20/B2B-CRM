# Fix summary: Windows app

Base: `feature/windows-desktop-app` at 855adcc. Salman approved the push on 29 December 2026. Nothing is merged or deployed.

## Commits
Branch: `claude/project-thread-nq6v1p`, pull request into `feature/windows-desktop-app`. That does not touch `main` or the live site. Merging it builds a new installer.

| Commit | Files (in `stitch_crm_pro_enterprise_suite`) |
|---|---|
| 1. Fix ten Windows app defects | `js/dashboard.js`, `entities.js`, `desktop_navigation.js`, `api.js`, `calendar.js`, `pipeline.js`, `workspace_users.js`, `ui.js`; `css/app.css`, `desktop.css`; `src-tauri/tauri.conf.json` |
| 2. Add tests and fix an unreliable one | `tests/desktop/app-screens.spec.js` (new), `tests/fixtures/production-api.js` (moved out of the sign-in test), `tests/desktop/production-sign-in.spec.js`, `tests/deals/deals.spec.js` |
| 3. Update Vite to 8.3.8 | `package.json`, `package-lock.json` |
| 4. Remove the "Loading CRM Pro" screen | `js/app.js`, `auth.js`, `workspace_switcher.js`; `css/app.css`; 17 page files; `tests/desktop/app-screens.spec.js` |

The four reports are in `docs/QA/windows-app`.

## What changes in the app
- Reports opens Reports.
- Deals should be draggable on Windows. This needs a check with the new installer.
- Records show company and contact names, with links.
- The connection warning no longer blocks search, and goes away by itself.
- Tables stay readable in small windows, and the calendar has weekdays.
- Dashboard cards appear as each one loads.
- The menu shows at once instead of a blank "Loading CRM Pro…" screen. The data still takes as long as the server needs.

No API, database or permission behaviour changed.

## Evidence
- Of the first 13 new tests, 10 failed on the old code. The dragging test failed there on the "1 opportunities" wording (BUG-10), not on dragging. All 14 pass now. Three more tests cover the loading screen.
- After the last change: 30 of 30 desktop tests, 118 browser tests passed and 2 skipped by design.
- Desktop build check passed. `npm audit` reports 0 vulnerabilities.

## After merging
1. Install the new build and check: Reports, dragging a deal, calendar, small window.
2. After PR 4 is live, check notifications, search, audit log and speed.
