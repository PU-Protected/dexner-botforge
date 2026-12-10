# Admin operations on the server (optional, but recommended)

The desktop app has an admin panel that runs on a **local** Firebase Admin key.
Anyone who gets `firebase_admin_key.json`, or edits the `.exe`, has full control over Firebase Auth and Firestore.
This folder fixes that: Cloud Functions change roles and users, and check the caller's ID token and role first.

## What is here

| File | Meaning |
|---|---|
| `firestore.rules` | a ticket is visible only to its author and an admin; `admins` allows reading your own document; the author may delete own tickets, messages and admin document (account deletion); the catch-all rule is closed |
| `storage.rules` | ticket attachments in `tickets/<id>/<file>` can be read and uploaded only by a signed-in user; all other paths are closed |
| `functions/index.js` | `whoAmI`, `listUsers`, `listAdmins`, `addAdmin`, `removeAdmin`, `setUserDisabled`, `deleteUser`, `sendResetEmail`, `getAuditLog`, `submitTelemetry`, `getTelemetrySummary` (+ writes to `admin_audit`) |
| `functions/package.json` | dependencies and Node 20 |

## Deploy

```bash
npm install -g firebase-tools
firebase login
firebase use <your-project-id>
cd cloud/functions && npm install
cd ../.. && firebase deploy --only functions,firestore:rules,storage
```

`sendResetEmail` sends the password reset through the Identity Toolkit REST API, so the server needs the project's **web API key** (`FIREBASE_WEB_API_KEY`).
Set it before the deploy, for example in `cloud/functions/.env` (this file is not committed):

```
FIREBASE_WEB_API_KEY=<web API key from the Firebase console>
```

Then call the functions from the app with a Firebase ID token (REST):

```
POST https://europe-west1-<project>.cloudfunctions.net/addAdmin
Authorization: Bearer <idToken>
{"data": {"email": "someone@example.com", "role": "admin"}}
```

The client sends `Authorization: Bearer <idToken>`; the server checks the role itself and returns `permission-denied` when the caller is not an admin or owner.

## Telemetry

Optional anonymous telemetry (**off by default** in the app) is stored in the collection `telemetry/{install}`, and the daily attempt count in `telemetry_daily`.
`submitTelemetry` requires a sign-in and accepts only known fields (version, language, runtime, bot and crash counts); never an email, bot names or logs.
`getTelemetrySummary` is for OWNER only and returns a summary of the last 500 installations.

## Order of the switch

1. Deploy the Functions first and **check that the app can read the `admins` documents**.
2. Then deploy `firestore.rules`; otherwise the app loses access to the data.
3. After the check, remove `firebase_admin_key.json` from user computers. The admin panel then works only through the Functions.

Until then: the admin panel is protected in the UI only, and the admin key must be treated as a secret (never give it to users).
