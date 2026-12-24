import html
import json
import logging
import os
import subprocess
import threading
import webbrowser
from contextlib import asynccontextmanager
from datetime import timedelta
from typing import Literal
from zoneinfo import ZoneInfo, available_timezones

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from . import config, library, seed, sender, sources, stats
from . import db as D
from . import posts as P
from . import timeutil as T
from .posts import Refused
from .security import Guard

logging.getLogger("httpx").setLevel(logging.WARNING)  # jamais d'adresse complète dans les journaux
logging.getLogger("httpcore").setLevel(logging.WARNING)
DEMO_LOCK = threading.Lock()


@asynccontextmanager
async def lifespan(app):
    db = D.connect("real")
    seed.real(db)
    # un envoi coupé par une fermeture n'est jamais relancé : il passe « à vérifier »
    with D.tx(db):
        db.execute("UPDATE send_attempts SET state='uncertain', error='Studio s''est fermé pendant l''envoi.' WHERE state='started'")
        db.execute("UPDATE targets SET status='uncertain' WHERE status='sending'")
    db.close()
    sch = sources.Scheduler()
    if os.environ.get("STUDIO_NO_SYNC") != "1":
        sch.start()
    yield
    sch.stop.set()


app = FastAPI(title="Studio", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(Guard)


@app.exception_handler(Refused)
async def refused(_, e):
    return JSONResponse({"detail": str(e)}, e.status)


@app.exception_handler(T.BadLocalTime)
async def bad_time(_, e):
    return JSONResponse({"detail": str(e)}, 422)


class Ctx:
    def __init__(self, mode, db):
        self.mode, self.db, self.tz = mode, db, D.get_setting(db, "timezone")

    def real_only(self):
        if self.mode != "real":
            raise Refused("Désactivé dans la démo : rien ne sort de votre ordinateur.")


def ctx(request: Request):
    mode = request.headers.get("x-studio-mode") or request.query_params.get("mode") or "real"
    if mode not in config.MODES:
        raise Refused("Mode inconnu.", 422)
    if mode == "demo":
        with DEMO_LOCK:
            db = seed.demo()
    else:
        db = D.connect("real")
    try:
        yield Ctx(mode, db)
    finally:
        db.close()


def filters(project: int | None = None, format: str | None = None, network: str | None = None, language: str | None = None):
    return {"project": project, "format": format, "network": network, "language": language}


C = Depends(ctx)
F = Depends(filters)


@app.get("/api/ping")
def ping():
    return {"app": "studio"}


@app.get("/api/bootstrap")
def bootstrap(c: Ctx = C):
    accs = D.rows(c.db, "SELECT a.*, s.last_try, s.last_ok, s.error, s.action FROM accounts a "
                        "LEFT JOIN source_state s ON s.account_id=a.id ORDER BY a.network, a.handle")
    for a in accs:
        a["formats"], a["slots"] = json.loads(a["formats"]), json.loads(a["slots"])
        a["key_present"] = None if a["network"] == "tiktok" else bool(config.secret(
            "YOUTUBE_API_KEY" if a["network"] == "youtube" else config.ig_token_name(a["handle"])))
        a["key_name"] = {"youtube": "YOUTUBE_API_KEY", "instagram": config.ig_token_name(a["handle"])}.get(a["network"])
        a["videos"] = c.db.execute("SELECT count(*) FROM remote_posts WHERE account_id=?", (a["id"],)).fetchone()[0]
        a["upload_ready"] = sender.upload_ready(a["network"], a["handle"])
    pb = all_problems(c)
    return {"mode": c.mode, "timezone": c.tz, "projects": D.rows(c.db, "SELECT * FROM projects ORDER BY name"),
            "accounts": accs, "posting_enabled": bool(D.get_setting(c.db, "posting_enabled")),
            "tiktok_tested": bool(D.get_setting(c.db, "tiktok_tested")), "tiktok_blocked_until": sources.tiktok_block(c.db),
            "tasks": len(P.tasks(c.db, c.tz)), "problems": len(pb), "red": sum(p["severity"] == "red" for p in pb),
            "has_ffmpeg": bool(library.shutil.which("ffmpeg") and library.shutil.which("ffprobe"))}


def all_problems(c):
    out = P.problems(c.db, c.mode) + sources.problems(c.db)
    return sorted(out, key=lambda p: p["severity"] != "red")


@app.get("/api/home")
def home(c: Ctx = C, f: dict = F):
    now = T.now()
    today = T.to_local(now, c.tz).date()
    a, b = T.day_bounds(today, c.tz)
    _, e = T.day_bounds(today + timedelta(days=1), c.tz)
    rng = "AND t.scheduled_at>=? AND t.scheduled_at<? ORDER BY t.scheduled_at"
    ready = []
    for ac in D.rows(c.db, "SELECT * FROM accounts ORDER BY network, handle"):
        if (f["project"] and ac["project_id"] != f["project"]) or (f["network"] and ac["network"] != f["network"]) \
                or (f["language"] and ac["language"] != f["language"]) \
                or (f["format"] and f["format"] not in json.loads(ac["formats"])):
            continue
        ready.append({"id": ac["id"], "network": ac["network"], "handle": ac["handle"], "days": P.days_ready(c.db, ac, c.tz, now)})
    s = stats.compute(c.db, c.tz, 7, f, now)
    return {"today": P.items(c.db, f, rng, (T.iso(a), T.iso(b))), "tomorrow": P.items(c.db, f, rng, (T.iso(b), T.iso(e))),
            "tasks": P.tasks(c.db, c.tz, now), "problems": all_problems(c), "ready": ready,
            "stats": {"totals": s["totals"], "daily": s["daily"], "since": s["since"]},
            "drafts": c.db.execute("SELECT COUNT(DISTINCT post_id) FROM targets WHERE status='draft'").fetchone()[0]}


@app.get("/api/health")
def health(c: Ctx = C):
    return all_problems(c)


@app.get("/api/calendar")
def calendar(start: str, end: str, c: Ctx = C, f: dict = F):
    a, b = T.local_to_utc(start + "T00:00", c.tz), T.local_to_utc(end + "T00:00", c.tz)
    return {"items": P.items(c.db, f, "AND t.scheduled_at>=? AND t.scheduled_at<? ORDER BY t.scheduled_at", (T.iso(a), T.iso(b))),
            "unplanned": P.items(c.db, f, "AND t.scheduled_at IS NULL AND t.status!='published' ORDER BY p.updated_at DESC, t.id")}


@app.get("/api/stats")
def get_stats(period: Literal["7", "28", "90", "all"] = "28", c: Ctx = C, f: dict = F):
    return stats.compute(c.db, c.tz, None if period == "all" else int(period), f)


class FormatIn(BaseModel):
    format: str


@app.patch("/api/remote-posts/{rid}")
def remote_format(rid: int, d: FormatIn, c: Ctx = C):
    if d.format not in P.FORMATS:
        raise Refused("Format inconnu.", 422)
    if not c.db.execute("UPDATE remote_posts SET format=? WHERE id=?", (d.format, rid)).rowcount:
        raise Refused("Publication introuvable.", 404)
    return {}


# ---------- publications ----------
class TargetIn(BaseModel):
    account_id: int
    caption: str | None = Field(None, max_length=5000)


class PostIn(BaseModel):
    project_id: int | None = None
    media_id: int | None = None
    title: str = Field("", max_length=200)
    caption: str = Field("", max_length=5000)
    script: str = Field("", max_length=20000)
    format: str
    language: str
    ai_content: bool = False
    targets: list[TargetIn] = []


@app.get("/api/posts/{pid}")
def get_post(pid: int, c: Ctx = C):
    return P.get_post(c.db, c.mode, pid)


@app.post("/api/posts")
def new_post(d: PostIn, c: Ctx = C):
    return P.get_post(c.db, c.mode, P.save_post(c.db, c.mode, None, d.model_dump()))


@app.put("/api/posts/{pid}")
def put_post(pid: int, d: PostIn, c: Ctx = C):
    return P.get_post(c.db, c.mode, P.save_post(c.db, c.mode, pid, d.model_dump()))


@app.delete("/api/posts/{pid}")
def del_post(pid: int, c: Ctx = C):
    P.delete_post(c.db, pid)
    return {}


class PlanIn(BaseModel):
    local: str | None


@app.post("/api/targets/{tid}/plan")
def plan(tid: int, d: PlanIn, c: Ctx = C):
    P.plan(c.db, c.mode, tid, d.local, c.tz)
    return {}


class StatusIn(BaseModel):
    status: Literal["draft", "ready", "scheduled", "published"]
    url: str | None = Field(None, max_length=500)


@app.post("/api/targets/{tid}/status")
def status(tid: int, d: StatusIn, c: Ctx = C):
    P.set_status(c.db, c.mode, tid, d.status, d.url)
    return {}


class PostingIn(BaseModel):
    enabled: bool
    confirm: bool = False


@app.post("/api/posting")
def posting(d: PostingIn, c: Ctx = C):
    c.real_only()
    if d.enabled and not d.confirm:
        raise Refused("Confirmez l'activation.", 422)
    D.set_setting(c.db, "posting_enabled", d.enabled)
    return {}


@app.post("/api/targets/{tid}/prepare-send")
def prepare_send(tid: int, c: Ctx = C):
    return sender.prepare(c.db, c.mode, tid)


class SendIn(BaseModel):
    nonce: str
    made_for_kids: bool


@app.post("/api/targets/{tid}/send")
def send(tid: int, d: SendIn, c: Ctx = C):
    sender.send(c.db, c.mode, tid, d.nonce, d.made_for_kids)
    return {}


@app.post("/api/accounts/{aid}/youtube-connect")
def youtube_connect(aid: int, c: Ctx = C):
    c.real_only()
    a = P.need(D.one(c.db, "SELECT * FROM accounts WHERE id=? AND network='youtube'", (aid,)), "Compte YouTube")
    webbrowser.open(sender.connect_url(a["handle"]))
    return {}


class ResolveIn(BaseModel):
    online: bool


@app.post("/api/targets/{tid}/resolve")
def resolve(tid: int, d: ResolveIn, c: Ctx = C):
    P.resolve(c.db, tid, d.online)
    return {}


@app.post("/api/targets/{tid}/open")
def open_upload(tid: int, c: Ctx = C):
    """Ouvre la page d'envoi dans le navigateur habituel et montre le fichier. Ne publie rien."""
    c.real_only()
    t = P.target(c.db, tid)
    m = P.require_no_music(c.db, c.mode, t["post_id"])
    webbrowser.open(P.UPLOAD_URL[t["network"]])
    show(D.media_dir(c.mode) / json.loads(m["files"])[0])
    return {}


def show(path):
    if os.name == "nt":
        subprocess.Popen(f'explorer /select,"{path}"')


@app.get("/api/accounts/{aid}/next-slot")
def next_slot(aid: int, c: Ctx = C):
    s = P.next_slot(c.db, aid, c.tz)
    return {"local": T.to_local(s, c.tz).strftime("%Y-%m-%dT%H:%M") if s else None}


# ---------- bibliothèque ----------
class MediaIn(BaseModel):
    project_id: int | None = None
    kind: Literal["video", "slideshow"]
    format: str
    language: str
    title: str = Field("", max_length=200)
    files: list[str]


class MediaPatch(BaseModel):
    title: str | None = Field(None, max_length=200)
    no_music: bool | None = None


@app.get("/api/media")
def list_media(c: Ctx = C, f: dict = F):
    sql, args = "", []
    for k, col in (("project", "project_id"), ("format", "format"), ("language", "language")):
        if f[k]:
            sql += f" AND m.{col}=?"
            args.append(f[k])
    if f["network"]:
        sql += " AND EXISTS(SELECT 1 FROM posts p JOIN targets t ON t.post_id=p.id JOIN accounts a ON a.id=t.account_id " \
               "WHERE p.media_id=m.id AND a.network=?)"
        args.append(f["network"])
    ms = D.rows(c.db, "SELECT m.*, (SELECT COUNT(*) FROM posts p WHERE p.media_id=m.id) AS uses FROM media m "
                      f"WHERE 1=1{sql} ORDER BY m.id DESC", args)
    return [P.media_out(c.mode, m) for m in ms]


@app.post("/api/media/upload")
async def upload(name: str, request: Request, c: Ctx = C):
    return {"file": await library.receive(c.mode, name, request.stream())}


@app.post("/api/media")
def new_media(d: MediaIn, c: Ctx = C):
    mid = library.create(c.db, c.mode, d.model_dump())
    return P.media_out(c.mode, D.one(c.db, "SELECT * FROM media WHERE id=?", (mid,)))


@app.patch("/api/media/{mid}")
def patch_media(mid: int, d: MediaPatch, c: Ctx = C):
    if d.title is not None:
        c.db.execute("UPDATE media SET title=? WHERE id=?", (d.title.strip() or "Sans titre", mid))
    if d.no_music is not None:
        P.set_no_music(c.db, c.mode, mid, d.no_music)
    return P.media_out(c.mode, P.need(D.one(c.db, "SELECT * FROM media WHERE id=?", (mid,)), "Fichier"))


@app.delete("/api/media/{mid}")
def del_media(mid: int, c: Ctx = C):
    library.delete(c.db, c.mode, mid)
    return {}


@app.get("/api/files/{name}")
def file(name: str, c: Ctx = C):
    p = D.media_dir(c.mode) / library.safe_name(name)
    if not p.is_file():
        raise Refused("Fichier introuvable.", 404)
    return FileResponse(p)


# ---------- réglages ----------
class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)


