"""Publications, bibliothèque, créneaux. La règle « Sans musique » est appliquée ici, côté serveur."""
import json
import re
from datetime import datetime, timedelta

from . import db as D
from . import timeutil as T

FORMATS = ("slideshow", "ai_video", "filmed", "gameplay")
NETWORKS = ("tiktok", "instagram", "youtube")
LANGS = ("fr", "en", "es", "de", "it", "pt", "ar")
CAPTION_MAX = {"tiktok": 2200, "instagram": 2200, "youtube": 5000}
UPLOAD_URL = {"tiktok": "https://www.tiktok.com/tiktokstudio/upload",
              "instagram": "https://www.instagram.com/",
              "youtube": "https://studio.youtube.com/"}
LOCKED = ("scheduled", "sending", "uncertain", "published")
NO_MUSIC = "Cochez d'abord « Sans musique » sur cette vidéo ou ce diaporama."


class Refused(Exception):
    def __init__(self, msg, status=409):
        super().__init__(msg)
        self.status = status


def need(row, what="Élément"):
    if not row:
        raise Refused(f"{what} introuvable.", 404)
    return row


# ---------- bibliothèque ----------
def fingerprint(mode, files):
    """Taille et date des fichiers : si le fichier change, la confirmation ne vaut plus."""
    out = []
    for f in files:
        p = D.media_dir(mode) / f
        if not p.is_file():
            return None
        s = p.stat()
        out.append(f"{f}:{s.st_size}:{s.st_mtime_ns}")
    return "|".join(out)


def media_state(mode, m):
    fp = fingerprint(mode, json.loads(m["files"]))
    if fp is None:
        return "missing"
    if not m["no_music"]:
        return "unconfirmed"
    return "ok" if fp == m["fingerprint"] else "changed"


def require_no_music(db, mode, post_id):
    m = D.one(db, "SELECT m.* FROM posts p JOIN media m ON m.id=p.media_id WHERE p.id=?", (post_id,))
    if not m:
        raise Refused("Ajoutez d'abord une vidéo ou un diaporama.")
    st = media_state(mode, m)
    if st == "missing":
        raise Refused("Le fichier n'est plus dans la bibliothèque. Ajoutez-le de nouveau.")
    if st == "changed":
        raise Refused("Le fichier a changé depuis votre confirmation. Recochez « Sans musique ».")
    if st != "ok":
        raise Refused(NO_MUSIC)
    return m


def set_no_music(db, mode, media_id, value: bool):
    m = need(D.one(db, "SELECT * FROM media WHERE id=?", (media_id,)), "Fichier")
    fp = fingerprint(mode, json.loads(m["files"]))
    if value and fp is None:
        raise Refused("Le fichier n'existe plus.")
    with D.tx(db):
        if not value and db.execute("SELECT 1 FROM targets t JOIN posts p ON p.id=t.post_id "
                                    "WHERE p.media_id=? AND t.status='sending'", (media_id,)).fetchone():
            raise Refused("Un envoi est en cours pour ce fichier.")
        db.execute("UPDATE media SET no_music=?, no_music_at=?, fingerprint=? WHERE id=?",
                   (int(value), T.iso(T.now()) if value else None, fp if value else None, media_id))
        if not value:  # une publication prête redevient un brouillon ; sa date est gardée
            db.execute("UPDATE targets SET status='draft' WHERE status='ready' AND post_id IN "
                       "(SELECT id FROM posts WHERE media_id=?)", (media_id,))


def media_out(mode, m):
    m = dict(m)
    m["files"] = json.loads(m["files"])
    m["state"] = media_state(mode, {**m, "files": json.dumps(m["files"])})
    m.pop("fingerprint")
    m["no_music"] = bool(m["no_music"])
    return m


