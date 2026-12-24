"""Lecture des chiffres publics ou officiels de SES comptes. Chaque source a son fil : une panne n'arrête pas les autres."""
import csv
import io
import json
import logging
import re
import threading
import time
from datetime import datetime, timedelta

import httpx

from . import config
from . import db as D
from . import timeutil as T
from .posts import Refused, external_id

log = logging.getLogger("studio")
YT = "https://youtube.googleapis.com/youtube/v3"
IG = "https://graph.instagram.com"
IG_VERSION = "v27.0"
TIKTOK_GAP = 30
TIKTOK_LOCK = threading.Lock()


class SourceError(Exception):
    def __init__(self, why, action="", blocked=False):
        super().__init__(why)
        self.action, self.blocked = action, blocked


def client():
    return httpx.Client(timeout=20)


def _json(r, who):
    if r.status_code == 200:
        return r.json()
    try:
        msg = r.json()["error"]["message"]
    except Exception:
        msg = f"code {r.status_code}"
    raise SourceError(f"{who} a refusé la demande : {config.scrub(re.sub('<[^>]+>', '', msg))[:200]}",
                      "Vérifiez la clé dans le fichier .env, puis relancez depuis les réglages.")


def num(x):
    return int(x) if x is not None else None


# ---------- YouTube ----------
def fetch_youtube(acc, http=None):
    key = config.secret("YOUTUBE_API_KEY")
    if not key:
        raise SourceError("La clé YouTube n'est pas encore dans le fichier .env.",
                          "Suivez le guide YouTube dans les réglages.")
    with (http or client()) as c:
        def get(path, **q):
            return _json(c.get(f"{YT}/{path}", params=q, headers={"X-Goog-Api-Key": key}), "YouTube")
        items = get("channels", part="statistics,contentDetails", forHandle=acc["handle"]).get("items")
        if not items:
            raise SourceError("Aucune chaîne YouTube ne porte cet identifiant.", "Corrigez l'identifiant dans les réglages.")
        ch = items[0]
        st = ch["statistics"]
        ids, page = [], None
        while len(ids) < 500:
            q = {"pageToken": page} if page else {}
            try:
                r = get("playlistItems", part="contentDetails", maxResults=50,
                        playlistId=ch["contentDetails"]["relatedPlaylists"]["uploads"], **q)
            except SourceError:
                if num(st.get("videoCount")) == 0:
                    break  # chaîne sans vidéo : la liste des mises en ligne n'existe pas
                raise
            ids += [i["contentDetails"]["videoId"] for i in r["items"]]
            page = r.get("nextPageToken")
            if not page:
                break
        posts = []
        for i in range(0, len(ids), 50):
            for v in get("videos", part="snippet,statistics", id=",".join(ids[i:i + 50]))["items"]:
                s = v.get("statistics", {})
                posts.append({"id": v["id"], "title": v["snippet"]["title"],
                              "url": f"https://www.youtube.com/watch?v={v['id']}",
                              "published_at": v["snippet"]["publishedAt"], "views": num(s.get("viewCount")),
                              "likes": num(s.get("likeCount")), "comments": num(s.get("commentCount")), "shares": None})
    return {"external_id": ch["id"], "posts": posts, "account": {
        "followers": None if st.get("hiddenSubscriberCount") else num(st.get("subscriberCount")),
        "views": num(st.get("viewCount")), "likes": None, "posts": num(st.get("videoCount"))}}