@app.post("/api/projects")
def new_project(d: ProjectIn, c: Ctx = C):
    if c.db.execute("SELECT 1 FROM projects WHERE name=?", (d.name.strip(),)).fetchone():
        raise Refused("Un projet porte déjà ce nom.")
    return {"id": c.db.execute("INSERT INTO projects(name,created_at) VALUES(?,?)", (d.name.strip(), T.iso(T.now()))).lastrowid}


@app.put("/api/projects/{pid}")
def put_project(pid: int, d: ProjectIn, c: Ctx = C):
    if c.db.execute("SELECT 1 FROM projects WHERE name=? AND id!=?", (d.name.strip(), pid)).fetchone():
        raise Refused("Un projet porte déjà ce nom.")
    c.db.execute("UPDATE projects SET name=? WHERE id=?", (d.name.strip(), pid))
    return {}


@app.delete("/api/projects/{pid}")
def del_project(pid: int, c: Ctx = C):
    if any(c.db.execute(f"SELECT 1 FROM {t} WHERE project_id=?", (pid,)).fetchone() for t in ("accounts", "posts", "media")):
        raise Refused("Ce projet contient encore des comptes, publications ou fichiers.")
    c.db.execute("DELETE FROM projects WHERE id=?", (pid,))
    return {}


class Slot(BaseModel):
    dow: int = Field(ge=0, le=6)
    time: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")


