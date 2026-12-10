"""
Dexner BotForge - Auto Updater
Kontroluje GitHub Releases a sťahuje nové verzie.
"""

import base64
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import requests
from packaging import version

from app_config import (APP_DATA_DIR, APP_VERSION, GITHUB_REPO, UPDATE_OK,
                       begin_update_pending, get_setting, is_frozen)
from delta import DeltaError, apply_patch
from i18n import tr
from net import request as http_request
from update_manifest import MANIFEST_NAME, ManifestError, verify_signed

GITHUB_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"

# Release notes môžu obsahovať "SHA256: <64 hex>"; ak áno, stiahnutý súbor
# musí sedieť, inak sa aktualizácia zruší.
_HASH_RE = re.compile(r"(?i)sha256[^0-9a-f]{0,24}([0-9a-f]{64})")


def file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().lower()


def _ps_quote(value: str) -> str:
    """Bezpečne vloží reťazec do PowerShell skriptu."""
    return str(value).replace("'", "''")


def _redact(text: str) -> str:
    """update.log nesmie obsahovať tokeny ani API kľúče."""
    try:
        from diagnostics import redact
        return redact(text)
    except Exception:
        return text


def _norm_tag(tag) -> str:
    """v1.7.0 a 1.7.0 sú pre porovnanie to isté."""
    return str(tag or "").strip().lower().lstrip("v")


def delta_enabled() -> bool:
    """Sťahovať len zmeny (patch). Dá sa vypnúť v settings.json."""
    value = get_setting("delta_updates", True)
    return str(value).strip().lower() not in ("0", "false", "no", "off", "")


def local_exe() -> str:
    """Cesta k bežiacemu .exe, z ktorého sa počíta patch ('' mimo .exe)."""
    if not is_frozen() or os.name != "nt":
        return ""
    try:
        path = Path(sys.executable)
        return str(path) if path.is_file() else ""
    except OSError:
        return ""


def _scaled(callback, start: int, end: int):
    """Premapuje 0-100 % na podiel celkovej lišty."""
    if callback is None:
        return None
    span = max(0, end - start)
    return lambda percent: callback(
        start + int(max(0, min(100, percent)) * span / 100))


