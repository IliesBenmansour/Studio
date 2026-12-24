import json
import re
import shutil
import subprocess
import uuid

from . import db as D
from . import timeutil as T
from .posts import FORMATS, LANGS, Refused, need

VIDEO, IMAGE = (".mp4", ".mov", ".webm", ".m4v"), (".jpg", ".jpeg", ".png", ".webp")
MAX = 8 * 1024 ** 3
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def safe_name(name):
    if not re.fullmatch(r"[0-9a-f]{32}\.[a-z0-9]{3,4}", name):
        raise Refused("Nom de fichier invalide.", 422)
    return name


async def receive(mode, name, stream):
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    if ext not in VIDEO + IMAGE:
        raise Refused("Format accepté : MP4, MOV, WebM, JPG, PNG ou WebP.", 422)
    fn = uuid.uuid4().hex + ext
    p, size = D.media_dir(mode) / fn, 0
    try:
        with p.open("wb") as f:
            async for chunk in stream:
                size += len(chunk)
                if size > MAX:
                    raise Refused("Fichier trop gros (8 Go maximum).", 413)
                f.write(chunk)
        if not size:
            raise Refused("Fichier vide.", 422)
    except BaseException:
        p.unlink(missing_ok=True)
        raise
    return fn


def probe(path):
    if not shutil.which("ffprobe"):
        return {}
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True, timeout=60, creationflags=NOWIN)
    try:
        j = json.loads(r.stdout)
        s = j["streams"][0]
        return {"width": s["width"], "height": s["height"], "duration": float(j["format"].get("duration") or 0) or None}
    except Exception:
        raise Refused("Ce fichier est illisible ou abîmé.", 422)


def thumbnail(mode, src):
    if not shutil.which("ffmpeg"):
        return None
    fn = uuid.uuid4().hex + ".jpg"
    out = D.media_dir(mode) / fn
    for at in ("0.5", "0"):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", at, "-i", str(src), "-frames:v", "1", "-vf",
                        "scale=480:-2", str(out)], capture_output=True, timeout=60, creationflags=NOWIN)
        if out.exists():
            return fn
    return None


def create(db, mode, d):
    files = [safe_name(f) for f in d["files"]]
    kind = d["kind"]
    if d["format"] not in FORMATS or d["language"] not in LANGS:
        raise Refused("Format ou langue inconnus.", 422)
    exts = VIDEO if kind == "video" else IMAGE
    if not files or any(not f.endswith(exts) for f in files) or (kind == "video" and len(files) != 1) or len(files) > 35:
        raise Refused("Choisissez une seule vidéo, ou de 1 à 35 images pour un diaporama.", 422)
    paths = [D.media_dir(mode) / f for f in files]
    if any(not p.is_file() for p in paths):
        raise Refused("Fichier introuvable, ajoutez-le de nouveau.")
    infos = [probe(p) for p in paths]
    i = infos[0]
    return db.execute("INSERT INTO media(project_id,kind,format,language,title,files,duration,width,height,thumb,created_at)"
                      " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                      (d.get("project_id"), kind, d["format"], d["language"], d["title"].strip() or "Sans titre",
                       json.dumps(files), i.get("duration") if kind == "video" else None, i.get("width"), i.get("height"),
                       thumbnail(mode, paths[0]), T.iso(T.now()))).lastrowid


def delete(db, mode, mid):
    m = need(D.one(db, "SELECT * FROM media WHERE id=?", (mid,)), "Fichier")
    if db.execute("SELECT 1 FROM posts WHERE media_id=?", (mid,)).fetchone():
        raise Refused("Ce fichier est utilisé par une publication. Retirez-le d'abord de celle-ci.")
    db.execute("DELETE FROM media WHERE id=?", (mid,))
    for f in json.loads(m["files"]) + ([m["thumb"]] if m["thumb"] else []):
        (D.media_dir(mode) / f).unlink(missing_ok=True)
