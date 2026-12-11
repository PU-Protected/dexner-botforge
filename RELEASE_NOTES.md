# Dexner BotForge — Release notes

Dexner BotForge is a Windows desktop app that makes and runs Discord bots.
It has a builder, a code editor, a runner with logs and stats, ready modules, tickets and a signed updater.

## v1.9.1 — 11. 12. 2026

- **Faster start** — the heavy admin module loads in the background, and pages build on first open. On our test computer the main window went from about 9 s to about 1–2 s.
- **Shorter login** — the language picker shows only on the first run, and auto-login waits 250 ms instead of 800 ms.
- **Clean drawing** — the window is drawn while hidden and then shown complete. The old fade made parts appear one by one.
- **Loading window** — a small "Loading…" window shows while the login and main windows draw.

## v1.9.0 — 10. 12. 2026

- **More commands in the bot wizard** — 65 in total. New: `nick`, `role`, `lock`, `unlock`, `servericon`, `membercount`, `uptime`, `invite`, `banner`, `say`, `channelinfo`, `roleinfo`, `timestamp`, `serverid`, `nowplaying`, `volume`, `gamble`, `choose`, `rate`, `welcome_off`.
- **Bot status and custom activity** — pick Online / Idle / Do not disturb / Invisible, an activity type (Playing, Watching, Listening, Competing) and your own status text. Saved in `.env`; the generated bot reads it at start.
- **Wizard** — step 1 scrolls, and step 3 shows the chosen status and activity.

## v1.8.0 — 9. 12. 2026

- **Delta updates** — only changed bytes are downloaded. The result is checked by SHA256.
- **Signed manifest** — `update-manifest.json` is signed with Ed25519 and always verified before and after the update.
- **Module library** — moderation, welcome and ticket modules for Python and JavaScript bots, with preview and snapshot.
- **Import and export a bot** — from a folder or ZIP; `.env` is never exported, secrets become `***`.
- **History and rollback** — snapshot diff, restore, and back to the previous `.exe`.
- **Cloud backup** — encrypted `.bfpack` in Firebase Storage, up to 50 MB.
- **Crash overview and quick replies** — 7-day summary, canned replies for tickets.
- **Bot card** — rare actions in the ⋯ More menu; buttons move below the name in a narrow window.

## v1.7.0 — 6. 12. 2026

- **AI crash advisor** — reads the end of the log, finds known causes and explains the next steps. It changes nothing in the project.
- **Notifications outside the app** — Windows toasts for crashes, disconnects and restarts; optional Discord webhook per event; 2-minute throttle per bot.
- **History chart and CSV export** — 30-day uptime chart, CSV with a UTF-8 BOM.
- **Token vault** — tokens from `.env` encrypted with DPAPI and injected at start; `.env` keeps `***`.
- **Fix and test from checks** — dependency install, `.env` creation, Discord portal, Node.js; quick test; `pip-audit` check.
- **Offline queue** — ticket replies that fail on a network error are queued and sent later.
- **Telemetry (opt-in, off by default)** — version, language, runtime, bot and crash counts only.

## v1.6.0

- **System settings** — UI size 100 / 125 / 150 %, tray icon, start with Windows, Cloud Functions address for admin operations.
- **Schedule and history** — start and stop window for each bot, run history with total uptime.
- **Report a problem** — creates a ticket with a diagnostics bundle.
- **AI Builder** — validates files, shows the diff and keeps a backup before writing; "Restore the last generation" reverts the project.
- `tools/sbom.py` generates a CycloneDX SBOM, stored as a CI artifact.

## v1.5.1

- **Appearance and themes** — six palettes with instant switching, used also on the login screen, update dialog and dialog windows.
- **New navigation** — accent bar, icon highlight, `Ctrl+1…8` badges, notification badges.
- **Data export** — one ZIP with profile, tickets and settings, secrets as `***`.
- **Cloud status and offline mode** — login check, Firestore rules check, "Continue offline".
- **Tickets** — attachments up to 5 MB and a poll interval (off / 1 / 5 / 15 / 30 min).
- **Account deletion** — removes the account and local app data; bot folders stay.
- **Fixes** — a theme switch keeps open dialogs and toasts; badges and scroll position are kept; callbacks from an old window are dropped.

## v1.5.0

- **Support tickets** — new page, statuses Open / Answered / Closed, stored in Firestore; works without the admin key.
- **Admin ticket view** — admins and OWNER can see all tickets and change their status.
- **Pre-start check** — token, intents, dependencies and runtime; "Start anyway" is still possible.
- **Security** — `.bfpack` backups encrypted with a password (AES-GCM, PBKDF2); diagnostics hide secrets; admins cannot ban or delete themselves, the OWNER or another admin; the AI token is encrypted with DPAPI.
- **Fixes** — background callbacks no longer touch closed windows.

## v1.3.0

- **Code editor** — file list and editor in the app, error checks for Python, JSON and JavaScript with line and column, safe auto-fix.
- **Watermark** — every generated file and bot reply carries "Made with Dexner BotForge · dexner.xyz".
- **First-run tutorial** — 5 steps in 7 languages.
- **Safer login** — email check, stronger password, lockout 30 s → 60 s → 5 min → 15 min, signed `session.json`.

## v1.2.1 — unfinished / testing

- **Admin panel** — users, ban / unban, delete account, password reset, add admins, owner and admin roles, live stats.
- **Bot Wizard** — name, prefix, language, command picker, export with `.env`, `requirements.txt`, `README.md`, `Dockerfile` and `start.bat`.
- **45+ commands** in 10 groups: basic, moderation, music, tickets, economy, leveling, giveaways, welcome, utility, fun.
- **Firebase Admin SDK** — Firestore for admins, Firebase Auth for users.

## v1.1

- **Runner** — start, stop, restart, live CPU / RAM / uptime, live log, remove a bot.
- **Console** — run commands in the app, quick buttons, coloured output.
- **Auto-updater** — checks GitHub, silent check at start, manual check, download with progress.
- **Safe close** — asks what to do with running bots.
- **Fixes** — crashes on window close, monitoring stability, small UI fixes.

## v1.0

- First release: cloud login (Firebase), 3 bot templates, live monitoring (CPU / RAM / disk), Builder with ZIP export, remember me.
