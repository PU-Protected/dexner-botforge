# Dexner BotForge v1.8.0 — release notes

Dátum: 9. 12. 2026
Súbor: `dist/DexnerBotForge.exe` (Windows x64, bez inštalácie) — zostaví CI pri tagu `v1.8.0`
Obrázok: `release-1.8.0.png` (`tools/release_card.py`)
Coraz: `RELEASE_NOTES-v1.8.0.md`

## Nové funkcie

### Delta updaty
- Update stiahne len zmenené bajty (`delta.py`, formát `.bfd`), takže patch
  je malý: 1 MB zmena v `.exe` → patch 1 093 219 B.
- Bez novej závislosti — bloky určuje Gear hash, nezmenený úsek sa v patchi
  uloží len ako „skopíruj z pôvodného súboru“.
- Po aplikácii sa overí SHA256 výsledku. Ak nesedí, update sa zruší.

### Podpísaný manifest
- `update-manifest.json` nesie verziu, veľkosť a SHA256 `.exe`, podpísané
  Ed25519 (`update_manifest.py`).
- Updater podpis **vždy** overí; prepínač `require_signed_update` ho nedá
  vypnúť. Neplatný podpis znamená žiadny update.

### Knižnica modulov
- `bot_modules.py` ponúka hotové moduly: moderácia, uvítanie, tickety
  a ďalšie — pre Python botov aj pre JS botov.
- Nič sa nezapíše samo: najprv je náhľad zmien, potom zápis cez
  `project_write` (validácia + snapshot + možnosť vrátenia).
- Texty, ktoré bot posiela na Discord, sú v angličtine.

### Import a export bota
- **Import** prijme ZIP alebo priečinok, nájde hlavný súbor a `.env.example`
  a pridá bota do Runnera.
- **Export** (`bot_export.py`) spraví ZIP, ktorý sa dá hneď importovať.
  `.env` sa nikdy neexportuje a nájdené tajomstvá sa nahradia `***`.

### História verzií a návrat
- Snapshoty projektu sa dajú porovnať (`snapshot_diff`) a obnoviť
  (`restore_snapshot`) v okne História.
- `rollback.py` vráti predošlý `.exe` (`DexnerBotForge.exe.bak`), ak nová
  verzia nenabehne.

### Cloud záloha
- `.bfpack` sa nahrá do Firebase Storage pod `backups/<uid>/`; cudzí priečinok
  zakazujú pravidlá v `cloud/storage.rules`.
- Bez prihlásenia sa nič nenahrá. Limit zálohy je 50 MB.

### Prehľad pá dov a rýchle odpovede
- Prehľad pá dov za 7 dní z už existujúcej histórie: počet pádov, najčastejšia
  príčina a posledný pád.
- Rýchle odpovede (max. 20) sa vkladajú do odpovede v tickete jedným kliknutím.

### Karta bota
- Menej časté akcie sú v menu **⋯ Viac**, časté ostali tlačidlami.
- Hlavička karty je responzívna: pri úzkom okne (1000×660) sa tlačidlá
  presunú pod názov, takže sa nezúžia a názov bota ostane celý.

## Overenie

- `python -m unittest discover -s tests -q`: **272 testov OK**.
- `python check_i18n.py`: OK (7 jazykov).
- `python -m compileall -q .`: OK.
- `python tools/release_card.py`: obrázok tejto verzie.

## Obmedzenia

- Cloud zálohu treba overiť po nasadení pravidiel:
  `firebase deploy --only storage`.
- Návrat verzie sa overí až v zostavenom `.exe` po reálnom update.
- JS moduly neboli spustené — Node.js nie je nainštalovaný.
- `.exe` nie je podpísaný certifikátom.

---

# Dexner BotForge v1.7.0 — release notes

Dátum: 6. 12. 2026
Súbor: `dist/DexnerBotForge.exe` (Windows x64, bez inštalácie)
Veľkosť: 41 890 431 B
SHA256: `0d5046d48b64471a0c5ac78480acef652a3964c2e866fb9a9d8b36de22a47f8b`

## Nové funkcie

### AI poradca pri páde
- Zoberie koniec logu bota (redigovaný), rozpozná známu príčinu cez
  `diagnose` a nechá AI vysvetliť príčinu a ďalšie kroky po slovensky.
