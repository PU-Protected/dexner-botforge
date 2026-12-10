# Dexner BotForge

Desktop app for Windows that makes and runs Discord bots.
It writes bot code, starts and stops the bot, shows logs and stats, and keeps itself up to date.
Login and admin features use Firebase Auth and Firestore.

## What the app does

- **Templates and Builder** — start from a template or let the AI Builder write the bot code, with a preview, a diff and a backup first.
- **Code editor** — file list and editor in the app, error checks for Python, JSON and JavaScript, safe auto-fix.
- **Runner** — start, stop, restart, live log, CPU / RAM / uptime, watchdog, scheduled start and stop.
- **Modules** — ready-made moderation, welcome and ticket code for Python and JavaScript bots.
- **Import and export** — import a bot from a folder or ZIP; export a ZIP that never contains `.env`.
- **History** — snapshots with diff and restore, plus rollback of the previous `.exe`.
- **Support** — tickets with attachments, quick replies, crash overview, diagnostics without secrets.
- **Cloud** — encrypted backup to Firebase Storage, data export.
- **Updates** — full `.exe` or a small delta patch, checked against a signed manifest.

## Download

1. Open [Releases](https://github.com/PU-Protected/dexner-botforge/releases) and download `DexnerBotForge.exe`.
2. Run it. Windows asks for admin rights (needed to start bots).
3. Sign in or create an account.

The app keeps its data in `%APPDATA%\DexnerBotForge`.

## Requirements

- Windows 10 / 11 (64-bit)
- Python 3.10+ only when you run from source (tested on 3.14)
- Node.js 18+ only for JavaScript bots

If the `.exe` cannot start a bot (for example the Windows Store alias of Python), set `BOTFORGE_PYTHON` to `python.exe`:

```bat
set BOTFORGE_PYTHON=C:\Python311\python.exe
```

## Run from source

```bat
python -m pip install -r requirements.txt
python botforge.py
```

## Build

```bat
build.bat
```

The build uses `DexnerBotForge.spec` and writes `dist\DexnerBotForge.exe`.
If the build fails on a missing module, add it to `hiddenimports` in the spec.

## Firebase

- **Web API key** — not in this repo. Put it in the `FIREBASE_WEB_API_KEY` environment variable or in a local `firebase_key.py` (ignored by git). The release build takes it from a GitHub secret.
- **Admin key** — `firebase_admin_key.json` is not part of the `.exe`. Keep it in `%APPDATA%\DexnerBotForge\`. Without it the admin panel and admin operations are not available.
- **Server side (optional)** — `cloud/` holds `firestore.rules`, `storage.rules` and Cloud Functions. See `cloud/README.md`.

```bash
firebase deploy --only firestore:rules
firebase deploy --only storage
```

## Where the data is

| File | Location |
|---|---|
| Login session | `%APPDATA%\DexnerBotForge\session.json` |
| Bot list | `%APPDATA%\DexnerBotForge\bots.json` |
| Bot logs | `%APPDATA%\DexnerBotForge\logs\<bot>.log` |
| Settings (AI token encrypted with DPAPI) | `%APPDATA%\DexnerBotForge\settings.json` |
| Crash log | `%APPDATA%\DexnerBotForge\crash.log` |
| Update log | `%APPDATA%\DexnerBotForge\update.log` |
| Admin key | `%APPDATA%\DexnerBotForge\firebase_admin_key.json` |

Portable mode: set `BOTFORGE_PORTABLE=1` or put `portable.flag` next to the `.exe` to keep data in a `data` folder there.

## Settings

| Key in `settings.json` | Meaning |
|---|---|
| `update_channel` | `stable` (default) or `beta` |
| `ai_models` | comma separated model allowlist for the AI Builder (empty = all) |
| `ai_max_tokens` | AI answer limit (default 2048, max 16384) |
| `check_password_breach` | check new passwords against HIBP |
| `ui_theme` | `cyan` (default), `midnight`, `light`, `crimson`, `emerald`, `violet` |
| `delta_updates` | `true` (default) downloads only the changed bytes |
| `require_signed_update` | `true` (default) accepts only a signed manifest |

## Updates

- Each release has the `.exe`, `update-manifest.json` and a delta patch `patch-<old>-to-<new>.bfd`.
- The manifest holds version, size and SHA256, signed with Ed25519. The app has only the public key and always verifies the signature.
- The patch is used only when the old `.exe` matches by version and SHA256. Otherwise the app downloads the full `.exe`.

Signing key setup (once):

```bat
python update_manifest.py keygen
```

Put the private key into the GitHub secret `UPDATE_SIGNING_KEY`, and the public key into `PUBLIC_KEYS` in `update_manifest.py`.

## Security

- The admin role is checked in the UI only. For real protection, move admin operations to Cloud Functions in `cloud/`, where the ID token and the role are checked on the server.
- `cloud/firestore.rules` allow a ticket to be read only by its author and by an admin or OWNER, and close the catch-all rule.
- The AI token is encrypted with DPAPI. Sessions are signed and the refresh token is encrypted.
- Logs and diagnostics replace tokens, passwords, API keys and `Bearer` headers with `***`.
- Only one app instance runs at a time.
- The `.exe` is not signed with a code-signing certificate, so Windows SmartScreen may warn.

## Tests

```bat
python -m unittest discover -s tests -v
python check_i18n.py
```

CI (`.github/workflows/ci.yml`) runs a compile check, the i18n guard, the unit tests, bandit, pip-audit, an SBOM and gitleaks on every push and pull request.
A tag `v*` starts `.github/workflows/release.yml`: build, SHA256, delta patch, signed manifest, release with notes and image.

## License

See [LICENSE](LICENSE).
