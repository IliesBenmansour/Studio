"""Contenu de départ réel (projet, compte et idées) et base de démonstration, toujours séparée."""
import json
import random
import shutil
import subprocess
from datetime import timedelta

from . import db as D
from . import timeutil as T
from .library import NOWIN
from .posts import fingerprint, slot_times

SLOTS = [{"dow": d, "time": "18:00"} for d in (1, 3, 5)]
IDEAS = [
    ("Et si la Lune disparaissait ?",
     "Et si la Lune disparaissait cette nuit ? Votre avis en commentaire.\n\n#etsi #lune #espace #science",
     "Accroche : Ce soir, la Lune disparaît. Que se passe-t-il ?\n\n"
     "1. Les nuits deviennent beaucoup plus sombres. On voit bien mieux les étoiles.\n"
     "2. Les marées ne s'arrêtent pas, mais elles sont bien plus faibles : il ne reste que l'effet du Soleil.\n"
     "3. Les animaux qui se repèrent à la lumière de la Lune sont perdus.\n"
     "4. Sur des millions d'années, l'axe de la Terre pourrait pencher beaucoup plus, et les saisons changer.\n\n"
     "Fin : Et vous, qu'est-ce qui vous manquerait en premier ?"),
    ("Et si Internet s'arrêtait pendant 24 heures ?",
     "24 heures sans Internet : vous tenez combien de temps ?\n\n#etsi #internet #science",
     "Accroche : Il est 8 h. Internet vient de s'arrêter. Partout.\n\n"
     "8 h : les messages ne partent plus. On croit d'abord à une panne de téléphone.\n"
     "10 h : beaucoup de paiements par carte sont refusés. Les gens cherchent des billets.\n"
     "14 h : les livraisons et les transports prennent du retard, car leurs outils sont en ligne.\n"
     "20 h : on rallume la radio pour savoir ce qui se passe.\n\n"
     "Fin : Demain à 8 h, tout revient. Première chose que vous faites ?"),
    ("Une journée dans la Rome antique",
     "Vous vous réveillez à Rome, il y a 1 900 ans. Bonne journée.\n\n#etsi #rome #histoire",
     "Accroche : Vous ouvrez les yeux. Vous êtes à Rome, il y a 1 900 ans.\n\n"
     "Matin : vous vivez dans un petit appartement en hauteur, dans un immeuble appelé insula. Pas de cuisine, ou presque.\n"
     "Midi : vous mangez au comptoir, dans la rue.\n"
     "Après-midi : direction les thermes. On s'y lave, on y discute, on y fait des affaires.\n"
     "Nuit : les rues sont noires, et les chariots de livraison font un bruit terrible.\n\n"
     "Fin : Vous restez une semaine, ou vous rentrez tout de suite ?"),
    ("À quoi ressemblerait Paris sous l'eau ?",
     "Paris sous l'eau : image de fiction créée avec l'IA.\n\n#etsi #paris #fiction",
     "Accroche : Imaginez Paris, cent mètres sous la surface.\n\n"
     "1. On descend le long de la tour Eiffel. Son sommet dépasse encore de l'eau.\n"
     "2. Des bancs de poissons traversent l'Arc de triomphe.\n"
     "3. Le métro est devenu un immense réseau de grottes.\n"
     "4. Au Louvre, la pyramide de verre brille au fond.\n\n"
     "Fin : C'est une fiction. Quelle ville voulez-vous voir ensuite ?"),
]


def real(db):
    if D.get_setting(db, "seeded"):
        return
    now = T.iso(T.now())
    with D.tx(db):
        pid = db.execute("INSERT INTO projects(name,created_at) VALUES('Et si… ?',?)", (now,)).lastrowid
        aids = [db.execute("INSERT INTO accounts(project_id,network,handle,language,formats,slots,created_at) "
                           "VALUES(?,?,'etsi.fidna','fr','[\"ai_video\"]',?,?)",
                           (pid, net, json.dumps(SLOTS), now)).lastrowid for net in ("tiktok", "instagram")]
        for t, c, s in IDEAS:
            x = db.execute("INSERT INTO posts(project_id,title,caption,script,format,language,ai_content,created_at,updated_at)"
                           " VALUES(?,?,?,?,'ai_video','fr',1,?,?)", (pid, t, c, s, now, now)).lastrowid
            db.executemany("INSERT INTO targets(post_id,account_id) VALUES(?,?)", [(x, a) for a in aids])
        D.set_setting(db, "seeded", True)