- Do projektu nič nezapisuje: „Poradiť opravu“ dá text pre AI Builder do
  schránky, „Poslať log do ticketu“ otvorí hlásenie s výňatkom logu.
- Funguje aj pre JS botov; bez AI tokenu ukáže aspoň známu príčinu.

### Upozornenia mimo aplikácie
- Windows toast pri páde, odpojení a reštarte — aj keď je okno minimalizované
  alebo appka beží len v lište.
- Voliteľný Discord-compatible webhook pre každú udalosť.
- Události sa dajú vypnúť jednotlivo a majú 2-minútový throttle na bota,
  takže výpadok nespraví sériu upozornení. Tlačidlo **Test** overí obe cesty.

### História: graf a export
- Karta História má graf uptime za 30 dní (červený stĺpec = pád v ten deň).
- **Exportovať CSV** uloží udalosti s UTF-8 BOM, takže ich Excel otvorí
  správne.

### Trezor tokenov
- `token_vault.py` ukladá tokeny z `.env` zašifrované cez DPAPI
  (`token_vault.json` v AppData).
- Pri štarte ich `process_manager` vloží do prostredia bota; v `.env` ostane
  `***`, takže token nie je v projekte ani v zipoch.
- Presun aj návrat sú explicitné tlačidlá v **Nastavenia → Nástroje**.

### Opravy a testy priamo z kontroly
- Predštartová kontrola ponúka **Opraviť (N)**: doinštaluje závislosti,
  vytvorí `.env` z `.env.example`, otvorí Discord portál alebo stiahne
  portable Node.js — podľa toho, čo kontrola našla.
- **Rýchly test** naimportuje Python bota (alebo spraví `node --check`) a
  ukáže chýbajúce moduly a chyby v kóde.
- **Kontrola závislostí** spustí `pip-audit` nad `requirements.txt` a vypíše
  zraniteľnosti s verziou, ktorá ich opraví.

### Offline fronta
- `outbox.py` uloží odpoveď v tickete, ktorá sa neodošle pre výpadok siete
  (14 dní, max. 200 položiek, idempotentné ID).
- Fronta sa odošle automaticky pri ďalšej kontrole ticketov alebo tlačidlom
  **Odoslať teraz**; počet čakajúcich je vidieť v Nastaveniach.

### Telemetria (opt-in)
- `telemetry.py` posiela len verziu, jazyk, Windows/Python, dostupnosť
  Node.js, počty botov, štartov a pádov za 30 dní — nikdy e-mail, názvy
  botov, tokeny ani logy.
- Predvolene **vypnutá**; serverové funkcie `submitTelemetry` a
  `getTelemetrySummary` (OWNER) overujú ID token a majú denný limit.

### Menšie doplnky
- Prvý štart na novom profile prevezme jazyk Windows, ak je podporovaný;
  existujúcim používateľom sa jazyk nemení.
- `--self-test` overuje aj nové moduly (notify, token_vault, outbox,
  telemetry, fixes, smoke_test, security_audit, crash_advisor).

## Overenie

- `python -m unittest discover -s tests -q`: **182 testov OK** (35 nových
  testov pre notifikácie, trezor, outbox, testy, opravy, telemetriu, audit,
  AI poradcu a históriu).
- `python check_i18n.py`: OK (120 nových kľúčov v 7 jazykoch).
- `python -m compileall`: OK.
- `dist/DexnerBotForge.exe --self-test`: exit 0.

# Dexner BotForge v1.6.0 — release notes

Dátum: 6. 12. 2026
Súbor: `dist/DexnerBotForge.exe` (Windows x64, bez inštalácie)
Veľkosť: 41 813 532 B
SHA256: `faa9fa0d94a516b63d041a7e775447343031961395d7fe0f6fbcf790f85713d3`

## Nové funkcie

### Admin operácie bežia na serveri
- Nový `admin_cloud.py` volá Firebase callable funkcie s **ID tokenom
  prihláseného používateľa**; rolu overuje server, nie desktop appka.
- Server má nové funkcie `listUsers` (zoznam účtov) a `listAdmins` (roly) —
  admin panel tak funguje aj bez lokálneho Admin SDK kľúča.
- Adresa servera sa nastavuje v **Nastavenia → Systém → Adresa servera**
  (`settings.json` → `functions_base`).
- Ak adresa nie je nastavená, `admin.py` padne späť na lokálny
  `firebase_admin_key.json`, takže vývoj funguje bez nasadených funkcií.
