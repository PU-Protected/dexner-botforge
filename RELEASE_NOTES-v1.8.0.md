# Dexner BotForge v1.8.0

Date: December 9, 2026 · Windows x64 · portable `.exe`, no installation

## New

### Delta updates
- An update downloads only the changed bytes (`delta.py`, `.bfd` format), so the patch is small: a 1 MB change in the `.exe` gives a 1 093 219 B patch.
- No new dependency: blocks come from a Gear hash, and an unchanged part is stored as "copy from the old file".
- SHA256 of the result is checked after the patch. On a mismatch the update is cancelled.

### Signed manifest
- `update-manifest.json` holds the version, size and SHA256 of the `.exe`, signed with Ed25519 (`update_manifest.py`).
- The updater **always** verifies the signature; the `require_signed_update` switch cannot turn it off. An invalid signature means no update.

### Module library
- `bot_modules.py` offers ready modules: moderation, welcome, tickets and more — for Python and JavaScript bots.
- Nothing is written without a preview: you see the diff first, then the write goes through `project_write` (validation, snapshot, rollback).

### Import and export a bot
- **Import** accepts a ZIP or a folder, finds the main file and `.env.example`, and adds the bot to the Runner.
- **Export** (`bot_export.py`) makes a ZIP that can be imported right away. `.env` is never exported and found secrets become `***`.

### History and rollback
- Project snapshots can be compared (`snapshot_diff`) and restored (`restore_snapshot`) in the History window.
- `rollback.py` brings back the previous `.exe` (`DexnerBotForge.exe.bak`) if a new version does not start.

### Cloud backup
- `.bfpack` uploads to Firebase Storage under `backups/<uid>/`; other folders are denied by `cloud/storage.rules`.
- Without a sign-in nothing is uploaded. The backup limit is 50 MB.

### Crash overview and quick replies
- A 7-day crash overview from the existing history: number of crashes, most common cause and last crash.
- Quick replies (max 20) insert text into a ticket with one click.

### Bot card
- Rare actions moved to the **⋯ More** menu; common actions stay as buttons.
- The card header is responsive: in a narrow window (1000×660) the buttons move below the name, so they never shrink and the bot name stays complete.

## Limitations

- Cloud backup must be checked after the rules are deployed: `firebase deploy --only storage`.
- Rollback is checked only in the built `.exe` after a real update.
- JS modules were not run — Node.js is not installed.
- The `.exe` is not signed with a certificate.
