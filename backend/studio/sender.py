"""Envoi automatique (YouTube et Reels Instagram). Coupé par défaut.
Règle centrale : une demande qui a PU aboutir n'est jamais refaite. Elle passe « à vérifier »."""
import base64
import hashlib
import json
import logging
import secrets
import threading
import time
from datetime import timedelta
from urllib.parse import urlencode

import httpx

from . import config
from . import db as D
from . import posts as P
from . import timeutil as T
from .posts import Refused, need

log = logging.getLogger("studio")
AUTH, TOKEN = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token"
YT, YT_UP = "https://youtube.googleapis.com/youtube/v3", "https://www.googleapis.com/upload/youtube/v3/videos"
FB = "https://graph.facebook.com/v27.0"
SCOPES = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
NONCES, STATES, ACTIVE, LOCK = {}, {}, set(), threading.Lock()


class Failed(Exception):
    """Refus certain : rien n'a été publié."""


class Uncertain(Exception):
    """On ne sait pas si c'est arrivé."""


def client():
    return httpx.Client(timeout=httpx.Timeout(60, read=600))


def suffix(handle):
    return config.ig_token_name(handle).removeprefix("INSTAGRAM_TOKEN_")


def yt_token_name(handle):
    return "YOUTUBE_REFRESH_TOKEN_" + suffix(handle)


def ig_token_name(handle):
    return "INSTAGRAM_UPLOAD_TOKEN_" + suffix(handle)


def upload_ready(network, handle):
    if network == "youtube":
        return bool(config.secret("YOUTUBE_CLIENT_ID") and config.secret("YOUTUBE_CLIENT_SECRET")
                    and config.secret(yt_token_name(handle)))
    return network == "instagram" and bool(config.secret(ig_token_name(handle)))


# ---------- préparation et confirmation ----------
def check(db, mode, tid):
    if mode != "real":
        raise Refused("Désactivé dans la démo : rien ne sort de votre ordinateur.")
    if not D.get_setting(db, "posting_enabled"):
        raise Refused("L'envoi automatique est coupé. Vous pouvez l'activer dans les réglages.", 403)
    t = P.target(db, tid)
    if t["network"] == "tiktok":
        raise Refused("TikTok se programme à la main.")
    if t["status"] != "ready":
        raise Refused("Marquez d'abord la publication comme prête.")
    if db.execute("SELECT 1 FROM send_attempts WHERE target_id=? AND state IN ('started','done','uncertain')", (tid,)).fetchone():
        raise Refused("Cette publication a déjà été envoyée. Studio ne l'envoie jamais deux fois.")
    m = P.require_no_music(db, mode, t["post_id"])
    if m["kind"] != "video":
        raise Refused("Les diaporamas se programment à la main : l'envoi officiel demande une adresse web publique.")
    if not upload_ready(t["network"], t["handle"]):
        raise Refused("Ce compte n'est pas encore connecté pour l'envoi. Voir les réglages.")
    p = D.one(db, "SELECT * FROM posts WHERE id=?", (t["post_id"],))
    cap = P.effective_caption(db, t)
    if len(cap) > P.CAPTION_MAX[t["network"]]:
        raise Refused("La légende est trop longue pour ce réseau.")
    if t["network"] == "youtube":
        P.check_youtube_title(p["title"])
        if "<" in cap or ">" in cap:
            raise Refused("YouTube refuse les signes < et > dans la description.")
        if not t["scheduled_at"] or T.parse(t["scheduled_at"]) < T.now() + timedelta(minutes=15):
            raise Refused("Choisissez une date au moins 15 minutes plus tard : la vidéo reste privée jusque-là.")
    job = {"target_id": tid, "network": t["network"], "handle": t["handle"], "title": p["title"], "caption": cap,
           "ai": bool(p["ai_content"]), "at": t["scheduled_at"], "file": json.loads(m["files"])[0], "print": m["fingerprint"]}
    return job


def digest(job):
    return hashlib.sha256(json.dumps(job, sort_keys=True).encode()).hexdigest()


def prepare(db, mode, tid):
    job = check(db, mode, tid)
    nonce = secrets.token_urlsafe(24)
    with LOCK:
        for k in [k for k, v in NONCES.items() if v[2] < time.monotonic()]:
            del NONCES[k]
        NONCES[nonce] = (tid, digest(job), time.monotonic() + 300)
    return {"nonce": nonce, **{k: job[k] for k in ("network", "handle", "title", "caption", "ai", "at")}}


def spawn(fn):
    threading.Thread(target=fn, daemon=True).start()