class AccountIn(BaseModel):
    project_id: int
    network: Literal["tiktok", "instagram", "youtube"]
    handle: str = Field(pattern=r"^@?[\w.\-]{2,40}$")
    language: str
    formats: list[Literal["slideshow", "ai_video", "filmed", "gameplay"]]
    slots: list[Slot]
    mine: Literal[True]  # Studio ne lit que vos propres comptes


def account_vals(c, d, aid=None):
    if d.language not in P.LANGS:
        raise Refused("Langue inconnue.", 422)
    P.need(D.one(c.db, "SELECT 1 AS x FROM projects WHERE id=?", (d.project_id,)), "Projet")
    h = d.handle.lstrip("@")
    if c.db.execute("SELECT 1 FROM accounts WHERE network=? AND lower(handle)=lower(?) AND id!=?", (d.network, h, aid or 0)).fetchone():
        raise Refused("Ce compte est déjà dans Studio.")
    slots = sorted({(s.dow, s.time) for s in d.slots})
    return (d.project_id, d.network, h, d.language, json.dumps(d.formats),
            json.dumps([{"dow": a, "time": b} for a, b in slots]))


@app.post("/api/accounts")
def new_account(d: AccountIn, c: Ctx = C):
    return {"id": c.db.execute("INSERT INTO accounts(project_id,network,handle,language,formats,slots,created_at) "
                               "VALUES(?,?,?,?,?,?,?)", account_vals(c, d) + (T.iso(T.now()),)).lastrowid}


