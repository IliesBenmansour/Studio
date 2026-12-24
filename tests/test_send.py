"""Envoi automatique : uniquement avec de faux serveurs. Aucun appel réel n'est possible ici."""
import json

import httpx
import pytest
from studio import config, db as D, posts as P, sender as X, timeutil as T
from studio.app import app
from fastapi.testclient import TestClient

FAR = "2030-06-04T18:00"


class Fake:
    """Faux YouTube et faux Instagram."""
    def __init__(self):
        self.calls, self.put, self.publish, self.owner = [], lambda r: httpx.Response(200, json={"id": "abcdefghijk"}), \
            lambda r: httpx.Response(200, json={"id": "m1"}), "@moi"

    def __call__(self, r):
        u = str(r.url)
        self.calls.append((r.method, u, r.read()))
        if u.startswith(X.TOKEN):
            return httpx.Response(200, json={"access_token": "AT", "refresh_token": "RT-NOUVEAU"})
        if "/channels" in u:
            return httpx.Response(200, json={"items": [{"snippet": {"customUrl": self.owner}}]})
        if u.startswith(X.YT_UP):
            return httpx.Response(200, headers={"location": "https://www.googleapis.com/session"})
        if u.endswith("/session"):
            return self.put(r)
        if "/me/accounts" in u:
            return httpx.Response(200, json={"data": [{"instagram_business_account": {"id": "9", "username": "etsi.fidna"}}]})
        if u.endswith("/9/media_publish"):
            return self.publish(r)
        if "/9/media" in u:
            return httpx.Response(200, json={"id": "box", "uri": "https://rupload.facebook.com/x"})
        if "rupload" in u:
            return httpx.Response(200, json={"success": True})
        if "/box" in u:
            return httpx.Response(200, json={"status_code": "FINISHED"})
        if "/m1" in u:
            return httpx.Response(200, json={"permalink": "https://www.instagram.com/reel/XYZ/"})
        raise AssertionError("appel imprévu " + u)

    def count(self, part):
        return sum(part in u for _, u, _ in self.calls)


@pytest.fixture
def fake(monkeypatch):
    f = Fake()
    monkeypatch.setattr(X, "client", lambda: httpx.Client(transport=httpx.MockTransport(f)))
    monkeypatch.setattr(X, "spawn", lambda fn: fn())
    return f


@pytest.fixture
def yt(api, post):
    config.ENV_FILE.write_text("YOUTUBE_CLIENT_ID=cid-123456\nYOUTUBE_CLIENT_SECRET=sec-123456\nYOUTUBE_REFRESH_TOKEN_MOI=rt-123456\n"
                               "INSTAGRAM_UPLOAD_TOKEN_ETSI_FIDNA=ig-123456\n")
    a = api.post("/api/accounts", json={"project_id": 1, "network": "youtube", "handle": "moi", "language": "fr", "formats": [], "slots": [], "mine": True}).json()["id"]

    def make(account=a, **kw):
        p = post(targets=[{"account_id": account}], ai_content=True, **kw)
        t = p["targets"][0]["id"]
        if kw.get("confirmed", True):
            assert api.post(f"/api/targets/{t}/status", json={"status": "ready"}).status_code == 200
            assert api.post(f"/api/targets/{t}/plan", json={"local": FAR}).status_code == 200
        return p, t
    return make


def on(api):
    assert api.post("/api/posting", json={"enabled": True, "confirm": True}).status_code == 200


def go(api, t):
    r = api.post(f"/api/targets/{t}/prepare-send")
    assert r.status_code == 200, r.text
    return api.post(f"/api/targets/{t}/send", json={"nonce": r.json()["nonce"], "made_for_kids": False})


def test_off_by_default_and_enforced(api, yt, fake):
    _, t = yt()
    assert api.get("/api/bootstrap").json()["posting_enabled"] is False
    assert api.post(f"/api/targets/{t}/prepare-send").status_code == 403
    assert api.post(f"/api/targets/{t}/send", json={"nonce": "x", "made_for_kids": False}).status_code == 403
    assert api.post("/api/posting", json={"enabled": True}).status_code == 422
    on(api)
    n = api.post(f"/api/targets/{t}/prepare-send").json()["nonce"]
    api.post("/api/posting", json={"enabled": False})  # coupé entre la confirmation et l'envoi
    assert api.post(f"/api/targets/{t}/send", json={"nonce": n, "made_for_kids": False}).status_code == 403
    assert fake.calls == []


def test_demo_can_never_send(api, fake):
    h = {"x-studio-mode": "demo"}
    assert api.post("/api/posting", json={"enabled": True, "confirm": True}, headers=h).status_code == 409
    assert api.post("/api/targets/1/prepare-send", headers=h).status_code == 409
    assert fake.calls == []


def test_needs_fresh_confirmation(api, yt, fake):
    p, t = yt()
    on(api)
    send = lambda n: api.post(f"/api/targets/{t}/send", json={"nonce": n, "made_for_kids": False}).status_code
    assert send("inventé") == 409
    n = api.post(f"/api/targets/{t}/prepare-send").json()["nonce"]
    body = {k: p[k] for k in ("title", "script", "format", "language", "ai_content", "project_id", "media_id")}
    api.put(f"/api/posts/{p['id']}", json={**body, "caption": "changée", "targets": [{"account_id": p["targets"][0]["account_id"]}]})
    assert send(n) == 409 and send(n) == 409 and fake.calls == []