class Updater:
    def __init__(self):
        self.latest_version = None
        self.download_url = None
        self.release_notes = None
        self.asset_name = None
        self.expected_hash = ""
        self.hash_verified = False
        self.patch_url = ""
        self.patch_name = ""
        self.patch_size = 0
        self.delta_planned = False
        self.mode = "full"              # "delta" alebo "full"
        self.manifest_url = ""
        self.manifest_name = ""
        self.manifest_payload = None
        self.manifest_error = ""
        self.signed = False
        self.expected_size = 0

    def _select_manifest(self, assets):
        """Nájde podpísaný manifest v assetoch release."""
        self.manifest_url = ""
        self.manifest_name = ""
        for asset in assets or []:
            name = str(asset.get("name") or "")
            if name.strip().lower() != MANIFEST_NAME:
                continue
            self.manifest_url = asset.get("browser_download_url") or ""
            self.manifest_name = name
            return

    @staticmethod
    def _signed_optional() -> bool:
        """Vypínač pre vývoj: require_signed_update = false."""
        value = get_setting("require_signed_update", True)
        return str(value).strip().lower() in ("0", "false", "no", "off")

    def _prepare_manifest(self):
        """Stiahne podpísaný manifest a vezme z neho SHA256 a veľkosť.

        Text release notes nie je dôkaz: ktokoľvek môže vymeniť .exe aj notes.
        Preto sa bez platného podpisu neaktualizuje.
        """
        if self.signed:
            return
        if not self.manifest_url:
            if self._signed_optional():
                self._note("release bez manifestu, SHA256 z release notes")
                return
            raise ManifestError(tr(
                "Tento release nemá podpísaný manifest. Aktualizácia zablokovaná."))

        response = http_request("GET", self.manifest_url, timeout=20)
        if int(getattr(response, "status_code", 0) or 0) != 200:
            raise ManifestError(tr("Manifest je poškodený alebo neúplný."))
        payload = verify_signed(getattr(response, "text", "") or "")
        if _norm_tag(payload.get("version")) != _norm_tag(self.latest_version):
            raise ManifestError(tr("Manifest je pre inú verziu, než je v release."))

        self.expected_hash = str(payload["sha256"])
        self.expected_size = int(payload["size"])
        self.manifest_payload = payload
        self.signed = True
        self._note(f"manifest OK: {payload.get('version')} {payload['sha256'][:12]}")

    def _select_patch(self, assets):
        """Nájde patch presne z tejto verzie na novú (patch-v1.6.0-to-v1.7.0.bfd)."""
        self.patch_url = ""
        self.patch_name = ""
        self.patch_size = 0
        current = _norm_tag(APP_VERSION)
        latest = _norm_tag(self.latest_version)
        for asset in assets or []:
            name = str(asset.get("name") or "")
            lowered = name.lower()
            if not lowered.endswith(".bfd") or not lowered.startswith("patch-"):
                continue
            parts = lowered[len("patch-"):-len(".bfd")].split("-to-")
            if len(parts) != 2:
                continue
            if _norm_tag(parts[0]) != current or _norm_tag(parts[1]) != latest:
                continue
            self.patch_url = asset.get("browser_download_url") or ""
            self.patch_name = name
            self.patch_size = int(asset.get("size") or 0)
            return

    def _note(self, text: str) -> None:
        """Zapíše riadok do update.log (bez tajomstiev)."""
        try:
            stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(APP_DATA_DIR / "update.log", "a", encoding="utf-8") as f:
                f.write(_redact(f"[{stamp}] {text}\n"))
        except OSError:
            pass

    # ---------- KONTROLA VERZIE ----------
    def _fetch_release(self):
        """Stable = /releases/latest, beta = najnovší release vrátane prerelease."""
        channel = str(get_setting("update_channel", "stable") or "stable").lower()
        headers = {"Accept": "application/vnd.github+json"}
        if channel == "beta":
            url = (f"https://api.github.com/repos/{GITHUB_REPO}/releases"
                   "?per_page=10")
            response = http_request("GET", url, timeout=15, headers=headers)
            if response.status_code != 200:
                return response, None
            items = response.json()
            if not isinstance(items, list) or not items:
                return response, None
            items.sort(key=lambda item: item.get("published_at") or "",
                       reverse=True)
            return response, items[0]

        response = http_request("GET", GITHUB_API, timeout=15, headers=headers)
        return response, (response.json() if response.status_code == 200 else None)

    def check_for_updates(self) -> tuple[bool, str]:
        """Skontroluje GitHub, či existuje novšia verzia."""
        try:
            r, data = self._fetch_release()
            if r.status_code == 403:
                return False, tr("GitHub dočasne obmedzil požiadavky (rate limit).")
            if r.status_code != 200:
                return False, tr("GitHub vrátil HTTP {code}.", code=r.status_code)
            if not isinstance(data, dict):
                return False, tr("V release sa nenašiel .exe súbor.")
            self.latest_version = data.get("tag_name", "")
            self.release_notes = data.get("body") or tr("Bez popisu.")
            match = _HASH_RE.search(self.release_notes or "")
            self.expected_hash = match.group(1).lower() if match else ""

            for asset in data.get("assets", []):
                if asset.get("name", "").lower().endswith(".exe"):
                    self.download_url = asset.get("browser_download_url")
                    self.asset_name = asset.get("name")
                    break

            if not self.download_url:
                return False, tr("V release sa nenašiel .exe súbor.")

            self._select_patch(data.get("assets", []))
            self._select_manifest(data.get("assets", []))
            self.delta_planned = bool(
                self.patch_url and delta_enabled() and local_exe())

            try:
                current = version.parse(APP_VERSION.lstrip("v"))
                latest = version.parse(self.latest_version.lstrip("v"))
            except Exception:
                return False, tr("Chyba pri porovnaní verzií.")

            if latest > current:
                try:
                    self._prepare_manifest()
                except ManifestError as e:
                    # Update sa nájde, ale okno ho zablokuje s dôvodom.
                    self.manifest_error = str(e)
                return True, self.latest_version
            return False, tr("Máš najnovšiu verziu.")

        except requests.exceptions.ConnectionError:
            return False, tr("Žiadne internetové pripojenie.")
        except requests.exceptions.Timeout:
            return False, tr("GitHub neodpovedá.")
        except Exception as e:
            return False, tr("Chyba: {e}", e=e)

    # ---------- STIAHNUTIE ----------
    def download_update(self, progress_callback=None) -> str:
        """Stiahne novú verziu — najprv len zmeny, inak celý .exe."""
        if not self.download_url:
            raise RuntimeError(tr("Nie je dostupná aktualizácia."))

        try:
            self._prepare_manifest()
        except ManifestError as e:
            self.manifest_error = str(e)
            raise RuntimeError(str(e))

        temp_dir = Path(tempfile.gettempdir()) / "BotForgeUpdate"
        temp_dir.mkdir(parents=True, exist_ok=True)
        new_exe = temp_dir / (self.asset_name or "DexnerBotForge.exe")

        if self.delta_planned:
            try:
                return self._download_delta(new_exe, progress_callback)
            except Exception as e:
                # Starý .exe sa medzitým zmenil, patch chýba alebo je poškodený.
                self._note(tr("Zmena sa nedala použiť: {e}", e=e))
                self.delta_planned = False
                self.mode = "full"

        return self._download_full(new_exe, progress_callback)

    def _download_delta(self, new_exe: Path, progress_callback=None) -> str:
        """Stiahne malý patch a zloží z neho celý nový .exe."""
        source = local_exe()
        if not source:
            raise DeltaError(tr("Zdrojový súbor nesedí s patchom."))

        patch_file = new_exe.with_name(self.patch_name or "update.bfd")
        part = patch_file.with_name(patch_file.name + ".part")

        try:
            r = http_request("GET", self.patch_url, stream=True, timeout=60)
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            downloaded = 0
            with open(part, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback and total > 0:
                        progress_callback(min(70, int(downloaded * 70 / total)))
            if total and downloaded != total:
                raise DeltaError(tr(
                    "Sťahovanie je neúplné ({downloaded} z {total} bajtov).",
                    downloaded=downloaded, total=total,
                ))

            part.replace(patch_file)
            if progress_callback:
                progress_callback(72)
            apply_patch(str(patch_file), source, str(new_exe),
                        progress=_scaled(progress_callback, 72, 95))
        finally:
            part.unlink(missing_ok=True)
            patch_file.unlink(missing_ok=True)

        if self.expected_hash:
            actual = file_sha256(str(new_exe))
            if actual != self.expected_hash:
                new_exe.unlink(missing_ok=True)
                raise DeltaError(tr(
                    "Stiahnutý súbor nemá očakávaný SHA256. Aktualizácia zrušená."))
            self.hash_verified = True

        self.mode = "delta"
        self._note(f"delta {self.patch_name} -> {new_exe.name}")
        if progress_callback:
            progress_callback(100)
        return str(new_exe)

    def _download_full(self, new_exe: Path, progress_callback=None) -> str:
        """Stiahne celý .exe do dočasného priečinka a vráti jeho cestu."""
        part = new_exe.with_name(new_exe.name + ".part")

        try:
            r = http_request("GET", self.download_url, stream=True, timeout=60)
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            downloaded = 0

            with open(part, "wb") as f:
                for chunk in r.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback and total > 0:
                        progress_callback(min(99, int(downloaded * 100 / total)))
        except Exception:
            # Prerušené sťahovanie po sebe nenechá rozrobený .part súbor.
            part.unlink(missing_ok=True)
            raise

        if total and downloaded != total:
            part.unlink(missing_ok=True)
            raise RuntimeError(tr(
                "Sťahovanie je neúplné ({downloaded} z {total} bajtov).",
                downloaded=downloaded, total=total,
            ))

        if self.expected_size and downloaded != self.expected_size:
            part.unlink(missing_ok=True)
            raise RuntimeError(tr(
                "Stiahnutý súbor nemá očakávanú veľkosť. Aktualizácia zrušená."))

        if self.expected_hash:
            actual = file_sha256(str(part))
            if actual != self.expected_hash:
                part.unlink(missing_ok=True)
                raise RuntimeError(tr(
                    "Stiahnutý súbor nemá očakávaný SHA256. Aktualizácia zrušená."))
            self.hash_verified = True

        part.replace(new_exe)
        self.mode = "full"
        if progress_callback:
            progress_callback(100)
        return str(new_exe)

    # ---------- INŠTALÁCIA ----------
    def apply_update(self, new_exe_path: str):
        """Po zavretí appky nahradí .exe a spustí novú verziu.

        Namiesto .bat s diakritikou používame PowerShell s EncodedCommand,
        takže funguje aj s cestami obsahujúcimi medzery alebo diakritiku.
        """
        if not os.path.exists(new_exe_path):
            raise FileNotFoundError(tr("Stiahnutý súbor neexistuje."))
        if not is_frozen():
            raise RuntimeError(tr("Aktualizácia funguje len v zostavenom .exe."))
        if os.name != "nt":
            raise RuntimeError(tr("Aktualizácia je podporovaná len na Windows."))

        current_exe = sys.executable
        log_path = APP_DATA_DIR / "update.log"

        try:
            if log_path.exists() and log_path.stat().st_size > 2 * 1024 * 1024:
                backup_log = log_path.with_name(log_path.name + ".1")
                backup_log.unlink(missing_ok=True)
                log_path.replace(backup_log)
        except OSError:
            pass
        try:
            with open(log_path, "a", encoding="utf-8") as f:
                stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(_redact(
                    f"\n[{stamp}] Inštalácia: {new_exe_path} -> {current_exe}\n"))
        except OSError:
            pass

        try:
            import rollback
            rollback.remember_previous(APP_VERSION)
        except Exception:
            pass

        begin_update_pending(self.latest_version or "")
        script = f"""
$ErrorActionPreference = 'Stop'
$log = '{_ps_quote(log_path)}'
try {{
    Wait-Process -Id {os.getpid()} -Timeout 120 -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 700
    Copy-Item -LiteralPath '{_ps_quote(current_exe)}' -Destination '{_ps_quote(current_exe + '.bak')}' -Force
    Remove-Item -LiteralPath '{_ps_quote(str(UPDATE_OK))}' -Force -ErrorAction SilentlyContinue
    Copy-Item -LiteralPath '{_ps_quote(new_exe_path)}' -Destination '{_ps_quote(current_exe)}' -Force
    Start-Process -FilePath '{_ps_quote(current_exe)}'
    $deadline = (Get-Date).AddSeconds(60)
    while (-not (Test-Path -LiteralPath '{_ps_quote(str(UPDATE_OK))}') -and (Get-Date) -lt $deadline) {{
        Start-Sleep -Milliseconds 500
    }}
    if (Test-Path -LiteralPath '{_ps_quote(str(UPDATE_OK))}') {{
        Add-Content -LiteralPath $log -Value ('[' + (Get-Date -Format s) + '] OK')
        Remove-Item -LiteralPath '{_ps_quote(new_exe_path)}' -Force -ErrorAction SilentlyContinue
    }} else {{
        Copy-Item -LiteralPath '{_ps_quote(current_exe + '.bak')}' -Destination '{_ps_quote(current_exe)}' -Force
        Start-Process -FilePath '{_ps_quote(current_exe)}'
        Add-Content -LiteralPath $log -Value ('[' + (Get-Date -Format s) + '] ROLLBACK (novy .exe nepotvrdil start)')
    }}
}} catch {{
    Add-Content -LiteralPath $log -Value ('[' + (Get-Date -Format s) + '] CHYBA: ' + $_.Exception.Message)
    if (Test-Path -LiteralPath '{_ps_quote(current_exe + '.bak')}') {{
        Copy-Item -LiteralPath '{_ps_quote(current_exe + '.bak')}' -Destination '{_ps_quote(current_exe)}' -Force
    }}
    Start-Process -FilePath '{_ps_quote(current_exe)}'
}}
"""
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        creationflags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

        try:
            subprocess.Popen(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-ExecutionPolicy", "Bypass",
                    "-EncodedCommand", encoded,
                ],
                creationflags=creationflags,
            )
        except Exception as e:
            raise RuntimeError(tr("Nepodarilo sa spustiť inštalátor: {e}", e=e)) from e

        sys.exit(0)

    # ---------- GETTERS ----------
    def get_release_notes(self):
        return self.release_notes or tr("Bez popisu.")

    def get_latest_version(self):
        return self.latest_version or APP_VERSION

    def get_current_version(self):
        return APP_VERSION
