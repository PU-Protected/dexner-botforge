# Dexner BotForge v1.9.1

Date: December 11, 2026 · Windows x64 · portable `.exe`, no installation

## Faster start

- **Admin module loads in the background.** The Firebase Admin SDK is heavy. It no longer delays the first window.
- **Pages build when you open them.** At start the app builds only the Templates page. Builder, Runner, Console, Monitor, Tickets and Settings build on the first click.
- **Bot list fills in Runner.** The app does not build bot cards at start.
- **Login is shorter.** The language picker shows only on the first run. Auto-login waits 250 ms instead of 800 ms.

On our test computer the main window went from about 9 s to about 1–2 s.
The first open of Settings still needs about 3 s, then it stays ready.

## Clean drawing

- **The window is drawn before it is shown.** The old fade made Windows redraw every widget on each step, so parts appeared one by one. Now the window appears complete in one piece.
- **Small loading window.** A small "Loading…" window shows while the login window and the main window draw. It closes when the window is ready.

## Limitations

- The `.exe` is not signed with a certificate.
- Node.js is not installed on the build machine, so the JavaScript bot output was not started against Discord.
