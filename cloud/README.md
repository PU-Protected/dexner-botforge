# Admin operácie na serveri (voliteľné, ale odporúčané)

Desktop appka má admin panel, ktorý dnes beží na **lokálnom** Firebase Admin
kľúči. Kto získa `firebase_admin_key.json` alebo upraví `.exe`, má plnú
kontrolu nad Firebase Auth aj Firestore. Tento priečinok to rieši správne:
roly a používateľov mení Cloud Function, ktorá si sama overí ID token a rolu
volajúceho.

## Čo tu je

| Súbor | Význam |
|---|---|
| `firestore.rules` | tickety vidí len autor a admin, `admins` je len na čítanie vlastného dokumentu, autor smie zmazať vlastné tickety, správy a admin dokument (mazanie účtu v appke), catch-all zatvorený |
| `storage.rules` | prílohy ticketov v `tickets/<id>/<súbor>` môže čítať a nahrávať len prihlásený používateľ, ostatné cesty zatvorené |
| `functions/index.js` | `whoAmI`, `listUsers`, `listAdmins`, `addAdmin`, `removeAdmin`, `setUserDisabled`, `deleteUser`, `sendResetEmail`, `getAuditLog`, `submitTelemetry`, `getTelemetrySummary` (+ zápis do `admin_audit`) |
| `functions/package.json` | závislosti a Node 20 |

## Nasadenie

```bash
npm install -g firebase-tools
firebase login
firebase use <tvoje-project-id>
cd cloud/functions && npm install
cd ../.. && firebase deploy --only functions,firestore:rules,storage
```

`sendResetEmail` posiela reset hesla cez Identity Toolkit REST, takže server
potrebuje **web API kľúč** projektu (`FIREBASE_WEB_API_KEY`). Nastav ho pred
nasadením — napríklad do `cloud/functions/.env` (súbor sa necommituje):

```
FIREBASE_WEB_API_KEY=<web API kľúč z Firebase konzoly>
```

Potom v appke volaj funkcie cez Firebase ID token (REST):

```
POST https://europe-west1-<project>.cloudfunctions.net/addAdmin
Authorization: Bearer <idToken>
{"data": {"email": "kto@example.com", "role": "admin"}}
```

Klient posiela `Authorization: Bearer <idToken>`; server si rolu overí sám
a vráti `permission-denied`, ak volajúci nie je admin/owner.

## Telemetria

Dobrovoľná anonymná telemetria (v appke predvolene **vypnutá**) sa ukladá do
kolekcie `telemetry/{install}` a denný počet pokusov do `telemetry_daily`.
`submitTelemetry` vyžaduje prihlásenie a prijme len známe polia (verzia,
jazyk, runtime, počty botov a pádov); nikdy e-mail, názvy botov ani logy.
`getTelemetrySummary` vidí len OWNER a vracia súhrn za posledných 500
inštalácií.

## Pravidlá pri prechode

1. Najprv nasaď Functions a **over, že `admins` dokumenty číta appka**.
2. Až potom nasaď `firestore.rules` — inak appka stratí prístup k dátam.
3. Po overení odober `firebase_admin_key.json` z počítačov používateľov;
   admin panel v appke potom funguje len cez Functions.

Dovtedy platí: admin panel je chránený len v UI a admin kľúč sa musí
považovať za tajomstvo (nedávať ho používateľom).
