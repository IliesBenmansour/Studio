"""Chemins, port et lecture du fichier .env. Une clé ne sort jamais de ce module vers le navigateur."""
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = Path(os.environ.get("STUDIO_DATA", ROOT / "data"))
ENV_FILE = Path(os.environ.get("STUDIO_ENV", ROOT / ".env"))
DIST = ROOT / "frontend" / "dist"
HOST = "127.0.0.1"
PORT = int(os.environ.get("STUDIO_PORT", "8787"))
MODES = ("real", "demo")


def origin() -> str:
    return f"http://{HOST}:{PORT}"


def read_env() -> dict:
    if not ENV_FILE.exists():
        return {}
    out = {}
    for line in ENV_FILE.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    return out


def secret(name: str) -> str:
    return read_env().get(name, "")


def write_secret(name: str, value: str) -> None:
    """Remplace ou ajoute une seule ligne, sans toucher au reste du fichier."""
    if "\n" in value or "\r" in value:
        raise ValueError("valeur invalide")
    lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines() if ENV_FILE.exists() else []
    for i, line in enumerate(lines):
        if line.strip().startswith(name + "="):
            lines[i] = f"{name}={value}"
            break
    else:
        lines.append(f"{name}={value}")
    tmp = ENV_FILE.with_name(ENV_FILE.name + ".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, ENV_FILE)


def ig_token_name(handle: str) -> str:
    return "INSTAGRAM_TOKEN_" + re.sub(r"[^A-Z0-9]", "_", handle.upper())


def scrub(text: str) -> str:
    """Retire toute clé connue d'un message avant de l'enregistrer ou de l'afficher."""
    text = str(text)
    for v in read_env().values():
        if len(v) >= 6:
            text = text.replace(v, "[clé masquée]")
    return re.sub(r"(access_token|key|refresh_token|client_secret|code)=[^&\s'\"]+", r"\1=[clé masquée]", text)
