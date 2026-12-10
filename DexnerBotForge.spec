# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec pre Dexner BotForge (onefile, bez admin kľúča)."""

import os

from PyInstaller.utils.hooks import (collect_all, collect_submodules,
                                     get_package_paths)

datas = [("icon.ico", ".")]

# --- CustomTkinter témy musia byť v .exe vždy ---
# collect_all ich berie, ale bez explicitnej kontroly by zlý build v tichosti
# vytvoril .exe, ktoré spadne na chýbajúci blue.json / dark-blue.json.
_ctk_root = get_package_paths("customtkinter")[1]
_ctk_themes = os.path.join(_ctk_root, "assets", "themes")
for _name in ("blue.json", "dark-blue.json", "green.json", "gold.json"):
    _src = os.path.join(_ctk_themes, _name)
    if not os.path.isfile(_src):
        raise SystemExit("[spec] Chýba CustomTkinter téma: %s" % _src)
    datas.append((_src, os.path.join("customtkinter", "assets", "themes")))

# Vlastná záložná kópia pre apply_theme (nezávislá od balíčka customtkinter).
_spec_dir = globals().get("SPECPATH") or os.getcwd()
_fallback_themes = os.path.join(_spec_dir, "assets", "themes")
if not os.path.isfile(os.path.join(_fallback_themes, "blue.json")):
    raise SystemExit("[spec] Chýba záložná téma: %s" % _fallback_themes)
datas.append((_fallback_themes, os.path.join("assets", "themes")))
binaries = []
hiddenimports = ["google_crc32c", "code_studio", "tutorial", "secure_store",
                 "diagnose", "preflight", "backup", "diagnostics", "tickets",
                 "bot_history", "scheduler", "autostart", "tray", "report",
                 "project_write", "admin_cloud", "firebase_key",
                 "pystray._win32", "PIL.ImageDraw", "PIL.ImageFont"]

# Tray sa načítava dynamicky, preto musia byť v .exe všetky backendy.
for package in ("customtkinter", "firebase_admin", "pystray"):
    pkg_datas, pkg_binaries, pkg_hidden = collect_all(package)
    datas += pkg_datas
    binaries += pkg_binaries
    hiddenimports += pkg_hidden

for package in ("google.cloud.firestore", "google.cloud.firestore_v1"):
    hiddenimports += collect_submodules(package)

a = Analysis(
    ["botforge.py"],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["create_icon"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="DexnerBotForge",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=["icon.ico"],
)