# ---------- publications ----------
def get_post(db, mode, pid):
    p = need(D.one(db, "SELECT * FROM posts WHERE id=?", (pid,)), "Publication")
    p["ai_content"] = bool(p["ai_content"])
    m = D.one(db, "SELECT * FROM media WHERE id=?", (p["media_id"],)) if p["media_id"] else None
    p["media"] = media_out(mode, m) if m else None
    p["targets"] = D.rows(db, "SELECT t.*, a.network, a.handle FROM targets t JOIN accounts a ON a.id=t.account_id "
                              "WHERE post_id=? ORDER BY a.network, a.handle", (pid,))
    return p


def check_fields(d):
    if d.get("format") not in FORMATS:
        raise Refused("Format inconnu.", 422)
    if d.get("language") not in LANGS:
        raise Refused("Langue inconnue.", 422)


def save_post(db, mode, pid, d):
    """Enregistre un brouillon complet. Les comptes déjà programmés sur le réseau ne sont pas modifiés."""
    check_fields(d)
    now = T.iso(T.now())
    vals = (d.get("project_id"), d.get("media_id"), d["title"].strip(), d["caption"], d["script"],
            d["format"], d["language"], int(d["ai_content"]))
    with D.tx(db):
        if pid is None:
            pid = db.execute("INSERT INTO posts(project_id,media_id,title,caption,script,format,language,ai_content,"
                             "created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)", vals + (now, now)).lastrowid
        else:
            old = need(D.one(db, "SELECT * FROM posts WHERE id=?", (pid,)), "Publication")
            if old["media_id"] != d.get("media_id"):
                if db.execute(f"SELECT 1 FROM targets WHERE post_id=? AND status IN {LOCKED}", (pid,)).fetchone():
                    raise Refused("Cette publication est déjà programmée ou en ligne : son fichier ne peut plus changer.")
                # autre fichier : la confirmation « Sans musique » de l'ancien ne vaut rien pour lui
                db.execute("UPDATE targets SET status='draft' WHERE post_id=? AND status='ready'", (pid,))
            db.execute("UPDATE posts SET project_id=?,media_id=?,title=?,caption=?,script=?,format=?,language=?,"
                       "ai_content=?,updated_at=? WHERE id=?", vals + (now, pid))
        cur = {t["account_id"]: t for t in D.rows(db, "SELECT * FROM targets WHERE post_id=?", (pid,))}
        want = {t["account_id"]: t for t in d["targets"]}
        for aid, t in want.items():
            net = need(D.one(db, "SELECT network FROM accounts WHERE id=?", (aid,)), "Compte")["network"]
            cap = t.get("caption")
            if cap is not None and len(cap) > CAPTION_MAX[net]:
                raise Refused(f"Légende trop longue pour ce réseau ({CAPTION_MAX[net]} caractères maximum).", 422)
            if aid not in cur:
                db.execute("INSERT INTO targets(post_id,account_id,caption) VALUES(?,?,?)", (pid, aid, cap))
            elif cur[aid]["status"] not in LOCKED:
                db.execute("UPDATE targets SET caption=? WHERE id=?", (cap, cur[aid]["id"]))
        for aid, t in cur.items():
            if aid not in want:
                if t["status"] in LOCKED:
                    raise Refused("Ce compte est déjà programmé ou en ligne : il ne peut pas être retiré.")
                db.execute("DELETE FROM targets WHERE id=?", (t["id"],))
    return pid


def delete_post(db, pid):
    with D.tx(db):
        if db.execute("SELECT 1 FROM targets WHERE post_id=? AND status IN ('sending','uncertain','scheduled')",
                      (pid,)).fetchone():
            raise Refused("Cette publication est programmée ou en cours d'envoi. Annulez-la d'abord sur le réseau, "
                          "puis repassez-la en brouillon.")
        if not db.execute("DELETE FROM posts WHERE id=?", (pid,)).rowcount:
            raise Refused("Publication introuvable.", 404)


def effective_caption(db, t):
    if t["caption"] is not None:
        return t["caption"]
    return D.one(db, "SELECT caption FROM posts WHERE id=?", (t["post_id"],))["caption"]


