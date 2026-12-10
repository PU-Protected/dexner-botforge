"""Dexner BotForge - rýchly test bota pred štartom.

Python bot sa naimportuje v podprocese s časovým limitom: odhalí chýbajúce
moduly, zlé importy a chyby v kóde, ale nespustí ``client.run`` (ten je za
``if __name__ == "__main__"``). JavaScript bot prejde ``node --check``.

Modul je čistý (bez tkinteru), takže sa dá testovať.
"""

import os
import subprocess
import time

from app_config import node_binary, python_binary
from i18n import tr

TIMEOUT = 30
MAX_OUTPUT = 4000
CREATE_NO_WINDOW = 0x08000000

_PY_TEMPLATE = """
import importlib.util, sys, traceback
path = sys.argv[1]
name = "__botforge_smoke__"
spec = importlib.util.spec_from_file_location(name, path)
module = importlib.util.module_from_spec(spec)
sys.modules[name] = module
try:
    spec.loader.exec_module(module)
except SystemExit as exc:
    print("SystemExit: %s" % (exc.code,))
except BaseException:
    traceback.print_exc()
    raise SystemExit(3)
print("SMOKE_OK")
"""


def _result(ok: bool, output: str = "", **extra) -> dict:
    data = {"ok": bool(ok), "output": (output or "")[:MAX_OUTPUT]}
    data.update(extra)
    return data


def _clean(text) -> str:
    return (text or "").replace("\r\n", "\n").strip()


def python_import(project_dir: str, main_script: str = "bot.py",
                  timeout: int = TIMEOUT) -> dict:
    """Naimportuje hlavný súbor bota a vráti výsledok testu."""
    if not project_dir or not os.path.isdir(project_dir):
        return _result(False, tr("Priečinok projektu neexistuje."))
    script = os.path.join(project_dir, main_script or "bot.py")
    if not os.path.exists(script):
        return _result(False, tr("Súbor {name} neexistuje.", name=main_script))

    try:
        python = python_binary()
    except Exception as e:
        return _result(False, str(e))

    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONSTARTUP", None)

    started = time.time()
    try:
        process = subprocess.run(
            [python, "-c", _PY_TEMPLATE, script],
            cwd=project_dir, env=env, capture_output=True,
            timeout=max(5, int(timeout)),
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except subprocess.TimeoutExpired as e:
        partial = _clean(getattr(e, "stdout", b"") or b"")
        partial = partial.decode("utf-8", "ignore") if isinstance(partial, bytes) else partial
        return _result(False,
                       tr("Test prekročil {seconds} s. Bot pravdepodobne "
                          "štartuje hneď pri importe.", seconds=int(timeout))
                       + ("\n" + partial if partial else ""),
                       timeout=True)
    except Exception as e:
        return _result(False, str(e))

    stdout = _clean(process.stdout.decode("utf-8", "ignore"))
    stderr = _clean(process.stderr.decode("utf-8", "ignore"))
    output = stderr or stdout
    ok = process.returncode == 0 and "SMOKE_OK" in stdout
    return _result(ok, output,
                   seconds=round(time.time() - started, 1),
                   code=process.returncode)


def node_check(project_dir: str, main_script: str = "bot.js",
               timeout: int = TIMEOUT) -> dict:
    """``node --check`` overí syntax JS bota (bez spustenia)."""
    if not project_dir or not os.path.isdir(project_dir):
        return _result(False, tr("Priečinok projektu neexistuje."))
    script = os.path.join(project_dir, main_script or "bot.js")
    if not os.path.exists(script):
        return _result(False, tr("Súbor {name} neexistuje.", name=main_script))
    try:
        node = node_binary()
    except Exception as e:
        return _result(False, str(e))

    try:
        process = subprocess.run(
            [node, "--check", script], cwd=project_dir, capture_output=True,
            timeout=max(5, int(timeout)),
            creationflags=CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
    except subprocess.TimeoutExpired:
        return _result(False, tr("Test prekročil {seconds} s.",
                                 seconds=int(timeout)), timeout=True)
    except Exception as e:
        return _result(False, str(e))

    output = _clean(process.stderr.decode("utf-8", "ignore")) or _clean(
        process.stdout.decode("utf-8", "ignore"))
    return _result(process.returncode == 0, output, code=process.returncode)


def run(project_dir: str, main_script: str = "bot.py",
        timeout: int = TIMEOUT) -> dict:
    """Podľa prípony vyberie import test alebo ``node --check``."""
    is_js = str(main_script or "").lower().endswith((".js", ".mjs", ".cjs"))
    if is_js:
        result = node_check(project_dir, main_script, timeout)
        result["mode"] = "node"
    else:
        result = python_import(project_dir, main_script, timeout)
        result["mode"] = "python"
    return result


def describe(result: dict) -> str:
    """Krátky text výsledku pre dialóg."""
    if result.get("ok"):
        seconds = result.get("seconds")
        if seconds:
            return tr("Test prešiel za {seconds} s.", seconds=seconds)
        return tr("Test prešiel.")
    if result.get("timeout"):
        return tr("Test neprešiel: prekročený čas.")
    return tr("Test neprešiel.")