def demo(force=False):
    """Recrée la démo si elle date d'un autre jour, pour que ses dates restent logiques."""
    db = D.connect("demo")
    now = T.now()
    today = T.to_local(now, "Europe/Paris").date().isoformat()
    if D.get_setting(db, "demo_day") == today and not force:
        return db
    rnd = random.Random(7)
    with D.tx(db):
        for t in ("send_attempts", "targets", "posts", "media", "remote_posts", "account_snapshots", "post_snapshots",
                  "source_state", "accounts", "projects", "settings"):
            db.execute(f"DELETE FROM {t}")
        for f in D.media_dir("demo").iterdir():
            f.unlink()
        n = T.iso(now)
        pr = [db.execute("INSERT INTO projects(name,created_at) VALUES(?,?)", (x, n)).lastrowid
              for x in ("Et si… ? (démo)", "Atelier pixel (démo)")]
        acc = []
        for p, net, h, l, f, days in ((pr[0], "tiktok", "demo.etsi", "fr", ["ai_video"], (1, 3, 5)),
                                      (pr[0], "youtube", "demo.etsi", "fr", ["ai_video"], (1, 5)),
                                      (pr[0], "instagram", "demo.etsi", "fr", ["ai_video", "slideshow"], (3, 6)),
                                      (pr[1], "tiktok", "demo.pixel", "en", ["gameplay"], (0, 2, 4))):
            slots = [{"dow": d, "time": "18:00" if p == pr[0] else "20:30"} for d in days]
            acc.append({"id": db.execute("INSERT INTO accounts(project_id,network,handle,language,formats,slots,created_at)"
                        " VALUES(?,?,?,?,?,?,?)", (p, net, h, l, json.dumps(f), json.dumps(slots), n)).lastrowid,
                        "p": p, "net": net, "l": l, "f": f, "slots": slots})
        titles = {pr[0]: ["Et si la Lune disparaissait ?", "Et si la nuit durait 48 heures ?", "Une journée à Rome",
                          "Et si les océans gelaient ?", "Paris dans 1 000 ans", "Et si le Soleil était bleu ?"],
                  pr[1]: ["I built a tiny castle", "This bug broke my game", "Speedrun: one room", "Designing a boss in 60 s"]}
        colors = {pr[0]: ("0x28323c", "0x3a4a50", "0x4d4438", "0x35403a", "0x443a40", "0x2f3b4d"),
                  pr[1]: ("0x3b3f34", "0x4a3d34", "0x33424a", "0x42424a")}
        media = {}
        for p in pr:
            for i, t in enumerate(titles[p]):
                files, kind = [], "slideshow" if p == pr[0] and i == 4 else "video"
                if shutil.which("ffmpeg"):
                    src = (f"color=c={colors[p][i]}:s=540x960:d=3,drawbox=x=70:y={300 + i * 30}:w=400:h=6:color=white@0.5:t=fill,"
                           f"drawbox=x=70:y={340 + i * 30}:w={240 + i * 20}:h=6:color=white@0.25:t=fill")
                    fn = f"{rnd.getrandbits(128):032x}." + ("jpg" if kind == "slideshow" else "mp4")
                    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src]
                    cmd += ["-frames:v", "1"] if kind == "slideshow" else ["-pix_fmt", "yuv420p"]
                    subprocess.run(cmd + [str(D.media_dir("demo") / fn)], capture_output=True, creationflags=NOWIN)
                    th = f"{rnd.getrandbits(128):032x}.jpg"
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(D.media_dir("demo") / fn), "-frames:v", "1",
                                    str(D.media_dir("demo") / th)], capture_output=True, creationflags=NOWIN)
                    files = [fn]
                else:
                    th = None
                ok = files and not (p == pr[0] and i == 5)
                mid = db.execute("INSERT INTO media(project_id,kind,format,language,title,files,duration,width,height,thumb,"
                                 "no_music,no_music_at,fingerprint,created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                 (p, kind, "slideshow" if kind == "slideshow" else ("ai_video" if p == pr[0] else "gameplay"),
                                  "fr" if p == pr[0] else "en", t, json.dumps(files), 3 if kind == "video" else None, 540, 960,
                                  th, int(bool(ok)), n if ok else None, fingerprint("demo", files) if ok else None, n)).lastrowid
                media[(p, i)] = mid
        # planning : passé en ligne, futur programmé ou prêt
        def post(p, i, targets, cap=None):
            m = D.one(db, "SELECT * FROM media WHERE id=?", (media[(p, i)],))
            t = titles[p][i]
            x = db.execute("INSERT INTO posts(project_id,media_id,title,caption,format,language,ai_content,created_at,updated_at)"
                           " VALUES(?,?,?,?,?,?,?,?,?)", (p, m["id"], t, cap or f"{t}\n\n#demo", m["format"], m["language"],
                                                         int(p == pr[0]), n, n)).lastrowid
            for a, st, when in targets:
                db.execute("INSERT INTO targets(post_id,account_id,status,scheduled_at,confirmed_at) VALUES(?,?,?,?,?)",
                           (x, a["id"], st, T.iso(when) if when else None, n if st in ("scheduled", "published") else None))
        up = {a["id"]: slot_times(a["slots"], "Europe/Paris", now, 40) for a in acc}
        soon = now + timedelta(hours=26)
        post(pr[0], 0, [(acc[0], "scheduled", up[acc[0]["id"]][0]), (acc[1], "ready", up[acc[1]["id"]][0]),
                        (acc[2], "ready", up[acc[2]["id"]][0])])
        post(pr[0], 1, [(acc[0], "ready", up[acc[0]["id"]][1]), (acc[1], "scheduled", up[acc[1]["id"]][1])])
        post(pr[0], 2, [(acc[0], "ready", None)])
        post(pr[0], 3, [(acc[0], "ready", now - timedelta(hours=5))])
        post(pr[0], 4, [(acc[2], "scheduled", soon)])
        post(pr[0], 5, [(acc[0], "draft", None)])
        post(pr[1], 0, [(acc[3], "scheduled", up[acc[3]["id"]][0])])
        post(pr[1], 1, [(acc[3], "ready", up[acc[3]["id"]][1])])
        post(pr[1], 2, [(acc[3], "scheduled", now - timedelta(hours=3))])
        post(pr[1], 3, [(acc[3], "draft", None)])
        for a in acc:
            base = {"tiktok": 900, "youtube": 420, "instagram": 260}[a["net"]]
            fol = rnd.randint(300, 2400)
            for d in range(100, -1, -1):
                fol += rnd.randint(0, 9)
                db.execute("INSERT INTO account_snapshots(account_id,taken_at,source,followers) VALUES(?,?,'demo',?)",
                           (a["id"], T.iso(now - timedelta(days=d, minutes=3)), None if a["net"] == "tiktok" and d < 0 else fol))
            for k in range(14):
                age = 3 + k * 7 + rnd.randint(0, 3)
                pub = now - timedelta(days=age)
                t = titles[a["p"]][k % len(titles[a["p"]])] + (f" #{k // len(titles[a['p']]) + 1}" if k >= len(titles[a["p"]]) else "")
                r = db.execute("INSERT INTO remote_posts(account_id,external_id,title,url,published_at,format) VALUES(?,?,?,NULL,?,?)",
                               (a["id"], f"demo{a['id']}-{k}", t, T.iso(pub), a["f"][k % len(a["f"])])).lastrowid
                peak, v = base * rnd.uniform(.4, 4), 0
                for d in range(min(age, 100), -1, -1):
                    v += int(peak * (0.72 ** min(age - d, 14)) * rnd.uniform(.6, 1.3)) + rnd.randint(0, 6)
                    db.execute("INSERT INTO post_snapshots(remote_post_id,taken_at,source,views,likes,comments,shares) "
                               "VALUES(?,?,'demo',?,?,?,?)", (r, T.iso(now - timedelta(days=d, minutes=3)), v, v // 17, v // 210,
                                                             None if a["net"] == "youtube" else v // 160))
            err = ("Exemple de panne : le jeton Instagram de démonstration a expiré.", "En réel, vous recréez le jeton avec le guide.") \
                if a["net"] == "instagram" else (None, None)
            db.execute("INSERT INTO source_state VALUES(?,?,?,?,?)", (a["id"], n, n, *err))
        D.set_setting(db, "tiktok_tested", True)
        D.set_setting(db, "demo_day", today)
    return db