def target(db, tid):
    return need(D.one(db, "SELECT t.*, a.network, a.handle, a.slots FROM targets t "
                          "JOIN accounts a ON a.id=t.account_id WHERE t.id=?", (tid,)), "Publication")


def plan(db, mode, tid, local, tz):
    """Choisit ou déplace la date. Déplacer une publication déjà programmée ne la déplace pas
    sur le réseau : elle redevient « à programmer » avec un rappel."""
    with D.tx(db):
        t = target(db, tid)
        if t["status"] in ("sending", "uncertain", "published"):
            raise Refused("Cette publication est déjà partie : sa date ne peut plus changer.")
        if local is None:
            if t["status"] == "scheduled":
                raise Refused("Elle est programmée sur le réseau. Annulez-la là-bas, puis repassez-la en brouillon.")
            db.execute("UPDATE targets SET scheduled_at=NULL WHERE id=?", (tid,))
            return
        require_no_music(db, mode, t["post_id"])
        when = T.local_to_utc(local, tz)
        if when <= T.now():
            raise Refused("Cette heure est déjà passée.")
        if T.iso(when) == t["scheduled_at"]:
            return
        moved = t["status"] == "scheduled"
        db.execute("UPDATE targets SET scheduled_at=?, send_error=NULL, status=?, needs_reschedule=?, confirmed_at=NULL WHERE id=?",
                   (T.iso(when), "ready" if moved else t["status"],
                    1 if moved or t["needs_reschedule"] else 0, tid))


def set_status(db, mode, tid, status, url=None):
    with D.tx(db):
        t = target(db, tid)
        cur, now = t["status"], T.iso(T.now())
        if cur in ("sending", "uncertain"):
            raise Refused("Un envoi doit d'abord être vérifié (page Santé).")
        if status == "draft":
            if cur == "published":
                raise Refused("Cette publication est déjà en ligne.")
            db.execute("UPDATE targets SET status='draft', send_error=NULL, confirmed_at=NULL, needs_reschedule=0 WHERE id=?", (tid,))
            return
        if cur == "published":
            raise Refused("Cette publication est déjà en ligne.")
        require_no_music(db, mode, t["post_id"])
        if status == "ready":
            if cur == "scheduled":
                raise Refused("Cette publication est déjà programmée.")
            if t["network"] == "youtube":
                check_youtube_title(D.one(db, "SELECT title FROM posts WHERE id=?", (t["post_id"],))["title"])
            db.execute("UPDATE targets SET status='ready', send_error=NULL WHERE id=?", (tid,))
        elif status == "scheduled":
            if cur != "ready":
                raise Refused("Marquez d'abord la publication comme prête.")
            if not t["scheduled_at"]:
                raise Refused("Choisissez d'abord une date et une heure.")
            if T.parse(t["scheduled_at"]) <= T.now():
                raise Refused("Cette heure est passée. Choisissez une nouvelle date.")
            db.execute("UPDATE targets SET status='scheduled', send_error=NULL, needs_reschedule=0, confirmed_at=? WHERE id=?", (now, tid))
        elif status == "published":
            if cur not in ("scheduled", "ready"):
                raise Refused("Marquez d'abord la publication comme prête.")
            ext = external_id(t["network"], url) if url else None
            if url and not ext:
                raise Refused("Ce lien ne ressemble pas à une publication de ce réseau.", 422)
            db.execute("UPDATE targets SET status='published', confirmed_at=?, url=?, external_id=?, "
                       "needs_reschedule=0 WHERE id=?", (now, url, ext, tid))
        else:
            raise Refused("État inconnu.", 422)


def resolve(db, tid, online: bool):
    """Après un envoi interrompu, seule la personne dit si la publication est arrivée."""
    with D.tx(db):
        t = target(db, tid)
        if t["status"] != "uncertain":
            raise Refused("Il n'y a rien à vérifier pour cette publication.")
        now = T.iso(T.now())
        db.execute("UPDATE send_attempts SET state=?, finished_at=? WHERE target_id=? AND state='uncertain'",
                   ("done" if online else "cleared", now, tid))
        db.execute("UPDATE targets SET status=?, send_error=NULL, confirmed_at=? WHERE id=?",
                   ("published" if online else "draft", now if online else None, tid))


