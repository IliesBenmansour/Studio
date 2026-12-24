import json
from datetime import datetime, timedelta

import pytest
from studio import config, db as D, posts as P, sources as S, stats, timeutil as T

U = T.UTC
dt = lambda *a: datetime(*a, tzinfo=U)
FAR = "2030-06-04T18:00"


# --- sécurité ---
def test_host_and_origin(api):
    assert api.get("/api/ping", headers={"host": "evil.com"}).status_code == 403
    assert api.get("/api/ping", headers={"host": "localhost:8799"}).status_code == 403
    for o in ("http://evil.com", "null", "http://127.0.0.1:1", ""):
        assert api.post("/api/projects", json={"name": "x"}, headers={"origin": o}).status_code == 403
    del api.headers["origin"]
    for m in ("post", "put", "patch", "delete"):
        assert getattr(api, m)("/api/projects/1").status_code == 403


def test_secrets_never_leave(api):
    config.ENV_FILE.write_text("YOUTUBE_API_KEY=SECRET123456\n")
    api.post("/api/accounts", json={"project_id": 1, "network": "youtube", "handle": "moi", "language": "fr", "formats": [], "slots": [], "mine": True})
    for u in ("/api/bootstrap", "/api/health", "/api/home", "/.env", "/../.env", "/%2e%2e/%2e%2e/.env"):
        assert "SECRET123456" not in api.get(u).text
    assert "SECRET123456" not in config.scrub("erreur key=SECRET123456 SECRET123456")


# --- sans musique ---
def test_no_music_rule(api, post):
    p = post(confirmed=False)
    t = p["targets"][0]["id"]
    for path, body in ((f"/api/targets/{t}/status", {"status": "ready"}), (f"/api/targets/{t}/status", {"status": "scheduled"}),
                       (f"/api/targets/{t}/status", {"status": "published"}), (f"/api/targets/{t}/plan", {"local": FAR}),
                       (f"/api/targets/{t}/open", {})):
        r = api.post(path, json=body)
        assert r.status_code == 409 and "Sans musique" in r.json()["detail"]
    assert any("Sans musique" in x["title"] for x in api.get("/api/health").json())
    assert api.patch(f"/api/media/{p['media_id']}", json={"no_music": True}).json()["state"] == "ok"
    assert api.post(f"/api/targets/{t}/status", json={"status": "ready"}).status_code == 200
    api.patch(f"/api/media/{p['media_id']}", json={"no_music": False})
    assert api.get(f"/api/posts/{p['id']}").json()["targets"][0]["status"] == "draft"


def test_no_music_lost_when_file_changes(api, db, post):
    p = post()
    f = D.media_dir("real") / p["media"]["files"][0]
    f.write_bytes(b"autre contenu")
    r = api.post(f"/api/targets/{p['targets'][0]['id']}/status", json={"status": "ready"})
    assert r.status_code == 409 and "changé" in r.json()["detail"]


def test_swapping_media_needs_new_confirmation(api, post, media):
    p = post()
    t = p["targets"][0]["id"]
    api.post(f"/api/targets/{t}/status", json={"status": "ready"})
    body = {k: p[k] for k in ("title", "caption", "script", "format", "language", "ai_content", "project_id")}
    r = api.put(f"/api/posts/{p['id']}", json={**body, "media_id": media(False), "targets": [{"account_id": 1}]})
    assert r.json()["targets"][0]["status"] == "draft"
    assert api.post(f"/api/targets/{t}/status", json={"status": "ready"}).status_code == 409


def test_no_media_refused(api, post):
    p = post(with_media=False)
    assert api.post(f"/api/targets/{p['targets'][0]['id']}/status", json={"status": "ready"}).status_code == 409


# --- parcours manuel ---
def test_manual_flow_and_move(api, post):
    t = post()["targets"][0]["id"]
    st = lambda s: api.post(f"/api/targets/{t}/status", json={"status": s})
    assert st("ready").status_code == 200
    assert st("scheduled").status_code == 409  # pas de date
    assert api.post(f"/api/targets/{t}/plan", json={"local": FAR}).status_code == 200
    assert st("scheduled").status_code == 200
    assert not api.get("/api/home").json()["tasks"]
    api.post(f"/api/targets/{t}/plan", json={"local": "2030-06-06T18:00"})
    assert api.get("/api/home").json()["tasks"][0]["task"] == "move"
    assert api.post(f"/api/targets/{t}/plan", json={"local": "2020-06-06T18:00"}).status_code == 409


# --- fuseaux ---
def test_dst():
    assert T.local_to_utc("2026-07-01T18:00", "Europe/Paris") == dt(2026, 7, 1, 16)
    assert T.local_to_utc("2026-12-24T18:00", "Europe/Paris") == dt(2026, 12, 24, 17)
    with pytest.raises(T.BadLocalTime):
        T.local_to_utc("2027-03-28T02:30", "Europe/Paris")
    assert T.local_to_utc("2026-10-25T02:30", "Europe/Paris") == dt(2026, 10, 25, 0, 30)
    a, b = T.day_bounds(datetime(2026, 10, 25).date(), "Europe/Paris")
    assert b - a == timedelta(hours=25)