- Aj `is_admin`, `is_owner` a reset hesla idú cez server (`whoAmI`,
  `sendResetEmail`), takže admin karta a obnova hesla fungujú bez
  lokálneho kľúča. Rola sa drží 60 s v cache, takže otvorenie Admin
  karty nespraví dva requesty.
- Server potrebuje `FIREBASE_WEB_API_KEY` (web API kľúč projektu) na
  odosielanie reset emailov — pozri `cloud/README.md`.

### Ikona v systémovej lište a autostart
- `tray.py` (pystray) dáva menu **Otvoriť / Spustiť všetkých / Zastaviť
  všetkých / Ukončiť**; dá sa vypnúť v Nastaveniach.
- `autostart.py` zapisuje do `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`,
  takže nepotrebuje administrátorské práva.
- `pystray==0.19.5` je v `requirements.txt` a v `.spec` (`collect_all`).

### Plánovač a politika reštartov
- `scheduler.py` drží okná štartu/stopu v `schedules.json`; okno môže
  prechádzať cez polnoc, `days` sú dni začiatku okna.
- Akcia je „due“ len v päťminútovom okne po hranici, takže tick každých
  20 sekúnd nespustí bota dvakrát.
- `due_actions` je idempotentné: start len keď bot nebeží, stop len keď beží.
- `RestartGate` pustí max. 5 reštartov za hodinu a oneskorenie rastie
  exponenciálne 15 s → 30 s → 60 s → 300 s.

### Nahlásenie problému z aplikácie
- `report.py` vytvorí ticket (kategória `bug`) s popisom, krokmi a
  diagnostickým balíkom (`diagnostics.build_bundle`) ako prílohou.
- Ak sa balík nepodarí nahrať, ticket aj tak vznikne — príloha sa vynechá.

### História behu a uptime
- `bot_history.py` zapisuje start/stop/crash/gaveup/restart do
  `bot_history.json` (90 dní, max. 1000 udalostí na bota).
- Uptime sa počíta z intervalov start → stop/crash/gaveup, takže prežije
  reštart aplikácie.
- História sa zapisuje v `process_manager` pri každom štarte, zastavení
  a páde — teda aj pre botov spustených z konzoly.

### Vzhľad: DPI a témy v otvorených dialógoch
- **Nastavenia → Systém → Veľkosť rozhrania**: 100 / 125 / 150 %
  (`ctk.set_widget_scaling`, uložené v `settings.json` → `ui_scale`).
- Prepnutie témy prefarbí aj **už otvorené dialógy** (`ui_theme.retheme_dialogs`)
  namiesto toho, aby ostali v starej palete.

### AI Builder: validácia, diff, záloha a vrátenie
- `project_write.py` pred zápisom overí Python (`compile`), JSON a JS
  (`node --check`, ak je Node).
- Dialóg ukáže **náhľad zmien** (+/− riadky, nové a zmenené súbory)
  a problémy; bez potvrdenia sa nič nezapíše.
- Pred zápisom vzniká snapshot v `AppData/ai_snapshots`; tlačidlo
  **Vrátiť poslednú generáciu** obnoví staré súbory a zmaže nové.

### Supply chain: SBOM
- `tools/sbom.py` vytvorí CycloneDX 1.5 JSON z `requirements.txt` bez
  novej závislosti.
- CI ho nahráva ako artefakt `sbom` pri každom behu.

## Overenie
- `python -m unittest discover -s tests -q`: **147 testov OK**
  (8 nových súborov: história, plánovač, project_write, autostart, report,
  admin_cloud, SBOM a GUI testy nových kariet/dialógov).
- `python check_i18n.py`: OK (105 nových kľúčov v 7 jazykoch).
- `python -m compileall -q .`: OK.
- `python -m bandit -q -r . --exclude ./build,./dist,./tests -ll`: bez nálezov.
- `dist/DexnerBotForge.exe --self-test`: exit 0.

## Obmedzenia
- Podpis .exe a delta updaty sa nerobia (rovnako ako v v1.5.1).
- Cloud Functions treba nasadiť (`cloud/README.md`); bez nasadenia sa admin
  operácie robia lokálnym Admin SDK kľúčom.
- Tray a autostart sú len pre Windows.
- Node.js nie je súčasťou .exe — `node --check` sa preskočí, ak Node chýba.