def send(db, mode, tid, nonce, kids):
    with LOCK:
        known = NONCES.pop(nonce, None)  # une confirmation ne sert qu'une fois
    job = check(db, mode, tid)
    if not known or known[0] != tid or known[2] < time.monotonic():
        raise Refused("La confirmation a expiré. Relisez et confirmez de nouveau.")
    if known[1] != digest(job):
        raise Refused("La publication a changé depuis votre confirmation. Relisez et confirmez de nouveau.")
    job["kids"] = kids
    with D.tx(db):
        check(db, mode, tid)
        aid = db.execute("INSERT INTO send_attempts(target_id,state,started_at) VALUES(?,'started',?)",
                         (tid, T.iso(T.now()))).lastrowid
        db.execute("UPDATE targets SET status='sending', send_error=NULL WHERE id=?", (tid,))
    ACTIVE.add(aid)
    spawn(lambda: work(aid, job))


def work(aid, job):
    state, err, rid, url = "uncertain", "Réponse inattendue.", None, None
    try:
        rid, url = (youtube if job["network"] == "youtube" else instagram)(job)
        state, err = "done", None
    except Failed as e:
        state, err = "failed", config.scrub(e)
    except Uncertain as e:
        err = config.scrub(e)
    except Exception as e:
        log.error("envoi: %s", type(e).__name__)
        err = "L'envoi s'est arrêté de façon inattendue."
    db = D.connect("real")
    try:
        now = T.iso(T.now())
        with D.tx(db):
            db.execute("UPDATE send_attempts SET state=?, error=?, remote_id=?, finished_at=? WHERE id=?", (state, err, rid, now, aid))
            if state == "done":
                db.execute("UPDATE targets SET status=?, confirmed_at=?, external_id=?, url=?, needs_reschedule=0 WHERE id=?",
                           ("scheduled" if job["network"] == "youtube" else "published", now, P.external_id(job["network"], url) or rid,
                            url, job["target_id"]))
            else:
                db.execute("UPDATE targets SET status=?, send_error=? WHERE id=?",
                           ("ready" if state == "failed" else "uncertain", err, job["target_id"]))
    finally:
        db.close()
        ACTIVE.discard(aid)


def reason(r):
    try:
        e = r.json().get("error")
        return (e.get("message") if isinstance(e, dict) else r.json().get("error_description") or e) or f"code {r.status_code}"
    except Exception:
        return f"code {r.status_code}"


def safe(fn, what):
    """Étape d'avant publication : si elle échoue, rien n'est en ligne."""
    try:
        r = fn()
    except httpx.HTTPError:
        raise Failed(f"{what} : le réseau n'a pas répondu.")
    if r.status_code >= 400:
        raise Failed(f"{what} : {reason(r)}")
    return r


def path_of(job):
    p = D.media_dir("real") / job["file"]
    if P.fingerprint("real", [job["file"]]) != job["print"]:
        raise Failed("Le fichier a changé depuis votre confirmation.")
    return p


def chunks(p):
    with p.open("rb") as f:
        while b := f.read(1024 * 1024):
            yield b


# ---------- YouTube ----------
def yt_access(c, handle):
    r = safe(lambda: c.post(TOKEN, data={"client_id": config.secret("YOUTUBE_CLIENT_ID"), "client_secret": config.secret("YOUTUBE_CLIENT_SECRET"),
                                         "grant_type": "refresh_token", "refresh_token": config.secret(yt_token_name(handle))}),
             "Connexion YouTube expirée ou refusée, reconnectez le compte")
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def yt_owner(c, head, handle):
    items = safe(lambda: c.get(f"{YT}/channels", params={"part": "snippet", "mine": "true"}, headers=head), "YouTube").json().get("items") or []
    if handle.lower() not in [i["snippet"].get("customUrl", "").lstrip("@").lower() for i in items]:
        raise Failed("La connexion YouTube appartient à une autre chaîne. Reconnectez le bon compte.")


def youtube(job):
    p = path_of(job)
    size = str(p.stat().st_size)
    with client() as c:
        head = yt_access(c, job["handle"])
        yt_owner(c, head, job["handle"])
        meta = {"snippet": {"title": job["title"], "description": job["caption"]},
                "status": {"privacyStatus": "private", "publishAt": job["at"], "selfDeclaredMadeForKids": job["kids"],
                           "containsSyntheticMedia": job["ai"]}}
        r = safe(lambda: c.post(YT_UP, params={"uploadType": "resumable", "part": "snippet,status"}, json=meta,
                                headers={**head, "X-Upload-Content-Length": size, "X-Upload-Content-Type": "application/octet-stream"}), "YouTube")
        loc = r.headers.get("location", "")
        if not loc.startswith("https://") or not httpx.URL(loc).host.endswith(".googleapis.com"):
            raise Failed("YouTube n'a pas ouvert l'envoi.")
        try:
            r = c.put(loc, content=chunks(p), headers={**head, "Content-Length": size, "Content-Type": "application/octet-stream"})
        except httpx.HTTPError:
            raise Uncertain("La connexion s'est coupée pendant l'envoi vers YouTube.")
        if 400 <= r.status_code < 500:
            raise Failed(f"YouTube : {reason(r)}")
        try:
            vid = r.json()["id"] if r.status_code in (200, 201) else None
        except Exception:
            vid = None
        if not vid:
            raise Uncertain("YouTube n'a pas confirmé la réception.")
        return vid, f"https://www.youtube.com/watch?v={vid}"