@app.put("/api/accounts/{aid}")
def put_account(aid: int, d: AccountIn, c: Ctx = C):
    old = P.need(D.one(c.db, "SELECT * FROM accounts WHERE id=?", (aid,)), "Compte")
    if old["network"] != d.network:
        raise Refused("Le réseau d'un compte ne peut pas changer. Ajoutez un nouveau compte.")
    v = account_vals(c, d, aid)
    with D.tx(c.db):
        c.db.execute("UPDATE accounts SET project_id=?,network=?,handle=?,language=?,formats=?,slots=? WHERE id=?", v + (aid,))
        if old["handle"] != v[2]:
            c.db.execute("UPDATE source_state SET error=NULL, action=NULL WHERE account_id=?", (aid,))
    return {}


@app.delete("/api/accounts/{aid}")
def del_account(aid: int, c: Ctx = C):
    if c.db.execute("SELECT 1 FROM targets WHERE account_id=?", (aid,)).fetchone():
        raise Refused("Des publications utilisent ce compte. Retirez-le d'abord de ces publications.")
    c.db.execute("DELETE FROM accounts WHERE id=?", (aid,))
    return {}


@app.post("/api/accounts/{aid}/sync")
def sync(aid: int, c: Ctx = C):
    c.real_only()
    a = P.need(D.one(c.db, "SELECT * FROM accounts WHERE id=?", (aid,)), "Compte")
    ok = sources.tiktok_test(c.db, a) if a["network"] == "tiktok" else sources.sync(c.db, a)
    if not ok:
        s = D.one(c.db, "SELECT error, action FROM source_state WHERE account_id=?", (aid,))
        raise Refused(f"{s['error']} {s['action'] or ''}".strip(), 502)
    return {"posts": c.db.execute("SELECT COUNT(*) FROM remote_posts WHERE account_id=?", (aid,)).fetchone()[0]}