def test_slots_across_dst():
    s = P.slot_times([{"dow": 5, "time": "18:00"}], "Europe/Paris", dt(2027, 3, 26), 12)
    assert s == [dt(2027, 3, 27, 17), dt(2027, 4, 3, 16)]


def test_next_slot_and_days_ready(api, db, post):
    now = dt(2030, 6, 3, 8)  # lundi ; créneaux mardi, jeudi, samedi 18 h
    assert P.next_slot(db, 1, "Europe/Paris", now) == dt(2030, 6, 4, 16)
    acc = D.one(db, "SELECT * FROM accounts WHERE id=1")
    assert P.days_ready(db, acc, "Europe/Paris", now) == 0
    t = post()["targets"][0]["id"]
    api.post(f"/api/targets/{t}/plan", json={"local": FAR})
    assert P.next_slot(db, 1, "Europe/Paris", now) == dt(2030, 6, 6, 16)
    assert P.days_ready(db, acc, "Europe/Paris", now) == 0  # brouillon : ne compte pas
    api.post(f"/api/targets/{t}/status", json={"status": "ready"})
    assert P.days_ready(db, acc, "Europe/Paris", now) == 3
    assert P.days_ready(db, {**acc, "slots": "[]"}, "Europe/Paris", now) is None


# --- chiffres ---
def test_gain():
    n = dt(2026, 12, 20)
    d = lambda k: n - timedelta(days=k)
    assert stats.gain([(d(7), 100), (d(0), 150)], d(7), n) == (50, True)
    assert stats.gain([(d(3), 100), (d(0), 150)], d(7), n) == (50, False)       # au moins
    assert stats.gain([(d(30), 10), (d(3), 100), (d(0), 150)], d(7), n) == (50, False)  # base trop vieille ignorée
    assert stats.gain([(d(0), 150)], d(7), n) == (None, False)                  # un seul relevé
    assert stats.gain([(d(9), 1), (d(8), 2)], d(7), n) == (None, False)         # rien de récent : pas zéro
    assert stats.gain([(d(7), 100), (d(3), None), (d(0), 150)], d(7), n) == (50, True)
    assert stats.total([1, None, 2]) == (3, 1) and stats.total([None]) == (None, 1) and stats.total([]) == (None, 0)


def fill(db):
    n = T.now()
    S.store(db, D.one(db, "SELECT * FROM accounts WHERE id=1"), {"posts": [
        {"id": i, "title": i, "url": None, "published_at": None, "views": v, "likes": None, "comments": 0, "shares": 0}
        for i, v in (("a", 100), ("b", 10))], "account": None}, "t", T.iso(n - timedelta(days=7)))
    S.store(db, D.one(db, "SELECT * FROM accounts WHERE id=1"), {"posts": [
        {"id": i, "title": i, "url": None, "published_at": None, "views": v, "likes": None, "comments": 0, "shares": 0}
        for i, v in (("a", 160), ("b", 15), ("c", 1000))], "account": None}, "t", T.iso(n))


def test_totals_and_filters(api, db):
    p2 = api.post("/api/projects", json={"name": "Autre"}).json()["id"]
    a2 = api.post("/api/accounts", json={"project_id": p2, "network": "tiktok", "handle": "autre", "language": "en", "formats": ["gameplay", "filmed"], "slots": [], "mine": True}).json()["id"]
    fill(db)
    S.store(db, D.one(db, "SELECT * FROM accounts WHERE id=?", (a2,)), {"posts": [{"id": "z", "title": "z", "url": None, "published_at": None, "views": 7, "likes": 1, "comments": 0, "shares": 0}], "account": None}, "t")
    s = api.get("/api/stats?period=7").json()
    t = s["totals"]
    assert t["views"] == 160 + 15 + 1000 + 7 == sum(a["views"] or 0 for a in s["accounts"])
    assert t["gain"] == 65 and not t["exact"] and t["gain_missing"] == 2
    assert t["likes"] == 1 and t["likes_missing"] == 3 and t["followers"] is None
    one = api.get("/api/stats?period=7&project=1").json()
    assert one["totals"]["views"] == 1175 and len(one["accounts"]) == 2
    assert api.get("/api/stats?language=en").json()["totals"]["views"] == 7
    assert api.get("/api/stats?network=youtube").json()["totals"]["views"] is None
    g = api.get("/api/stats?format=gameplay").json()
    assert g["totals"]["views"] is None and g["unknown_format"] == 1


def test_daily_needs_consecutive_days():
    n = dt(2026, 12, 20, 12)
    d = lambda k: n - timedelta(days=k)
    r = stats.daily([[(d(4), 10), (d(3), 15), (d(1), 40), (d(0), 41)]], d(4).date(), n.date(), "Europe/Paris")
    assert [x["gain"] for x in r] == [None, 5, None, None, 1]