def test_no_music_blocks_sending(api, yt, fake):
    p, t = yt()
    on(api)
    n = api.post(f"/api/targets/{t}/prepare-send").json()["nonce"]
    api.patch(f"/api/media/{p['media_id']}", json={"no_music": False})
    assert api.post(f"/api/targets/{t}/send", json={"nonce": n, "made_for_kids": False}).status_code == 409
    assert api.post(f"/api/targets/{t}/prepare-send").status_code == 409 and fake.calls == []


def test_youtube_success_once(api, yt, fake):
    p, t = yt()
    on(api)
    assert go(api, t).status_code == 200
    x = api.get(f"/api/posts/{p['id']}").json()["targets"][0]
    assert x["status"] == "scheduled" and x["external_id"] == "abcdefghijk"
    meta = json.loads(next(b for m, u, b in fake.calls if u.startswith(X.YT_UP)))
    assert meta["status"] == {"privacyStatus": "private", "publishAt": "2030-06-04T16:00:00Z", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    assert api.post(f"/api/targets/{t}/prepare-send").status_code == 409 and fake.count("/session") == 1


@pytest.mark.parametrize("kind", ["cut", "500", "empty"])
def test_interrupted_never_retried(api, yt, fake, kind):
    def put(r):
        if kind == "cut":
            raise httpx.ReadError("coupé")
        return httpx.Response(500) if kind == "500" else httpx.Response(200, text="")
    fake.put = put
    p, t = yt()
    on(api)
    go(api, t)
    assert api.get(f"/api/posts/{p['id']}").json()["targets"][0]["status"] == "uncertain"
    assert any(x.get("kind") == "uncertain" for x in api.get("/api/health").json())
    for path, b in (("prepare-send", {}), ("status", {"status": "ready"}), ("status", {"status": "draft"}), ("plan", {"local": FAR})):
        assert api.post(f"/api/targets/{t}/{path}", json=b).status_code == 409
    assert api.delete(f"/api/posts/{p['id']}").status_code == 409
    with TestClient(app, base_url=str(api.base_url), headers={"origin": config.origin()}):
        pass  # un redémarrage ne relance rien
    assert fake.count("/session") == 1
    assert api.post(f"/api/targets/{t}/resolve", json={"online": False}).status_code == 200
    assert api.get(f"/api/posts/{p['id']}").json()["targets"][0]["status"] == "draft"


def test_crash_becomes_uncertain(api, db, yt):
    p, t = yt()
    db.execute("INSERT INTO send_attempts(target_id,state,started_at) VALUES(?,'started','x')", (t,))
    db.execute("UPDATE targets SET status='sending' WHERE id=?", (t,))
    with TestClient(app, base_url=str(api.base_url)) as again:
        assert again.get(f"/api/posts/{p['id']}").json()["targets"][0]["status"] == "uncertain"
    import sqlite3
    with pytest.raises(sqlite3.IntegrityError):  # verrou dans la base elle-même
        db.execute("INSERT INTO send_attempts(target_id,state,started_at) VALUES(?,'started','x')", (t,))


def test_clear_refusal_can_be_fixed(api, yt, fake):
    fake.put = lambda r: httpx.Response(400, json={"error": {"message": "titre refusé key=rt-123456"}})
    p, t = yt()
    on(api)
    go(api, t)
    x = api.get(f"/api/posts/{p['id']}").json()["targets"][0]
    assert x["status"] == "ready" and "titre refusé" in x["send_error"] and "rt-123456" not in x["send_error"]


def test_wrong_channel(api, yt, fake):
    fake.owner = "@quelquun"
    p, t = yt()
    on(api)
    go(api, t)
    assert "autre chaîne" in api.get(f"/api/posts/{p['id']}").json()["targets"][0]["send_error"]
    assert fake.count(X.YT_UP) == 0


def test_instagram(api, yt, fake):
    p, t = yt(account=2)
    on(api)
    go(api, t)
    x = api.get(f"/api/posts/{p['id']}").json()["targets"][0]
    assert x["status"] == "published" and x["external_id"] == "XYZ"

    def cut(r):
        raise httpx.ReadTimeout("coupé")
    fake.publish = cut
    p, t = yt(account=2)
    go(api, t)
    assert api.get(f"/api/posts/{p['id']}").json()["targets"][0]["status"] == "uncertain" and fake.count("media_publish") == 2


def test_tiktok_never_automatic(api, yt, fake):
    _, t = yt(account=1)
    on(api)
    assert api.post(f"/api/targets/{t}/prepare-send").status_code == 409


def test_youtube_login(api, yt, fake):
    from urllib.parse import parse_qs, urlparse
    q = parse_qs(urlparse(X.connect_url("moi")).query)
    assert q["redirect_uri"] == ["http://127.0.0.1:8799"] and q["code_challenge_method"] == ["S256"]
    assert "expiré" in api.get("/?state=faux&code=x").text
    X.connect_url("moi")
    st = next(iter(X.STATES))
    r = api.get(f"/?state={st}&code=abc")
    assert "connecté" in r.text and "RT-NOUVEAU" not in r.text
    assert config.secret("YOUTUBE_REFRESH_TOKEN_MOI") == "RT-NOUVEAU"
    assert "expiré" in api.get(f"/?state={st}&code=abc").text
