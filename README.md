# Dexner BotForge

Desktop aplikácia (CustomTkinter) na generovanie a správu Discord botov.
Prihlásenie a admin funkcie používajú Firebase Auth + Firestore.

## Požiadavky

- Windows 10/11
- Python 3.10+ (testované na 3.14)
- Node.js 18+ (len ak chceš spúšťať JS botov)

Ak `.exe` nespustí bota (napr. pre Windows Store alias Pythonu), nastav
premennú `BOTFORGE_PYTHON` na cestu k `python.exe`:

```bat
set BOTFORGE_PYTHON=C:\Python311\python.exe
```

## Spustenie zo zdroja

```bat
python -m pip install -r requirements.txt
python botforge.py
```

## Firebase admin kľúč

`firebase_admin_key.json` **nie je** súčasťou `.exe`. Ulož ho do:

```
%APPDATA%\DexnerBotForge\firebase_admin_key.json
```

Alternatívne vedľa `.exe`. Bez kľúča sa admin panel nezobrazí a admin
operácie nebudú dostupné.

## Build do .exe

```bat
build.bat
```

Výsledok: `dist\DexnerBotForge.exe`.

Build používa `DexnerBotForge.spec`, ktorý pribalí témy CustomTkinter,
Firebase Admin a ikonu. Ak build zlyhá na chýbajúci modul, doplň ho do
`hiddenimports` v spec súbore.

## Portable režim

Ak chceš mať dáta vedľa `.exe` (USB, cudzí počítač), nastav
`BOTFORGE_PORTABLE=1` alebo vytvor súbor `portable.flag` vedľa `.exe`.
Dáta sa potom ukladajú do priečinka `data` vedľa aplikácie.

## Pokročilé nastavenia

V `settings.json` (alebo cez `save_setting`) sa dajú nastaviť:

| Kľúč | Význam |
|---|---|
| `update_channel` | `stable` (default) alebo `beta` (najnovší release vrátane prerelease) |
| `ai_models` | čiarkou oddelený allowlist modelov pre AI Builder (prázdne = všetky) |
| `ai_max_tokens` | strop odpovede AI (default 2048, max 16384) |
| `check_password_breach` | `true`/`false`, kontrola hesla voči HIBP pri registrácii |
| `ui_theme` | `cyan` (default), `midnight`, `light`, `crimson`, `emerald`, `violet` |
| `delta_updates` | `true` (default) — pri aktualizácii stiahni len zmeny (patch), `false` — vždy celý `.exe` |

Pred importom botov sa do `%APPDATA%\DexnerBotForge\backups` uloží
automatická JSON záloha (posledných 10). HTTP volania majú retry s
backoffom pre `429`/`5xx` a výpadky siete.

## Kde sú dáta

| Súbor | Umiestnenie |
|---|---|
| Prihlasovacia session | `%APPDATA%\DexnerBotForge\session.json` |
| Zoznam botov | `%APPDATA%\DexnerBotForge\bots.json` |
| Logy botov | `%APPDATA%\DexnerBotForge\logs\<bot>.log` |
| Nastavenia (AI token šifrovaný DPAPI) | `%APPDATA%\DexnerBotForge\settings.json` |
| Crash log | `%APPDATA%\DexnerBotForge\crash.log` |
| Update log | `%APPDATA%\DexnerBotForge\update.log` |
| Admin kľúč | `%APPDATA%\DexnerBotForge\firebase_admin_key.json` |

Starý `bots.json` z priečinka projektu sa pri prvom štarte automaticky
skopíruje do AppData.

## Vzhľad a témy

V **Nastavenia → Vzhľad** sa dá prepnúť celá aplikácia medzi šiestimi
paletami (Dexner Cyan, Polnočná, Svetlá, Karmínová, Smaragdová, Fialová).
Voľba sa uloží do `settings.json` (`ui_theme`) a použije sa aj pri ďalšom
štarte, takže login okno aj update dialóg majú rovnakú tému. Prepnutie
znovu postaví okno (CustomTkinter číta farby pri tvorbe widgetov), pričom
rozpísaný kód v editore, otvorené dialógy, toast, odznaky aj pozícia scrollu
sa zachovajú. Menu vľavo má nový vzhľad: farebný
pruh pri aktívnej položke, podsvietenú ikonu a skratkový štítok.