# ---------- Instagram ----------
def fetch_instagram(acc, http=None):
    name = config.ig_token_name(acc["handle"])
    token = config.secret(name)
    if not token:
        raise SourceError(f"Le jeton Instagram ({name}) n'est pas dans le fichier .env.",
                          "Suivez le guide Instagram dans les réglages. Il faut un compte professionnel.")
    head = {"Authorization": f"Bearer {token}"}
    with (http or client()) as c:
        me = _json(c.get(f"{IG}/{IG_VERSION}/me", headers=head,
                         params={"fields": "user_id,username,followers_count,media_count"}), "Instagram")
        if me.get("username", "").lower() != acc["handle"].lower():
            raise SourceError("Ce jeton appartient à un autre compte Instagram.",
                              "Créez le jeton en étant connecté au bon compte.")
        media = _json(c.get(f"{IG}/{IG_VERSION}/me/media", headers=head, params={
            "fields": "id,caption,permalink,timestamp,like_count,comments_count", "limit": 50}), "Instagram")
        posts = []
        for m in media.get("data", []):
            r = c.get(f"{IG}/{IG_VERSION}/{m['id']}/insights", headers=head, params={"metric": "views,shares"})
            ins = {i["name"]: i["values"][0]["value"] for i in r.json().get("data", [])} if r.status_code == 200 else {}
            posts.append({"id": external_id("instagram", m.get("permalink")) or m["id"],
                          "title": (m.get("caption") or "")[:120], "url": m.get("permalink"),
                          "published_at": T.iso(datetime.strptime(m["timestamp"], "%Y-%m-%dT%H:%M:%S%z")),
                          "views": ins.get("views"), "likes": m.get("like_count"),
                          "comments": m.get("comments_count"), "shares": ins.get("shares")})
    return {"external_id": str(me.get("user_id") or me.get("id")), "posts": posts, "account": {
        "followers": me.get("followers_count"), "views": None, "likes": None, "posts": me.get("media_count")}}


def refresh_instagram_token(db, acc, http=None):
    """Un jeton dure 60 jours ; Studio le prolonge une fois par semaine tant qu'il est valable."""
    name = config.ig_token_name(acc["handle"])
    token, key = config.secret(name), f"ig_refresh_{acc['id']}"
    if not token:
        return
    last = D.get_setting(db, key)
    if last and T.now() - T.parse(last) < timedelta(days=7):
        return
    D.set_setting(db, key, T.iso(T.now()))
    if last:
        with (http or client()) as c:
            r = c.get(f"{IG}/refresh_access_token", params={"grant_type": "ig_refresh_token", "access_token": token})
            if r.status_code == 200 and r.json().get("access_token"):
                config.write_secret(name, r.json()["access_token"])


# ---------- TikTok (chiffres publics, sans connexion ni cookies) ----------
def ytdlp_profile(handle):
    import yt_dlp

    class Quiet:
        def debug(self, m): pass
        info = warning = error = debug
    opts = {"quiet": True, "logger": Quiet(), "extract_flat": True, "skip_download": True, "playlistend": 60,
            "extractor_retries": 0, "retries": 0, "socket_timeout": 20, "cachedir": False,
            "cookiefile": None, "cookiesfrombrowser": None}
    with yt_dlp.YoutubeDL(opts) as y:
        return y.extract_info(f"https://www.tiktok.com/@{handle}", download=False)


def fetch_tiktok(acc, reader=None):
    try:
        info = (reader or ytdlp_profile)(acc["handle"])
        entries = list(info.get("entries") or [])
    except Exception as e:
        m = str(e).lower()
        if "does not have any videos posted" in m:  # réponse normale d'un compte encore vide, pas un blocage
            return {"external_id": None, "posts": [], "account": None}
        manual = "Tapez les chiffres à la main ou importez un export TikTok Studio."
        if "private" in m and "secondary" not in m:
            raise SourceError("TikTok indique que ce compte est privé ou n'a pas de vidéo publique.", manual)
        if any(w in m for w in ("getaddrinfo", "resolve", "connection refused", "network is unreachable")):
            raise SourceError("Pas de connexion à TikTok au moment de la lecture.", manual)
        raise SourceError(f"TikTok n'a pas répondu normalement : {config.scrub(e)[:200]}", manual, blocked=True)
    posts = []
    for e in entries:
        if not e or not e.get("id"):
            continue
        ts = e.get("timestamp")
        posts.append({"id": str(e["id"]), "title": e.get("title") or e.get("description") or "",
                      "url": e.get("url") or e.get("webpage_url"),
                      "published_at": T.iso(datetime.fromtimestamp(ts, T.UTC)) if ts else None,
                      "views": e.get("view_count"), "likes": e.get("like_count"),
                      "comments": e.get("comment_count"), "shares": e.get("repost_count")})
    return {"external_id": None, "posts": posts, "account": None}


