"""태블릿 기존 앱(0.4.2) [이미지 저장] — PNG 를 10분 맡기고 https 로 받는다(설계서 2026-12-23)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote

import pytest

from foms.platform.request_limits import resolve_body_cap
from tests.domains.test_admin_user_production_part import (  # noqa: F401 — _reset_rate_limits 는 자동 fixture
    _login,
    _make_user,
    _reset_rate_limits,
)
from tests.support.files_paths import image_handoff as store

ROOT = Path(__file__).resolve().parents[2]
URL = "/api/files/image-handoff"
PNG = store.PNG_MAGIC + b"body"


class _FakeRedis:
    def __init__(self):
        self.rows: dict[str, tuple[bytes, int]] = {}

    def set(self, key, value, ex):
        self.rows[key] = (value, ex)

    def get(self, key):
        return self.rows.get(key, (None, 0))[0]


@pytest.fixture
def redis(monkeypatch):
    fake = _FakeRedis()
    monkeypatch.setattr(store, "_client", lambda: fake)
    return fake


def _client(app):
    client = app.test_client()
    _login(client, _make_user(team="PRODUCTION"))
    return client


def _put(client, data=PNG, name="시공일정_2026-12-24.png"):
    return client.post(URL, query_string={"name": name}, data=data, content_type="image/png")


def test_owner_gets_same_bytes_with_korean_name_in_url(app, redis):
    client = _client(app)
    url = _put(client).get_json()["data"]["url"]
    assert unquote(url).endswith("/시공일정_2026-12-24.png")
    for _ in range(2):  # 앱은 화면과 내려받기 도구에서 두 번 부른다
        resp = client.get(url)
        assert resp.status_code == 200 and resp.data == PNG and resp.mimetype == "image/png"
        assert resp.headers["Content-Disposition"] == "attachment" and "no-store" in resp.headers["Cache-Control"]
    assert [ex for _v, ex in redis.rows.values()] == [600]


def test_others_and_expired_and_anonymous_are_refused(app, redis):
    owner = _client(app)
    url = _put(owner).get_json()["data"]["url"]
    assert _client(app).get(url).status_code == 404
    assert app.test_client().get(url).status_code in (302, 401)
    assert _put(app.test_client()).status_code == 401
    redis.rows.clear()
    assert owner.get(url).status_code == 404


def test_bad_body_and_missing_redis(app, redis, monkeypatch):
    client = _client(app)
    assert _put(client, b"<html>").status_code == 400
    assert _put(client, store.PNG_MAGIC + b"0" * store.MAX_BYTES).status_code == 413
    assert _put(client, store.PNG_MAGIC + b"0" * (2 * 1024 * 1024)).status_code == 200  # 1 MiB 기본 상한에 안 걸린다
    monkeypatch.setattr(store, "_client", lambda: None)
    resp = _put(client)
    assert resp.status_code == 503 and resp.get_json()["success"] is False


def test_name_is_cleaned(app, redis):
    url = unquote(_put(_client(app), name='../a/b"<x>.PNG').get_json()["data"]["url"])
    name = url.split("/", 5)[5]
    assert "/" not in name and '"' not in name and "<" not in name and name.endswith(".png")
    assert unquote(_put(_client(app), name="").get_json()["data"]["url"]).endswith("/이미지.png")


def test_body_cap_registered():
    cap = resolve_body_cap(URL)
    assert cap.category == "image_handoff" and cap.max_body_bytes > store.MAX_BYTES


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
@pytest.mark.parametrize("app_version, server", [("0.4.2", True), ("0.3.9", True), ("0.4.3", False), ("0.5.0", False), ("1.0", False), (None, False)])
def test_only_old_tablet_app_goes_through_server(app_version, server):
    src = (ROOT / "static/js/runtime/save-image.js").read_text(encoding="utf-8")
    code = f"""
      global.window = {{ FomsTabletApp: {json.dumps({"app": app_version} if app_version else None)} }};
      const hrefs = [];
      global.document = {{ body: {{ appendChild() {{}}, removeChild() {{}} }}, createElement: () => ({{ click() {{ hrefs.push(this.href); }} }}) }};
      global.setTimeout = () => 0;
      URL.createObjectURL = () => 'blob:x';
      global.fetch = async () => ({{ json: async () => ({{ success: true, data: {{ url: '/api/files/image-handoff/t/a.png' }} }}) }});
      {src}
      window.FomsSaveImage.fromBlob({{}}, 'a.png').then(() => process.stdout.write(hrefs.join()));
    """
    out = subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert out.stdout == ("/api/files/image-handoff/t/a.png" if server else "blob:x"), out.stderr