## Bezpečnosť

Admin rola sa v desktop aplikácii overuje len v UI. Kto má prístup k
počítaču, dokáže kontrolu obísť. Ak chceš admin operácie naozaj chrániť,
presuň ich na server (Cloud Function / vlastné API), kde sa overí Firebase
ID token a rola sa kontroluje mimo klienta — hotová predloha je v `cloud/`
(`firestore.rules` + `functions/index.js` + postup v `cloud/README.md`).

Pravidlá vo `cloud/firestore.rules` zámerne zatvárajú aj catch-all
(`match /{document=**}`) — klient okrem ticketov nič nečíta. Admin panel
ide cez Admin SDK, ktoré pravidlá obchádza.

AI token v `settings.json` je na Windows zašifrovaný cez DPAPI. Staré
plaintextové hodnoty sa pri prvom štarte automaticky prevedú. Session súbor
je podpísaný a refresh token je v ňom tiež zašifrovaný cez DPAPI.

Crash log a logy sa pred zápisom redigujú (tokeny, heslá, API kľúče a
`Bearer` hlavičky → `***`) a starý `crash.log` sa pri prekročení 2 MB
rotuje do `crash.log.1`. Aplikácia povoľuje len jednu inštanciu naraz.

## Nástroje, upozornenia a telemetria (v1.7.0)

- **Nastavenia → Nástroje a bezpečnosť**: Windows toast pri páde, odpojení
  a reštarte (aj keď je appka minimalizovaná), voliteľný Discord webhook,
  AI poradca pri páde, rýchly test, kontrola závislostí a trezor tokenov.
- **AI poradca pri páde** zoberie koniec logu (redigovaný), rozpozná známu
  príčinu (`diagnose`) a nechá AI vysvetliť ďalšie kroky. Do projektu nič
  nezapíše; text pre opravu dá do schránky pre AI Builder.
- **Upozornenia** sa dajú vypnúť po udalostiach (pád / odpojenie / reštart)
  a majú 2-minútový throttle, aby výpadok nespravil 20 toastov.
- **História** má graf uptime za 30 dní a export do CSV.
- **Trezor tokenov** uloží tokeny z `.env` zašifrované cez DPAPI a pri štarte
  ich vloží do prostredia bota; v `.env` ostane `***`. Dá sa kedykoľvek vrátiť
  späť.
- **Predštartová kontrola** ponúka „Opraviť“ (doinštalovať závislosti,
  vytvoriť `.env`, otvoriť portál), „Rýchly test“ (import bota) a „Kontrola
  závislostí“ (`pip-audit`).
- **Offline fronta**: odpoveď v tickete, ktorá sa neodošle pre výpadok siete,
  sa uloží a odošle sa neskôr.
- **Telemetria** je dobrovoľná a predvolene vypnutá; posiela len verziu,
  jazyk, runtime a počty pádov.
- Prvý štart na novom profile prevezme jazyk Windows (ak je podporovaný).

## Import existujúceho bota

Stránka **Runner → Importovať bota** zoberie hotový projekt z priečinka
alebo ZIPu, skopíruje ho do zvoleného priečinka a hneď ho pridá do zoznamu
botov. Ručné kopírovanie a „Pridať bota“ už netreba.

- Hlavný súbor sa hľadá automaticky (`bot.py`, `main.py`, `index.js`,
  `bot.js`, `app.py`). Ak je bot v jednej podpriečinke, tá sa pri importe
  odreže, takže súbory sedia v koreni projektu.
- `__pycache__`, `.git`, `node_modules`, virtuálne prostredia a `.pyc` sa
  nekopírujú.
- ZIP sa rozbalí bezpečne: cesty s `..` a absolútne cesty sa zahodia.
- Existujúci priečinok sa nikdy neprepíše — appka vypíše chybu a nechá
  zmeniť názov bota.
- `.env` s tokenom sa skopíruje s projektom; appka na to upozorní v náhľade.

## Export bota a história verzií