def test_filter_never_hides_tasks_or_problems(api, post):
    t = post()["targets"][0]["id"]
    api.post(f"/api/targets/{t}/status", json={"status": "ready"})
    post(confirmed=False)
    a, b = api.get("/api/home").json(), api.get("/api/home?network=youtube&language=en&format=gameplay&project=99").json()
    assert a["tasks"] == b["tasks"] != [] and a["problems"] == b["problems"] != []


# --- TikTok : règles de prudence ---
def tk(db, n):
    for i in range(n):
        db.execute("INSERT INTO accounts(project_id,network,handle,language,created_at) VALUES(1,'tiktok',?,'fr','x')", (f"t{i}",))
    return D.rows(db, "SELECT * FROM accounts WHERE network='tiktok' ORDER BY id")


OK = {"posts": [], "account": None}


def test_tiktok_pacing(db):
    a, calls, naps = tk(db, 2), [], []
    f = lambda x: calls.append(x["handle"]) or OK
    S.tiktok_pass(db, f, naps.append)
    assert calls == []  # rien avant l'essai
    assert S.tiktok_test(db, a[0], f)
    S.tiktok_pass(db, f, naps.append)
    assert len(calls) == 3 and naps == [30]
    S.tiktok_pass(db, f, naps.append)
    assert len(calls) == 3  # un seul passage par jour
    with pytest.raises(P.Refused):
        S.tiktok_test(db, a[0], f)


def test_tiktok_stops_at_first_block(db):
    tk(db, 2)
    D.set_setting(db, "tiktok_tested", True)
    calls = []

    def boom(h):
        calls.append(h)
        raise RuntimeError("HTTP Error 403")
    S.tiktok_pass(db, lambda a: S.fetch_tiktok(a, boom), lambda s: None)
    assert len(calls) == 1
    left = T.parse(S.tiktok_block(db)) - T.now()
    assert timedelta(hours=23, minutes=59) < left <= timedelta(hours=24)
    db.execute("UPDATE source_state SET last_try=NULL")
    S.tiktok_pass(db, lambda a: S.fetch_tiktok(a, boom), lambda s: None)
    assert len(calls) == 1


def test_broken_source_isolated(db):
    a = D.one(db, "SELECT * FROM accounts WHERE id=1")

    def boom(_):
        raise ValueError("x")
    assert S.sync(db, a, boom) is False
    assert S.sync(db, a, lambda _: OK) is True


# --- import ---
def test_import(api, db):
    csv = "Video Title;Video link;Total views;Total likes\nA;https://www.tiktok.com/@moi/video/123;1 234;\nTotal;;5;\n"
    r = api.post("/api/accounts/1/import?name=x.csv", content=csv.encode("utf-8-sig"))
    assert r.json() == {"imported": 1, "skipped": 1}
    s = D.one(db, "SELECT * FROM post_snapshots")
    assert s["views"] == 1234 and s["likes"] is None
    bad = csv.replace("1 234", "12,3K")
    assert api.post("/api/accounts/1/import?name=x.csv", content=bad.encode()).status_code == 422
    assert api.post("/api/accounts/1/import?name=x.csv", content=b"a,b\n1,2\n").status_code == 422


# --- démo ---
def test_demo_is_separate(api, db):
    h = {"x-studio-mode": "demo"}
    before = api.get("/api/bootstrap").json()
    d = api.get("/api/bootstrap", headers=h).json()
    assert len(d["accounts"]) == 4 and d["problems"] and d["tasks"]
    api.post("/api/projects", json={"name": "demo only"}, headers=h)
    assert api.get("/api/bootstrap").json() == before
    assert api.post("/api/accounts/1/sync", headers=h).status_code == 409
    assert api.post("/api/targets/1/open", headers=h).status_code == 409


def test_tiktok_empty_account_is_not_a_block(db):
    a = D.rows(db, "SELECT * FROM accounts WHERE network='tiktok'")[0]

    def empty(h):
        raise Exception(f"ERROR: [tiktok:user] {h}: This account does not have any videos posted")
    assert S.tiktok_test(db, a, lambda x: S.fetch_tiktok(x, empty))
    assert S.tiktok_block(db) is None and D.get_setting(db, "tiktok_tested")
    assert db.execute("SELECT count(*) FROM post_snapshots").fetchone()[0] == 0  # aucun chiffre inventé
    with pytest.raises(P.Refused):
        S.tiktok_test(db, a, lambda x: S.fetch_tiktok(x, empty))  # toujours un seul passage par jour


def test_never_read_account_is_unknown_not_zero(db):
    n = lambda: {a["network"]: a["posts"] for a in stats.compute(db, "Europe/Paris", 28, {})["accounts"]}
    assert n() == {"tiktok": None, "instagram": None}
    a = D.rows(db, "SELECT * FROM accounts WHERE network='tiktok'")[0]
    S.sync(db, a, lambda x: {"external_id": None, "posts": [], "account": None})
    assert n() == {"tiktok": 0, "instagram": None}