def check_youtube_title(title):
    if not title.strip():
        raise Refused("YouTube demande un titre.")
    if len(title) > 100 or "<" in title or ">" in title:
        raise Refused("Titre YouTube : 100 caractères maximum, sans < ni >.")


def external_id(network, url):
    pat = {"tiktok": r"^https://(?:www\.)?tiktok\.com/@[^/]+/(?:video|photo)/(\d+)",
           "youtube": r"^https://(?:www\.|m\.)?(?:youtube\.com/(?:shorts/|watch\?v=)|youtu\.be/)([\w-]{11})",
           "instagram": r"^https://(?:www\.)?instagram\.com/(?:[^/]+/)?(?:p|reel|reels)/([\w-]+)"}[network]
    m = re.match(pat, url or "")
    return m.group(1) if m else None


# ---------- créneaux ----------
def slot_times(slots, tz, start, days):
    """Créneaux habituels en UTC. Une heure qui n'existe pas ce jour-là est ignorée."""
    first = T.to_local(start, tz).date()
    out = []
    for i in range(days):
        day = first + timedelta(days=i)
        for s in slots:
            if s["dow"] == day.weekday():
                try:
                    u = T.local_to_utc(f"{day.isoformat()}T{s['time']}", tz)
                except T.BadLocalTime:
                    continue
                if u > start:
                    out.append(u)
    return sorted(set(out))


def taken(db, account_id):
    return [T.parse(r["scheduled_at"]) for r in D.rows(
        db, "SELECT scheduled_at FROM targets WHERE account_id=? AND scheduled_at IS NOT NULL", (account_id,))]


def next_slot(db, account_id, tz, now=None):
    a = need(D.one(db, "SELECT * FROM accounts WHERE id=?", (account_id,)), "Compte")
    start = (now or T.now()) + timedelta(minutes=20)
    busy = taken(db, account_id)
    for s in slot_times(json.loads(a["slots"]), tz, start, 120):
        if all(abs(s - b) >= timedelta(minutes=30) for b in busy):
            return s
    return None


def days_ready(db, account, tz, now=None):
    """Jours couverts avant le premier créneau habituel sans contenu prêt."""
    now = now or T.now()
    slots = json.loads(account["slots"])
    if not slots:
        return None
    days = [T.to_local(T.parse(r["scheduled_at"]), tz).date() for r in D.rows(
        db, "SELECT scheduled_at FROM targets WHERE account_id=? AND scheduled_at>? "
            "AND status IN ('ready','scheduled')", (account["id"], T.iso(now)))]
    today, covered = T.to_local(now, tz).date(), False
    for s in slot_times(slots, tz, now, 366):
        d = T.to_local(s, tz).date()
        if d not in days:
            return (d - today).days if covered else 0  # rien de prêt : zéro, même si le créneau est loin
        days.remove(d)
        covered = True
    return 366


# ---------- filtres ----------
def where(filters, alias="p", acc="a"):
    """Filtre commun. Jamais utilisé pour les tâches ni les problèmes."""
    sql, args = "", []
    cols = {"project": f"COALESCE({alias}.project_id,{acc}.project_id)", "format": f"{alias}.format",
            "network": f"{acc}.network", "language": f"{alias}.language"}
    for k, col in cols.items():
        if filters.get(k):
            sql += f" AND {col}=?"
            args.append(int(filters[k]) if k == "project" else filters[k])
    return sql, args