FETCH = {"youtube": fetch_youtube, "instagram": fetch_instagram, "tiktok": fetch_tiktok}


# ---------- enregistrement ----------
def store(db, acc, data, source, at=None):
    at = at or T.iso(T.now())
    fmts = json.loads(acc["formats"])
    default = fmts[0] if len(fmts) == 1 else None
    with D.tx(db):
        if data.get("external_id"):
            db.execute("UPDATE accounts SET external_id=? WHERE id=?", (data["external_id"], acc["id"]))
        a = data.get("account")
        if a and any(v is not None for v in a.values()):
            db.execute("INSERT INTO account_snapshots(account_id,taken_at,source,followers,views,likes,posts) "
                       "VALUES(?,?,?,?,?,?,?)", (acc["id"], at, source, a["followers"], a["views"], a["likes"], a["posts"]))
        for p in data["posts"]:
            mine = D.one(db, "SELECT p.format FROM targets t JOIN posts p ON p.id=t.post_id "
                             "WHERE t.account_id=? AND t.external_id=?", (acc["id"], p["id"]))
            db.execute("INSERT INTO remote_posts(account_id,external_id,title,url,published_at,format) VALUES(?,?,?,?,?,?) "
                       "ON CONFLICT(account_id,external_id) DO UPDATE SET title=CASE WHEN excluded.title='' THEN title "
                       "ELSE excluded.title END, url=COALESCE(excluded.url,url), "
                       "published_at=COALESCE(excluded.published_at,published_at), format=COALESCE(format,excluded.format)",
                       (acc["id"], p["id"], p["title"], p["url"], p["published_at"], mine["format"] if mine else default))
            rid = db.execute("SELECT id FROM remote_posts WHERE account_id=? AND external_id=?",
                             (acc["id"], p["id"])).fetchone()[0]
            db.execute("INSERT INTO post_snapshots(remote_post_id,taken_at,source,views,likes,comments,shares) "
                       "VALUES(?,?,?,?,?,?,?)", (rid, at, source, p["views"], p["likes"], p["comments"], p["shares"]))


def state(db, aid, **kw):
    with D.tx(db):
        db.execute("INSERT OR IGNORE INTO source_state(account_id) VALUES(?)", (aid,))
        for k, v in kw.items():
            assert k in ("last_try", "last_ok", "error", "action")
            db.execute(f"UPDATE source_state SET {k}=? WHERE account_id=?", (v, aid))


def sync(db, acc, fetch=None):
    now = T.iso(T.now())
    state(db, acc["id"], last_try=now)
    try:
        data = (fetch or FETCH[acc["network"]])(acc)
        store(db, acc, data, acc["network"])
        state(db, acc["id"], last_ok=now, error=None, action=None)
        return True
    except SourceError as e:
        state(db, acc["id"], error=str(e), action=e.action)
        if e.blocked:
            D.set_setting(db, "tiktok_blocked_until", T.iso(T.now() + timedelta(hours=24)))
        return False
    except httpx.HTTPError as e:
        state(db, acc["id"], error="Le réseau n'a pas répondu (connexion coupée ou trop lente).",
              action="Studio réessaiera dans une heure. Vérifiez votre connexion.")
        log.warning("source %s: %s", acc["network"], type(e).__name__)
        return False
    except Exception as e:
        state(db, acc["id"], error="Réponse inattendue du réseau.", action="Studio réessaiera au prochain passage.")
        log.error("source %s: %s %s", acc["network"], type(e).__name__, config.scrub(e))
        return False


