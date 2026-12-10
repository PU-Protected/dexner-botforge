# Dexner BotForge v1.8.0

Dátum: 9. 12. 2026 · Windows x64 · portable `.exe` bez inštalácie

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
- Hlavička karty je responzívna: pri úzskom okne (1000×660) sa tlačidlá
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