- **Runner → karta bota → 📤** uloží ZIP s kódom a `bot.json`. `.env` sa
  nikdy neexportuje a nájdené tajomstvá v kóde sa nahradia `***`. Taký ZIP
  sa dá hneď importovať na inom PC.
- **Nastavenia → História verzií** ukáže snapshoty, ktoré ukladá AI Builder
  a knižnica modulov. Ku každej verzii je diff a tlačidlo na návrat.
- **Nastavenia → Prehľad pádov** zhrnie pády za 7 dní na jednom mieste.
- **Import** po novom ponúka aj prípravu bota: `.env`, závislosti a rýchly
  test. Bez zaškrtnutia sa len skopíruje.

## Cloud záloha a rýchle odpovede

- **Nastavenia → Cloud záloha** nahrá šifrovaný `.bfpack` do Firebase
  Storage a vie ho odtiaľ obnoviť. Záloha patrí len tvojmu účtu
  (`backups/<uid>/`).
- Pravidlá treba nasadiť: `firebase deploy --only storage`.
- **Nastavenia → Rýchle odpovede** spravuje texty, ktoré sa v tickete
  vkladajú jedným kliknutím. V tickete je aj „＋ Uložiť odpoveď“.

## Návrat k predošlej verzii

Updater si pred výmenou nechá `DexnerBotForge.exe.bak`. Ak nová verzia
nepotvrdí štart, vráti sa sama. Ručne sa dá vrátiť v okne aktualizácie
tlačidlom **Vrátiť predošlú verziu** (appka sa zavrie a spustí starú).

## Moduly pre JavaScript

Knižnica modulov pozná aj discord.js 14. Pre JS bota zapisuje
`modules/<id>.js`, `modules/index.js` a `modules/README.txt` s dvoma
riadkami, ktoré treba pridať do `index.js`:

```javascript
const modules = require("./modules");
modules.setup(client);
```

## Delta aktualizácie

Každý release má okrem `.exe` aj malý patch `patch-<stará>-to-<nová>.bfd`.
Appka stiahne len zmenené bajty a zloží z nich celý nový `.exe`, takže
namiesto 42 MB ide obvykle niekoľko MB.

- Patch vznikne v CI porovnaním s `.exe` predošlého release (`delta.py`).
- Patch sa použije len vtedy, keď sedí verzia appky aj SHA256 starého
  `.exe`. Inak sa ticho stiahne celý `.exe`.
- Po zložení sa overí SHA256 nového `.exe` z release notes. Pri nezhode sa
  aktualizácia zruší — rovnaká poistka ako pri plnom sťahovaní.
- Bez patche v release (alebo s `delta_updates: false`) sa sťahuje celý
  `.exe` ako doteraz.

Ručne sa dá patch spočítať takto:

```bat
python delta.py create stary.exe novy.exe patch.bfd
```

## Podpísaný update (Ed25519)

SHA256 v release notes nie je dôkaz. Kto vymení `.exe` na GitHube, vymení
aj text. Preto má každý release súbor `update-manifest.json` s verziou,
veľkosťou a SHA256 nového `.exe`, podpísaný súkromným kľúčom. Aplikácia má
v sebe len verejný kľúč.

- Bez platného podpisu sa **neaktualizuje**. Okno updatu vypíše dôvod
  a tlačidlo ostane vypnuté.
- Podpis sa overí pred sťahovaním aj po zložení patche; SHA256 sa berie
  z manifestu, nie z textu release notes.
- Manifest pre inú verziu než release sa odmietne, aby sa nedal prehrať
  starý podpísaný manifest.

Prvé nastavenie (robí sa raz):

```bat
python update_manifest.py keygen
```

Súkromný kľúč sa uloží do `update-signing-key.txt` (je v `.gitignore`).
Vlož jeho obsah do GitHub secrets ako `UPDATE_SIGNING_KEY`. Verejný kľúč
dopíš do `PUBLIC_KEYS` v `update_manifest.py` (vypíše ho ten istý príkaz).

Ručné overenie release:

```bat
python update_manifest.py verify --manifest dist/update-manifest.json --exe dist/DexnerBotForge.exe
```

