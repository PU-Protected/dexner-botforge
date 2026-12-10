# Dexner BotForge v1.9.0

Date: December 10, 2026 · Windows x64 · portable `.exe`, no installation

## New

### More commands in the bot wizard
The wizard now offers 65 commands in 10 groups. The 20 new ones:

- **Moderation** — `nick`, `role`, `lock`, `unlock`
- **Basics** — `servericon`, `membercount`, `uptime`, `invite`, `banner`
- **Utility** — `say`, `channelinfo`, `roleinfo`, `timestamp`, `serverid`
- **Music** — `nowplaying`, `volume`
- **Economy** — `gamble`
- **Fun** — `choose`, `rate`
- **Welcomer** — `welcome_off`

Each command has a Python cog and a JavaScript version. Reply text is translated into all 7 bot languages.

### Bot status and custom activity
Step 1 of the wizard has three new fields:

- **Bot status** — Online, Idle, Do not disturb or Invisible.
- **Bot activity** — Playing, Watching, Listening or Competing.
- **Status text** — your own text, for example `!help`.

The values go to `.env` as `STATUS`, `ACTIVITY_TYPE` and `ACTIVITY_TEXT`. The generated bot reads them at start. An empty text falls back to `<prefix>help`.

### Small changes
- Step 1 of the wizard scrolls, so all fields fit on a small screen.
- Step 3 shows the chosen status and activity in the summary.

## Limitations

- Node.js is not installed on the build machine, so the JavaScript commands were not started against Discord.
- The `.exe` is not signed with a certificate.