---

# Dexner BotForge v1.5.1 — release notes

Dátum: 2. 12. 2026
Súbor: `dist/DexnerBotForge.exe` (Windows x64, bez inštalácie)
Veľkosť: 41 624 296 B
SHA256: `db05c5fd18d22743db0d898ee3451e43b6b3a454214496694dc730a08d980d9b`

## Nové funkcie

### Vzhľad a témy
- **Nastavenia → Vzhľad**: šesť paliet — Dexner Cyan, Polnočná, Svetlá,
  Karmínová, Smaragdová a Fialová. Prepnutie je okamžité, bez reštartu.
- Voľba sa ukladá do `settings.json` (`ui_theme`) a platí aj pre login okno,
  update dialóg, tutoriál, AI buildera a Code Studio.
- Svetlá téma má vlastné farby textov, tlačidiel, upozornení a editora.

### Nové menu
- Aktívna položka má farebný pruh, podsvietenú ikonu a vlastný hover.
- Každá položka nesie skratkový štítok (`Ctrl+1` … `Ctrl+8`).
- Odznak s počtom watchdog udalostí pri **Runner** a s počtom nových
  odpovedí pri **Tickety**.

### Export dát
- **Nastavenia → Súkromie a údaje → Exportovať moje dáta** uloží jeden ZIP
  (`data.json` + `README.txt`) s profilom, ticketmi, odpoveďami a lokálnymi
  nastaveniami.
- Export stránkuje rovnako ako aplikácia, takže obsahuje všetky tickety od
  najstaršieho.
- Tokeny, heslá a session sú v exporte nahradené `***`. Bez prihlásenia
  export obsahuje len lokálne nastavenia.

### Stav cloudu a offline režim
- **Nastavenia → Stav cloudu** overí prihlásenie a Firestore pravidlá a pri
  chybe 403 vypíše príkaz na nasadenie pravidiel.
- Pri výpadku siete a podpísanej session ponúkne prihlásenie **Pokračovať
  offline**; tickety, admin a mazanie účtu sú vtedy vypnuté.

### Tickety
- Prílohy (max. 5 MB) pri správach s možnosťou stiahnutia.
- Upozornenie na nové odpovede sa obnovuje v nastaviteľnom intervale
  (**Vypnuté / 1 / 5 / 15 / 30 min**, predvolene 5) a len keď je appka
  v popredí.

### Zmazanie účtu
- **Nastavenia → Súkromie a údaje** zmaže tickety, profil, admin dokument,
  Firebase Auth účet a lokálne dáta; projektové priečinky botov zostávajú.

## Opravy

- **Prestavba okna pri prepnutí témy** už neničí otvorené dialógy — zostávajú
  živé aj s rozrobeným obsahom.
- Toast sa po prestavbe obnoví so zvyšným časom namiesto zmiznutia.
- Odznaky (Runner, Tickety) sa vrátia novému menu; predtým sa počty stratili.
- Pozícia scrollu sa pamätá pri prepnutí stránky aj pri prestavbe okna.
- Callbacky z pracovných vlákien si nesú generáciu okna: po prestavbe sa
  zahodia, takže nesiahajú na zničené widgety a nespôsobujú chyby v logu.
- Watchdog, monitor a runner ticky sa po prestavbe naštartujú s novou
  generáciou, takže sidebar nezamrzne.
- Testy už neznechajú globálnu CustomTkinter tému, takže GUI testy prejdú
  aj v celej sade.

## Overenie

- `python -m unittest discover -s tests -q` — 82 testov, všetky prešli
  (vrátane nových GUI testov prestavby).
- `python check_i18n.py` — všetky texty majú preklady v 7 jazykoch.
- `python -m compileall` — bez chýb.
- `bandit -ll` — bez nálezov.
- `dist/DexnerBotForge.exe --self-test` — `UI: OK`, exit 0.

## Známe obmedzenia

- Otvorené dialógy si po prepnutí témy ponechajú farby, s ktorými boli
  otvorené; novú paletu dostanú po zatvorení a znovuotvorení.
- Mazanie účtu a export proti reálnemu Firestore neboli overené — chýbajú
  prihlasovacie údaje. Pred použitím nasaď pravidlá:
  `firebase deploy --only firestore:rules,storage`.
- Vizuálna kontrola všetkých šiestich tém nebola vykonaná (bez screenshotu).