V `settings.json` sa dá nastaviť `require_signed_update: false` — vtedy sa
použije starý SHA256 z release notes. Predvolene je zapnuté `true`.

## Knižnica hotových modulov

**Nastavenia → Nástroje a bezpečnosť → Knižnica modulov** pridá do
existujúceho bota hotový kód bez AI a bez internetu.

| Modul | Súbor | Príkazy |
|---|---|---|
| Moderácia | `cogs/moderation.py` | `clear`, `kick`, `ban`, `unban`, `timeout`, `warn`, `warnings` |
| Uvítanie | `cogs/welcome.py` | `welcome_set`, `welcome_test` |
| Tickety | `cogs/tickets.py` | `ticket_setup`, `ticket_close`, `ticket_add`, `ticket_remove` |

- Okno najprv ukáže **náhľad**: ktoré súbory sa pridajú, koľko riadkov sa
  zmení a prvých 80 riadkov skutočného diffu. Bez potvrdenia sa nezapíše nič.
- Pred zápisom prebehne rovnaká validácia ako pri AI Builderovi (Python sa
  skompiluje) a vznikne snapshot. Tlačidlo **Vrátiť poslednú generáciu**
  vráti projekt späť.
- Uvítaciu správu a názov ticket panelu nastavíš v okne; vložia sa do kódu.
  Ostatné texty, ktoré bot posiela, sú v angličtine, aby modul fungoval na
  každom serveri.
- Moduly sú pre Python (discord.py 2.x). Pri JavaScript botovi okno zápis
  odmietne.
- Po pridaní modulov treba bota spustiť znova, aby sa cogs načítali.

## Testy a CI

```bat
python -m unittest discover -s tests -v
python check_i18n.py
```

GitHub Actions (`.github/workflows/ci.yml`) spúšťa compile check, i18n guard
a unit testy pri každom pushi a pull requeste.

## Zálohy a diagnostika

- **Nastavenia → Záloha** ukladá `.bfpack` (kód všetkých botov, `.env`
  a limity) **zašifrovaný heslom** (AES-GCM, kľúč z PBKDF2). Bez hesla sa
  záloha nedá obnoviť — appka to pri exporte pripomenie. Staré nešifrované
  `.bfpack` zálohy sa dajú načítať ďalej.
- **Uložiť diagnostiku** vytvorí zip s verziami, logmi a nastaveniami, kde
  sú tokeny, heslá, API kľúče a `Bearer` hlavičky nahradené `***` — ideálne
  priložiť k hláseniu chyby.
- Pred štartom bota prebehne kontrola (token, intents, závislosti, runtime);
  zlyhania sa dajú obísť tlačidlom **Spustiť aj tak**.

## Zmazanie účtu a údajov

V **Nastavenia → Súkromie a údaje** si používateľ vie sám natrvalo zmazať
účet aj svoje dáta. Dialóg vyžaduje potvrdenie e-mailom, heslo a zaškrtnutie
súhlasu; potom sa v tomto poradí zmaže:

1. tickety a ich správy vo Firestore,
2. profil `users/{uid}` a vlastný admin dokument (`admins/{email}`),
3. Firebase Auth účet,
4. lokálne dáta v AppData (`session.json`, `security.json`, `settings.json`,
   `bots.json`, `logs/`, `backups/`, crash a update logy).

Projektové priečinky botov sa **nemažú** — obsahujú kód, ktorý používateľ
môže chcieť inde použiť. OWNER účet sa v aplikácii zmazať nedá; najprv treba
previestť OWNER rolu na iný účet. Záznamy v `admin_audit` ostávajú, pretože
ich zapisuje server.

Mazanie vlastných dát povoľujú až aktuálne `cloud/firestore.rules`
(`allow delete` pre autora ticketu, správy a vlastný admin dokument). Po
aktualizácii ich treba nasadiť:

```bash
firebase deploy --only firestore:rules
```

## Export dát, stav cloudu a offline režim

- **Nastavenia → Súkromie a údaje → Exportovať moje dáta** uloží ZIP
  (`data.json` + `README.txt`) s profilom, ticketmi a odpoveďami aj lokálnymi
  nastaveniami. Tokeny, heslá a session sú v ňom nahradené `***`. Export
  funguje aj bez prihlásenia — vtedy obsahuje len lokálne nastavenia.