def tiktok_block(db):
    b = D.get_setting(db, "tiktok_blocked_until")
    return b if b and T.parse(b) > T.now() else None


def tiktok_due(db, aid, tz):
    s = D.one(db, "SELECT last_try FROM source_state WHERE account_id=?", (aid,))
    return not (s and s["last_try"]) or T.to_local(T.parse(s["last_try"]), tz).date() < T.to_local(T.now(), tz).date()


def tiktok_test(db, acc, fetch=None):
    """Première lecture : une seule demande, un seul compte. Compte comme le passage du jour."""
    tz = D.get_setting(db, "timezone")
    if not TIKTOK_LOCK.acquire(blocking=False):
        raise Refused("Une lecture TikTok est déjà en cours.")
    try:
        b = tiktok_block(db)
        if b:
            raise Refused("TikTok a bloqué une lecture récemment. Studio attend 24 heures avant de réessayer.")
        if not tiktok_due(db, acc["id"], tz):
            raise Refused("Ce compte a déjà été lu aujourd'hui. Un seul passage par jour.")
        ok = sync(db, acc, fetch)
        if ok:
            D.set_setting(db, "tiktok_tested", True)
        return ok
    finally:
        TIKTOK_LOCK.release()


def tiktok_pass(db, fetch=None, sleep=time.sleep):
    if not D.get_setting(db, "tiktok_tested") or not TIKTOK_LOCK.acquire(blocking=False):
        return
    try:
        tz, first = D.get_setting(db, "timezone"), True
        for a in D.rows(db, "SELECT * FROM accounts WHERE network='tiktok' ORDER BY id"):
            if tiktok_block(db):
                return
            if not tiktok_due(db, a["id"], tz):
                continue
            if not first:
                sleep(TIKTOK_GAP)
            first = False
            sync(db, a, fetch)
    finally:
        TIKTOK_LOCK.release()


def run_network(network):
    db = D.connect("real")
    try:
        if network == "tiktok":
            return tiktok_pass(db)
        for a in D.rows(db, "SELECT * FROM accounts WHERE network=?", (network,)):
            if network == "instagram":
                try:
                    refresh_instagram_token(db, a)
                except Exception as e:
                    log.warning("jeton instagram: %s", type(e).__name__)
            sync(db, a)
    except Exception as e:
        log.error("passage %s: %s", network, type(e).__name__)
    finally:
        db.close()


class Scheduler:
    """Un relevé à l'ouverture puis toutes les heures ; un fil par réseau."""
    def __init__(self, every=3600):
        self.stop, self.every = threading.Event(), every

    def start(self):
        for n in FETCH:
            threading.Thread(target=self.loop, args=(n,), daemon=True).start()

    def loop(self, network):
        while not self.stop.is_set():
            run_network(network)
            self.stop.wait(self.every)


# ---------- saisie à la main et export TikTok Studio ----------
COLS = {"url": ("video link", "link", "lien de la vidéo", "lien vidéo", "lien"),
        "title": ("video title", "title", "titre de la vidéo", "titre"),
        "views": ("total views", "video views", "views", "vues totales", "nombre total de vues", "vues"),
        "likes": ("total likes", "likes", "j'aime", "nombre total de j'aime", "mentions j'aime"),
        "comments": ("total comments", "comments", "commentaires", "nombre total de commentaires"),
        "shares": ("total shares", "shares", "partages", "nombre total de partages")}


def whole(s):
    """Nombre entier exact. « 12,3 K » est refusé : ce serait une valeur arrondie."""
    s = re.sub(r"[\s\u00a0\u202f]", "", str(s if s is not None else ""))
    if s in ("", "-", "--"):
        return None
    if re.fullmatch(r"\d+(\.0)?", s):
        return int(float(s))
    if re.fullmatch(r"\d{1,3}([,.]\d{3})+", s):
        return int(re.sub(r"[,.]", "", s))
    raise Refused(f"« {s[:30]} » n'est pas un nombre entier.", 422)


