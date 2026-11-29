# Dexner BotForge

**Build, run and babysit Discord bots from one window on Windows.**

[![Latest release](https://img.shields.io/github/v/release/PU-Protected/dexner-botforge)](https://github.com/PU-Protected/dexner-botforge/releases/latest)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4)](#requirements)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Dexner BotForge is a desktop app for people who actually *run* Discord bots.
It generates a project from a template (or with an AI assistant), lets you edit
the code inside the app, starts and stops the bot, watches it, and restarts it
when it crashes or drops off Discord — all without a terminal.

No account is required to build and run bots locally. Cloud sign-in is optional
and only unlocks support tickets and the admin panel.


## Download

Grab `DexnerBotForge.exe` from the [latest release](https://github.com/PU-Protected/dexner-botforge/releases/latest).

The build is not code-signed, so Windows SmartScreen may warn you the first
time: **More info → Run anyway**. Every release lists the SHA256 of the
executable — you can verify the file before running it:

powershell
Get-FileHash .\DexnerBotForge.exe -Algorithm SHA256


# Requirements

OS	Windows 10 / 11 (64-bit)
Python bots	Python 3.10+ installed and on PATH
JavaScript bots	Node.js 18+ — the app can install a portable Node.js runtime for you
Disk	~50 MB for the app, plus your bot projects

What it does
Build
Templates — start from a working Python (discord.py) or JavaScript (discord.js) project, or point BotForge at a folder you already have.
AI Builder — describe the bot in chat and it writes the project files (bring your own OpenAI-compatible API key; it stays on your machine).
Code page — edit bot.py, index.js, cogs and .env without leaving the app. Syntax errors are caught before you run anything (Python compile(), JSON parser, node --check), and safe formatting fixes are one click away.
45 ready-made commands — slash and prefix commands you can drop into a project instead of writing boilerplate.
Run
Start, stop, restart and remove bots, individually or all at once.
One-click dependency install (requirements.txt / package.json).
Built-in console for quick commands, plus a per-bot log with export.
Watch
Watchdog — notices a crash or a Discord disconnect and restarts the bot with backoff, with a cooldown so it never restart-loops. The last crash (time, reason, log tail) is kept for you.
Resource limits per bot — CPU, RAM and project size, each with warn or stop action.
Monitor — live CPU, RAM, disk I/O, thread count and uptime, per bot.
Recover
Encrypted backups — .bfpack archives with every bot's code, .env and limits, protected by AES-GCM with a password (PBKDF2). Without the password the archive cannot be opened.
Diagnostics bundle — one click produces a zip of versions, logs and settings where tokens, passwords, API keys and Bearer headers are replaced with ***, ready to attach to a bug report.
Preflight check — token, intents, dependencies and runtime are validated before a bot starts, with an explicit Start anyway escape hatch.
Support
Built-in tickets with categories (bug, account, payment, hosting, feature, other), statuses and sorting. Admin and owner accounts see every ticket, category counters and can answer or close them.
Cloud (optional)
Sign in with Firebase Auth to sync your support tickets and unlock the admin panel. Local bot management works fully offline and without an account.
Languages
The interface is available in Slovenčina, English, Deutsch, Polski, Română, Русский and Čeština — switch it in Settings without restarting.

Security and privacy
Local secrets (AI token, admin key) are encrypted with Windows DPAPI, so they can only be decrypted by your Windows account on that machine.
Logs, exports and the diagnostics bundle redact Discord tokens, OpenAI keys, Firebase keys and Bearer headers.
Your bot tokens are never sent anywhere by BotForge. Bots run as local processes on your machine.
An admin role in the desktop app is a UI convenience only. Real authorization for shared data lives in the Firestore security rules, not in the client.
Troubleshooting
The app starts but a bot immediately fails. Inside a frozen .exe, sys.executable is BotForge itself, so BotForge looks up the real Python in PATH. If your Python is a Windows Store alias, point it explicitly:

bat
Copy
set BOTFORGE_PYTHON=C:\Python311\python.exe
“Node.js not found”. Install it from Settings → Install / update Node.js LTS (portable runtime, no admin rights needed), or set BOTFORGE_NODE.

SmartScreen / antivirus warning. Expected for an unsigned executable. Check the SHA256 from the release notes and allow the file if it matches.

License
MIT — see LICENSE.