class ManualIn(BaseModel):
    followers: int | None = Field(None, ge=0)
    url: str | None = Field(None, max_length=500)
    title: str = Field("", max_length=200)
    views: int | None = Field(None, ge=0)
    likes: int | None = Field(None, ge=0)
    comments: int | None = Field(None, ge=0)


@app.post("/api/accounts/{aid}/manual")
def manual(aid: int, d: ManualIn, c: Ctx = C):
    a = P.need(D.one(c.db, "SELECT * FROM accounts WHERE id=?", (aid,)), "Compte")
    posts = []
    if d.url:
        ext = P.external_id(a["network"], d.url.strip())
        if not ext:
            raise Refused("Ce lien ne ressemble pas à une publication de ce réseau.", 422)
        if d.views is None:
            raise Refused("Indiquez le nombre de vues de cette publication.", 422)
        posts = [{"id": ext, "title": d.title, "url": d.url.strip(), "published_at": None, "views": d.views,
                  "likes": d.likes, "comments": d.comments, "shares": None}]
    if d.followers is None and not posts:
        raise Refused("Tapez au moins un chiffre.", 422)
    sources.store(c.db, a, {"posts": posts, "account": {"followers": d.followers, "views": None, "likes": None, "posts": None}}, "manual")
    return {}


@app.post("/api/accounts/{aid}/import")
async def import_export(aid: int, name: str, request: Request, c: Ctx = C):
    a = P.need(D.one(c.db, "SELECT * FROM accounts WHERE id=? AND network='tiktok'", (aid,)), "Compte TikTok")
    raw = b""
    async for ch in request.stream():
        raw += ch
        if len(raw) > 20 * 1024 * 1024:
            raise Refused("Fichier trop gros.", 413)
    rows, skipped = sources.parse_export(name, raw)
    sources.store(c.db, a, {"posts": rows, "account": None}, "import")
    return {"imported": len(rows), "skipped": skipped}


class SettingsIn(BaseModel):
    timezone: str


@app.put("/api/settings")
def put_settings(d: SettingsIn, c: Ctx = C):
    if d.timezone not in available_timezones():
        raise Refused("Fuseau horaire inconnu.", 422)
    ZoneInfo(d.timezone)
    D.set_setting(c.db, "timezone", d.timezone)
    return {}


@app.post("/api/open-env")
def open_env(c: Ctx = C):
    c.real_only()
    if not config.ENV_FILE.exists():
        config.ENV_FILE.write_text((config.ROOT / ".env.example").read_text(encoding="utf-8"), encoding="utf-8")
    subprocess.Popen(["notepad.exe", str(config.ENV_FILE)])
    return {}


class LinkIn(BaseModel):
    url: str


@app.post("/api/open-link")
def open_link(d: LinkIn, c: Ctx = C):
    """Ouvre un lien connu dans le navigateur habituel, jamais dans la fenêtre de Studio."""
    ok = ("https://console.cloud.google.com/", "https://developers.facebook.com/", "https://www.tiktok.com/",
          "https://studio.youtube.com/", "https://www.youtube.com/", "https://www.instagram.com/")
    if not d.url.startswith(ok):
        raise Refused("Lien non autorisé.", 422)
    c.real_only()
    webbrowser.open(d.url)
    return {}


@app.api_route("/api/{rest:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
def unknown(rest: str):
    raise Refused("Adresse inconnue.", 404)


@app.get("/{path:path}")
def front(path: str, request: Request):
    if not path and "state" in request.query_params:  # retour de Google après l'autorisation YouTube
        msg = sender.callback(request.query_params["state"], request.query_params.get("code"))
        return HTMLResponse(f"<!doctype html><html lang=fr><meta charset=utf-8><title>Studio</title>"
                            f"<body style='font:16px system-ui;margin:15vh auto;max-width:32em'>{html.escape(msg)}")
    p = (config.DIST / path).resolve()
    if path and p.is_file() and p.is_relative_to(config.DIST.resolve()):
        return FileResponse(p)
    if not (config.DIST / "index.html").exists():
        return JSONResponse({"detail": "Interface non construite : lancez scripts/installer.ps1"}, 503)
    return FileResponse(config.DIST / "index.html", headers={"Cache-Control": "no-cache"})