def parse_export(name, raw):
    try:
        if name.lower().endswith(".xlsx"):
            import openpyxl
            ws = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True).active
            table = [list(r) for r in ws.iter_rows(values_only=True)]
        elif name.lower().endswith(".csv"):
            text = raw.decode("utf-8-sig")
            dia = csv.Sniffer().sniff(text[:4000], delimiters=",;\t")
            table = list(csv.reader(io.StringIO(text), dia))
        else:
            raise Refused("Choisissez un fichier .csv ou .xlsx.", 422)
    except Refused:
        raise
    except Exception:
        raise Refused("Ce fichier n'est pas lisible. Exportez-le de nouveau en CSV ou XLSX.", 422)
    if not table:
        raise Refused("Ce fichier est vide.", 422)
    head = [str(h or "").strip().lower().replace("’", "'") for h in table[0]]
    idx = {k: next((head.index(n) for n in names if n in head), None) for k, names in COLS.items()}
    if idx["url"] is None or idx["views"] is None:
        raise Refused("Colonnes « lien de la vidéo » et « vues totales » introuvables. Dans TikTok Studio, "
                      "exportez les données de l'onglet Contenu.", 422)
    out, skipped = [], 0
    for r in table[1:]:
        cell = lambda k: r[idx[k]] if idx[k] is not None and idx[k] < len(r) else None
        url = str(cell("url") or "").strip()
        ext = external_id("tiktok", url)
        if not ext:
            skipped += any(c not in (None, "") for c in r)
            continue
        out.append({"id": ext, "title": str(cell("title") or ""), "url": url, "published_at": None,
                    **{k: whole(cell(k)) for k in ("views", "likes", "comments", "shares")}})
    if not out:
        raise Refused("Aucune vidéo reconnue dans ce fichier.", 422)
    return out, skipped


def problems(db, now=None):
    now = now or T.now()
    out = []
    b = tiktok_block(db)
    accs = D.rows(db, "SELECT a.*, s.last_try, s.last_ok, s.error, s.action FROM accounts a "
                      "LEFT JOIN source_state s ON s.account_id=a.id")
    if b and any(a["network"] == "tiktok" for a in accs):
        out.append({"severity": "amber", "title": "Lecture TikTok en pause", "until": b, "link": "/reglages",
                    "why": "TikTok a refusé une lecture. Studio s'arrête 24 heures pour protéger votre compte.",
                    "fix": "Rien d'urgent. En attendant, tapez les chiffres ou importez un export TikTok Studio."})
    for a in accs:
        who = f"{ {'tiktok':'TikTok','instagram':'Instagram','youtube':'YouTube'}[a['network']] } @{a['handle']}"
        if a["error"]:
            out.append({"severity": "amber", "title": f"Chiffres non lus : {who}", "why": a["error"],
                        "fix": a["action"] or "", "link": "/reglages"})
        elif a["network"] == "tiktok" and not D.get_setting(db, "tiktok_tested") and not b:
            out.append({"severity": "amber", "title": f"Lecture à tester : {who}",
                        "why": "Studio fait d'abord un seul essai sur un seul compte, quand vous le décidez.",
                        "fix": "Dans les réglages, cliquez sur « Tester la lecture ».", "link": "/reglages"})
        elif a["last_ok"] and now - T.parse(a["last_ok"]) > timedelta(hours=48):
            out.append({"severity": "amber", "title": f"Chiffres anciens : {who}", "since": a["last_ok"],
                        "why": "Le dernier relevé réussi a plus de deux jours.",
                        "fix": "Relancez la lecture depuis les réglages.", "link": "/reglages"})
        if not json.loads(a["slots"]):
            out.append({"severity": "amber", "title": f"Aucun horaire : {who}",
                        "why": "Sans horaires habituels, Studio ne peut pas proposer de créneau ni compter les jours prêts.",
                        "fix": "Ajoutez vos jours et heures dans les réglages.", "link": "/reglages"})
    return out