def connect_url(handle):
    if not (config.secret("YOUTUBE_CLIENT_ID") and config.secret("YOUTUBE_CLIENT_SECRET")):
        raise Refused("Ajoutez d'abord YOUTUBE_CLIENT_ID et YOUTUBE_CLIENT_SECRET dans le fichier .env.")
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(64)
    STATES.clear()
    STATES[state] = (handle, verifier, time.monotonic() + 600)
    ch = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return AUTH + "?" + urlencode({"client_id": config.secret("YOUTUBE_CLIENT_ID"), "redirect_uri": config.origin(), "response_type": "code",
                                   "scope": SCOPES, "state": state, "code_challenge": ch, "code_challenge_method": "S256"})


def callback(state, code):
    known = STATES.pop(state or "", None)
    if not known or known[2] < time.monotonic() or not code:
        return "La connexion a expiré ou a été refusée. Recommencez depuis les réglages de Studio."
    handle, verifier, _ = known
    try:
        with client() as c:
            j = safe(lambda: c.post(TOKEN, data={"client_id": config.secret("YOUTUBE_CLIENT_ID"), "client_secret": config.secret("YOUTUBE_CLIENT_SECRET"),
                                                 "code": code, "code_verifier": verifier, "grant_type": "authorization_code",
                                                 "redirect_uri": config.origin()}), "Google").json()
            yt_owner(c, {"Authorization": "Bearer " + j["access_token"]}, handle)
    except Failed as e:
        return config.scrub(e)
    except KeyError:
        return "Google n'a pas donné l'autorisation attendue. Recommencez."
    if not j.get("refresh_token"):
        return "Google n'a pas donné d'autorisation durable. Recommencez."
    config.write_secret(yt_token_name(handle), j["refresh_token"])
    return "C'est connecté. Vous pouvez fermer cette page et revenir dans Studio."


# ---------- Instagram (Reels, connexion par Facebook, publication immédiate) ----------
def instagram(job, sleep=time.sleep):
    p = path_of(job)
    head = {"Authorization": "Bearer " + config.secret(ig_token_name(job["handle"]))}
    with client() as c:
        pages = safe(lambda: c.get(f"{FB}/me/accounts", params={"fields": "instagram_business_account{id,username}"}, headers=head), "Instagram").json()
        uid = next((x["instagram_business_account"]["id"] for x in pages.get("data", [])
                    if x.get("instagram_business_account", {}).get("username", "").lower() == job["handle"].lower()), None)
        if not uid:
            raise Failed("Ce jeton ne donne pas accès à ce compte Instagram.")
        box = safe(lambda: c.post(f"{FB}/{uid}/media", headers=head, params={"upload_type": "resumable"},
                                  data={"media_type": "REELS", "caption": job["caption"], "is_ai_generated": str(job["ai"]).lower()}), "Instagram").json()
        uri = box.get("uri", "")
        if not uri.startswith("https://rupload.facebook.com/"):
            raise Failed("Instagram n'a pas ouvert l'envoi.")
        safe(lambda: c.post(uri, content=chunks(p), headers={"Authorization": "OAuth " + config.secret(ig_token_name(job["handle"])),
                                                            "offset": "0", "file_size": str(p.stat().st_size),
                                                            "Content-Length": str(p.stat().st_size)}), "Instagram")
        for i in range(6):
            s = safe(lambda: c.get(f"{FB}/{box['id']}", params={"fields": "status_code"}, headers=head), "Instagram").json().get("status_code")
            if s == "FINISHED":
                break
            if s in ("ERROR", "EXPIRED") or i == 5:
                raise Failed("Instagram n'a pas pu préparer la vidéo. Rien n'a été publié.")
            sleep(60)
        # À partir d'ici seulement, la publication peut exister.
        try:
            r = c.post(f"{FB}/{uid}/media_publish", headers=head, data={"creation_id": box["id"]})
        except httpx.HTTPError:
            raise Uncertain("La connexion s'est coupée au moment de publier sur Instagram.")
        if 400 <= r.status_code < 500:
            raise Failed(f"Instagram : {reason(r)}")
        try:
            mid = r.json()["id"]
        except Exception:
            raise Uncertain("Instagram n'a pas confirmé la publication.")
        try:
            url = c.get(f"{FB}/{mid}", params={"fields": "permalink"}, headers=head).json().get("permalink")
        except Exception:
            url = None
        return mid, url
