"""Ouvre Studio dans sa propre fenêtre, sans terminal. Le serveur s'arrête quand la fenêtre se ferme."""
import ctypes
import json
import logging
import os
import subprocess
import sys
import threading
import time
import urllib.request
from logging.handlers import RotatingFileHandler
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT)
from studio import config  # noqa: E402

config.DATA.mkdir(exist_ok=True)
handler = RotatingFileHandler(config.DATA / "studio.log", maxBytes=500_000, backupCount=1, encoding="utf-8")
logging.basicConfig(level=logging.WARNING, handlers=[handler], format="%(asctime)s %(levelname)s %(message)s")
if sys.stdout is None:  # pythonw n'a pas de sortie standard
    sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")


def alert(msg):
    ctypes.windll.user32.MessageBoxW(0, msg, "Studio", 0x10)


def alive():
    try:
        with urllib.request.urlopen(config.origin() + "/api/ping", timeout=1.5) as r:
            return json.load(r).get("app") == "studio"
    except Exception:
        return False


def browser():
    bases = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    for rel in (r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
        for b in bases:
            if b and (Path(b) / rel).exists():
                return Path(b) / rel
    return None


def window(exe):
    # Profil réservé à Studio : aucun cookie ni mot de passe du navigateur habituel.
    return subprocess.Popen([str(exe), f"--app={config.origin()}/", f"--user-data-dir={config.DATA / 'window'}",
                             "--window-size=1360,880", "--no-first-run", "--no-default-browser-check",
                             "--disable-background-mode", "--disable-extensions", "--disable-sync"])


def main():
    exe = browser()
    if not exe:
        return alert("Chrome ou Edge est nécessaire pour afficher Studio.")
    if alive():
        window(exe)
        return
    import uvicorn
    server = uvicorn.Server(uvicorn.Config("studio.app:app", host=config.HOST, port=config.PORT, access_log=False, log_config=None))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if alive():
            break
        if not t.is_alive():
            return alert(f"Studio n'a pas pu démarrer. Le port {config.PORT} est peut-être pris par un autre programme.\n"
                         "Le détail est dans data\\studio.log.")
        time.sleep(0.2)
    else:
        return alert("Studio met trop de temps à démarrer. Le détail est dans data\\studio.log.")
    window(exe).wait()
    from studio import sender
    end = time.time() + 1800
    while sender.ACTIVE and time.time() < end:  # un envoi en cours se termine avant l'arrêt
        time.sleep(1)
    server.should_exit = True
    t.join(10)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.exception("démarrage")
        alert("Studio n'a pas pu s'ouvrir. Le détail est dans data\\studio.log.")