- **Nastavenia → Stav cloudu** overí prihlásenie a Firestore pravidlá
  (čítanie ticketov, mazanie vlastných dát, vlastná rola). Pri chybe 403
  vypíše príkaz na nasadenie pravidiel a dá sa skopírovať. Skúška mazania
  nikdy nič nezmaže: pravidlá sa testujú na neexistujúcom dokumente, ktorý
  vráti 404 (povolené) alebo 403 (zakázané).
- Ak pri štarte server neodpovedá a existuje podpísaná session, prihlásenie
  ponúkne **Pokračovať offline**. Vtedy fungujú boty, kód, konzola a
  nastavenia; tickety, admin a mazanie účtu sú vypnuté. Návrat online je
  tlačidlom **Prihlásiť sa znova**.

## Tickety (podpora)

Stránka **Tickety** v ľavom menu umožňuje vytvoriť požiadavku, odpovedať
v nej a sledovať stav (`Otvorený` / `Odpovedané` / `Zavretý`). Ticket má aj
kategóriu (`Chyba`, `Účet`, `Platba`, `Hosting`, `Návrh`, `Iné`), podľa ktorej
sa dá zoznam filtrovať. Admin a OWNER vidia prepínač **Všetky tickety**,
triedenie (**Najnovšia aktivita** / **Najstaršie** / **Podľa kategórie** /
**Podľa stavu**) a počty ticketov v jednotlivých kategóriách nad zoznamom;
môžu meniť stav aj cudzích ticketov.

Dáta sú vo Firestore v kolekciách `tickets/{id}` a `tickets/{id}/messages`.
Klient používa ID token prihláseného používateľa (Firestore REST), takže
tickety fungujú aj bez `firebase_admin_key.json`.

Prílohy (max. 5 MB, obrázky, logy, ZIP, PDF a podobne) sa ukladajú do
Firebase Storage, nie do Firestore. Pravidlá pre ne sú v `cloud/storage.rules`;
nasadenie je `firebase deploy --only storage` (koreňový `firebase.json` už
obidve pravidlá pozná). Prílohy sú pri každej správe ticketu a dajú sa
stiahnuť jedným kliknutím.

Nové odpovede od podpory hlási badge pri položke **Tickety**. Kontrola beží
len vtedy, keď je okno aplikácie v popredí a si online — keď je appka
minimalizovaná alebo vzadu, neposiela žiadne dotazy. Interval sa nastavuje
v **Nastavenia → Upozornenia na odpovede** (Vypnuté / 1 / 5 / 15 / 30 minút,
predvolene 5). Po návrate do popredia sa kontrola doplní, ak už interval
ubehol.

`cloud/firestore.rules` povoľujú **len autorovi ticketu a adminovi/OWNER-ovi**
čítať ticket aj jeho správy; nikto iný cudzí ticket nevidí. Autor môže meniť
iba stav (`open`/`closed`) a polia poslednej aktivity, admin môže všetko
okrem zmeny vlastníka. Pravidlá treba nasadiť, inak platia staré:

```bash
firebase deploy --only firestore:rules
```

## Systém, plán a história (v1.6.0)

- **Nastavenia → Systém**: veľkosť rozhrania 100/125/150 %, ikona
  v systémovej lište, spustenie po prihlásení do Windows a adresa
  Cloud Functions pre admin operácie (roly, používatelia aj reset
  hesla). Bez nej appka používa lokálny `firebase_admin_key.json`.
- **Nastavenia → Plán a história**: pre každého bota okno štartu/stopu
  (môže prechádzať cez polnoc) a história behu s celkovým uptimom.
- **Nastavenia → Systém → Nahlásiť problém** vytvorí ticket s priloženým
  diagnostickým balíkom.
- AI Builder pred zápisom overí súbory, ukáže diff a uloží zálohu;
  **Vrátiť poslednú generáciu** vráti projekt do predošlého stavu.
- `tools/sbom.py` generuje CycloneDX SBOM; CI ho ukladá ako artefakt.