ITEM = ("SELECT t.id, t.post_id, t.account_id, t.status, t.scheduled_at, t.needs_reschedule, t.url, "
        "COALESCE(t.caption,p.caption) AS caption, p.title, p.format, p.language, p.media_id, p.ai_content, "
        "a.network, a.handle, COALESCE(p.project_id,a.project_id) AS project_id, m.thumb, m.kind, m.no_music "
        "FROM targets t JOIN posts p ON p.id=t.post_id JOIN accounts a ON a.id=t.account_id "
        "LEFT JOIN media m ON m.id=p.media_id WHERE 1=1")


def items(db, filters, extra="", args=()):
    w, a = where(filters)
    return D.rows(db, f"{ITEM}{w} {extra}", (*a, *args))


# ---------- tâches et problèmes ----------
def tasks(db, tz, now=None):
    now = now or T.now()
    out = []
    for t in items(db, {}, "AND t.status IN ('ready','scheduled') ORDER BY t.scheduled_at IS NULL, t.scheduled_at"):
        past = t["scheduled_at"] and T.parse(t["scheduled_at"]) <= now
        if t["status"] == "scheduled":
            if past:
                out.append({**t, "task": "check"})
        elif not t["scheduled_at"]:
            out.append({**t, "task": "date"})
        elif not past:
            out.append({**t, "task": "move" if t["needs_reschedule"] else "schedule"})
    return out


NET = {"tiktok": "TikTok", "instagram": "Instagram", "youtube": "YouTube"}


def problems(db, mode, now=None):
    now = now or T.now()
    out = []

    def add(sev, title, why, fix, link=None, **kw):
        out.append({"severity": sev, "title": title, "why": why, "fix": fix, "link": link, **kw})

    for t in items(db, {}, "AND t.status IN ('sending','uncertain')"):
        if t["status"] == "uncertain":
            add("red", f"Envoi interrompu : {t['title'] or 'Sans titre'}",
                "Studio ne sait pas si la publication est arrivée. Il ne réessaie jamais seul, pour ne rien publier deux fois.",
                f"Regardez sur {NET[t['network']]} (@{t['handle']}) si elle y est, puis répondez ici.",
                kind="uncertain", target_id=t["id"])
    for t in D.rows(db, "SELECT t.id,t.send_error,t.post_id,p.title FROM targets t JOIN posts p ON p.id=t.post_id "
                        "WHERE t.send_error IS NOT NULL AND t.status NOT IN ('uncertain','published','sending')"):
        add("red", f"Envoi refusé : {t['title'] or 'Sans titre'}", t["send_error"],
            "Rien n'a été publié. Corrigez, puis relancez vous-même.", f"/publication/{t['post_id']}")
    for t in items(db, {}, "AND t.status='ready' AND t.scheduled_at<=?", (T.iso(now),)):
        add("red", f"Heure passée : {t['title'] or 'Sans titre'}",
            f"La publication {NET[t['network']]} (@{t['handle']}) était prête mais vous n'avez pas confirmé sa programmation.",
            "Choisissez une nouvelle date, ou indiquez qu'elle est en ligne.", f"/publication/{t['post_id']}")
    for p in D.rows(db, "SELECT p.id AS post_id, p.title, m.* FROM posts p JOIN media m ON m.id=p.media_id"):
        st = media_state(mode, p)
        if st == "ok":
            continue
        title = p["title"] or "Sans titre"
        live = db.execute("SELECT 1 FROM targets WHERE post_id=? AND status IN ('scheduled','published')",
                          (p["post_id"],)).fetchone()
        if st == "missing":
            if not live:
                add("red", f"Fichier introuvable : {title}", "Le fichier n'est plus dans le dossier de Studio.",
                    "Ajoutez-le de nouveau dans la publication.", f"/publication/{p['post_id']}")
        else:
            add("red" if live else "amber", f"« Sans musique » à confirmer : {title}",
                "Le fichier a changé depuis votre confirmation." if st == "changed" else
                "Vous n'avez pas encore confirmé que ce contenu est sans musique. Studio ne peut pas l'entendre à votre place.",
                "Regardez le fichier avec le son, puis cochez « Sans musique ».", f"/publication/{p['post_id']}")
    return out
