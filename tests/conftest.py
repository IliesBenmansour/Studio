import os
import sys
import tempfile
from pathlib import Path

tmp = tempfile.mkdtemp(prefix="studio-test-", dir=Path(__file__).resolve().parents[1] / "data")
os.environ.update(STUDIO_DATA=tmp, STUDIO_ENV=str(Path(tmp) / ".env"), STUDIO_NO_SYNC="1", STUDIO_PORT="8799")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

import atexit  # noqa: E402
import json  # noqa: E402
import shutil  # noqa: E402

atexit.register(shutil.rmtree, tmp, True)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from studio import config, db as D, timeutil as T  # noqa: E402
from studio.app import app  # noqa: E402

BASE = "http://127.0.0.1:8799"


@pytest.fixture
def api(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path / "data")
    monkeypatch.setattr(config, "ENV_FILE", tmp_path / ".env")
    import webbrowser
    monkeypatch.setattr(webbrowser, "open", lambda *a: pytest.fail("aucun navigateur pendant les tests"))
    with TestClient(app, base_url=BASE, headers={"origin": BASE}) as c:
        yield c


@pytest.fixture
def db(api):
    d = D.connect("real")
    yield d
    d.close()


@pytest.fixture
def media(db):
    def make(confirmed=False):
        import uuid
        fn = uuid.uuid4().hex + ".mp4"
        (D.media_dir("real") / fn).write_bytes(b"fake")
        mid = db.execute("INSERT INTO media(kind,format,language,title,files,created_at) VALUES('video','ai_video','fr','V',?,?)",
                         (json.dumps([fn]), T.iso(T.now()))).lastrowid
        if confirmed:
            from studio.posts import set_no_music
            set_no_music(db, "real", mid, True)
        return mid
    return make


@pytest.fixture
def post(api, media):
    def make(confirmed=True, with_media=True, **kw):
        body = {"title": "Test", "caption": "Salut", "format": "ai_video", "language": "fr", "project_id": 1,
                "media_id": media(confirmed) if with_media else None, "targets": [{"account_id": 1}], **kw}
        r = api.post("/api/posts", json=body)
        assert r.status_code == 200, r.text
        return r.json()
    return make
