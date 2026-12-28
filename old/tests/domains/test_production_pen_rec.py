"""생산 태블릿 펜 점 단위 녹화 받기 — ``/api/production/pen-rec`` (2026-12-20).

- 허용: 환경변수 계정 목록(비면 아무도 못 씀) · 끝 날짜(2027-01-31) · 생산 화면 권한. 아니면 403 ``NOT_ALLOWED``.
- 좋은 조각은 받은 gz 그대로 정해진 key 에 저장. 나쁜 줄 · 폭탄 · 나쁜 base64 · seq>=total 은 400 ``BAD_REC`` 이고 저장하지 않는다.
- 저장 실패 503 · 1분 60번 넘으면 429 · 첫 조각(seq 0)에서만 30일 지난 폴더 정리(정리가 실패해도 받기는 성공).
되돌리면 실패: 검사 없이 저장 · 풀린 크기 상한 없음 · 받은 gz 를 다시 압축해 저장. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import base64
import gzip
import json
import logging
from datetime import date, timedelta
from pathlib import Path

import pytest

from tests.support.production_marks_paths import forget_pen_counts, module
from tests.support.production_pen_pair import count_the_same, send_to_both
from tests.domains.test_admin_user_production_part import (  # noqa: F401 — _reset_rate_limits 는 자동 fixture
    _login,
    _make_user,
    _reset_rate_limits,
)

pen_rec = module("pen_rec")
ROOT = Path(__file__).resolve().parents[2]
URL = "/api/production/pen-rec"
STATE = "/api/production/pen-rec/state"
ENDPOINT = "production_pen_rec.api_production_pen_rec"
SID = "abcdef123456"
#: 녹화를 받는 기간 안의 하루. 진짜 오늘을 쓰면 기간이 끝난 다음 날부터 시험이 모두 깨진다.
TODAY = date(2026, 12, 20)
GOOD_TEXT = "D,100,200,5\nM,101,201,6\nU,102,202\n"


class FakeStorage:
    """저장소 대역 — 올린 것과 지운 접두어를 기억한다."""

    def __init__(self, put_ok: bool = True, delete_error: Exception | None = None):
        self.put_ok, self.delete_error = put_ok, delete_error
        self.puts: list[tuple[str, bytes, str]] = []
        self.deleted: list[str] = []

    def put_private_bytes(self, key, data, content_type):
        self.puts.append((key, data, content_type))
        return self.put_ok

    def delete_prefix(self, prefix):
        if self.delete_error:
            raise self.delete_error
        self.deleted.append(prefix)
        return 0


@pytest.fixture(autouse=True)
def _fresh_state(monkeypatch):
    forget_pen_counts("pen_rec")
    monkeypatch.delenv("FOMS_PEN_REC_USER_IDS", raising=False)
    monkeypatch.setattr(pen_rec, "get_today_kst", lambda: TODAY)
    yield
    forget_pen_counts("pen_rec")


@pytest.fixture
def store(monkeypatch):
    fake = FakeStorage()
    monkeypatch.setattr(pen_rec, "get_storage", lambda: fake)
    return fake


def _client(app, uid: int):
    client = app.test_client()
    _login(client, uid)
    return client


def _allow(monkeypatch, *uids: int):
    monkeypatch.setenv("FOMS_PEN_REC_USER_IDS", ",".join(str(u) for u in uids))


def _gz(text: str | bytes) -> bytes:
    return gzip.compress(text.encode("ascii") if isinstance(text, str) else text)


def _body(text: str | bytes = GOOD_TEXT, **over):
    body = {"sid": SID, "seq": 0, "total": 3, "rows": 3, "dev": "ipad-1.x",
            "gz": base64.b64encode(_gz(text)).decode("ascii")}
    body.update(over)
    return body


def _rec_lines(caplog) -> list[str]:
    return [r.getMessage() for r in caplog.records if r.name == "foms.pen_rec"]


def test_state_and_post_gates(app, monkeypatch, store):
    assert app.test_client().post(URL, json=_body()).status_code == 401
    assert app.test_client().get(STATE).get_json()["data"]["allowed"] is False
    uid = _make_user(team="PRODUCTION")
    resp = _client(app, uid).post(URL, json=_body())  # 환경변수 비어 있음
    assert resp.status_code == 403 and resp.get_json()["data"]["code"] == "NOT_ALLOWED"
    assert _client(app, uid).get(STATE).get_json() == {"success": True, "data": {"allowed": False, "until": "2027-01-31"}, "error": None}
    _allow(monkeypatch, uid + 1000)  # 목록에 없는 계정
    assert _client(app, uid).post(URL, json=_body()).status_code == 403
    _allow(monkeypatch, uid)
    outsider = _make_user(team="FOO")  # 목록에 있어도 생산 화면을 못 보면 안 된다
    _allow(monkeypatch, uid, outsider)
    assert _client(app, outsider).post(URL, json=_body()).status_code == 403
    assert _client(app, uid).get(STATE).get_json()["data"]["allowed"] is True
    assert _client(app, uid).post(URL, json=_body()).status_code == 200
    assert len(store.puts) == 1  # 막힌 요청은 저장하지 않았다


def test_after_end_date_not_allowed(app, monkeypatch, store):
    uid = _make_user(team="PRODUCTION")
    _allow(monkeypatch, uid)
    monkeypatch.setattr(pen_rec, "get_today_kst", lambda: date(2027, 2, 1))
    assert _client(app, uid).get(STATE).get_json()["data"]["allowed"] is False
    assert _client(app, uid).post(URL, json=_body()).status_code == 403
    monkeypatch.setattr(pen_rec, "get_today_kst", lambda: date(2027, 1, 31))  # 끝 날짜 당일은 된다
    assert _client(app, uid).post(URL, json=_body()).status_code == 200
    assert store.puts[0][0].startswith("diag/pen-rec/2027-01-31/")


def test_good_chunk_is_stored_unchanged_with_exact_key(app, monkeypatch, store, caplog):
    uid = _make_user(team="PRODUCTION")
    _allow(monkeypatch, uid)
    body = _body(seq=2, rows=3)
    with caplog.at_level(logging.INFO, logger="foms.pen_rec"):
        resp = _client(app, uid).post(URL, json=body)
    assert resp.status_code == 200 and resp.get_json() == {"success": True, "data": {"seq": 2}, "error": None}
    key, data, ctype = store.puts[0]
    assert key == f"diag/pen-rec/{TODAY.isoformat()}/{uid}-{SID}/002.csv.gz"
    assert data == base64.b64decode(body["gz"]) and ctype == "application/gzip"
    lines = _rec_lines(caplog)
    assert len(lines) == 1 and lines[0].startswith("foms_pen_rec") and f"user={uid}" in lines[0] and "D,100" not in lines[0]


def _bad_bodies():
    big = "D," + "1" * 12 + "\n"
    yield "letters in line", _body("D,1,x\n")
    yield "quote in line", _body('D,1,"2"\n')
    yield "decimal point", _body("D,1.5,2\n")
    yield "lowercase kind", _body("d,1,2\n")
    yield "no kind", _body("1,2,3\n")
    yield "too many numbers", _body("D," + ",".join(["1"] * 41) + "\n")
    yield "number too long", _body("D," + "1" * 13 + "\n")
    yield "space in line", _body("D,1, 2\n")
    yield "korean text", _body(b"D,1\n" + "\uac00".encode("utf-8"))
    yield "gzip bomb", _body("D," + "0" * 1_100_000 + "\n")
    yield "bomb of many lines", _body(big * 100000)
    yield "bad base64", _body(gz="!!!not base64!!!")
    yield "base64 not gzip", _body(gz=base64.b64encode(b"plain text").decode())
    yield "truncated gzip", _body(gz=base64.b64encode(_gz(GOOD_TEXT)[:-8]).decode())
    yield "gz not string", _body(gz=123)
    yield "seq equals total", _body(seq=3, total=3)
    yield "seq above total", _body(seq=5, total=3)
    yield "seq 40", _body(seq=40, total=40)
    yield "seq negative", _body(seq=-1)
    yield "total zero", _body(seq=0, total=0)
    yield "total 41", _body(total=41)
    yield "seq bool", _body(seq=True)
    yield "rows too many", _body(rows=40001)
    yield "rows negative", _body(rows=-1)
    yield "rows decimal", _body(rows=1.5)
    yield "sid short", _body(sid="abc")
    yield "sid upper", _body(sid="ABCDEF123456")
    yield "sid 13", _body(sid="abcdef1234567")
    yield "dev empty", _body(dev="")
    yield "dev upper", _body(dev="Ipad")
    yield "dev too long", _body(dev="a" * 25)
    yield "sid trailing newline", _body(sid=SID + "\n")
    yield "dev trailing newline", _body(dev="tablet\n")
    yield "trailing bytes after gzip", _body(gz=base64.b64encode(_gz(GOOD_TEXT) + b"junk").decode())
    yield "second gzip member", _body(gz=base64.b64encode(_gz(GOOD_TEXT) + _gz(GOOD_TEXT)).decode())
    yield "missing gz", {k: v for k, v in _body().items() if k != "gz"}
    yield "body not dict", [1, 2]


@pytest.mark.parametrize("name,body", list(_bad_bodies()), ids=[n for n, _ in _bad_bodies()])
def test_bad_body_is_400_and_stores_nothing(app, monkeypatch, store, name, body):
    uid = _make_user(team="PRODUCTION")
    _allow(monkeypatch, uid)
    resp = _client(app, uid).post(URL, json=body)
    assert resp.status_code == 400 and resp.get_json()["data"]["code"] == "BAD_REC", name
    assert resp.get_json()["success"] is False and store.puts == [] and store.deleted == []


def test_edge_values_pass(app, monkeypatch, store):
    uid = _make_user(team="PRODUCTION")
    _allow(monkeypatch, uid)
    line = "Z" + ",-999999999999" * 40
    text = line + "\n\n" + "A\n" + "B,0"  # 빈 줄 · 끝 줄 바꿈 없음 · 숫자 없는 줄 모두 통과
    resp = _client(app, uid).post(URL, json=_body(text, seq=39, total=40, rows=40000, dev="a" * 24))
    assert resp.status_code == 200
    assert store.puts[0][0].endswith(f"{uid}-{SID}/039.csv.gz")
    exactly_cap = "D,1\n" * (1024 * 1024 // 4)  # 풀린 크기가 딱 1 MiB 면 통과
    assert _client(app, uid).post(URL, json=_body(exactly_cap)).status_code == 200


def test_storage_failure_is_503(app, monkeypatch):
    fake = FakeStorage(put_ok=False)
    monkeypatch.setattr(pen_rec, "get_storage", lambda: fake)
    uid = _make_user(team="PRODUCTION")
    _allow(monkeypatch, uid)
    resp = _client(app, uid).post(URL, json=_body())
    assert resp.status_code == 503 and resp.get_json()["data"]["code"] == "STORE_FAILED"
    assert fake.deleted == []  # 저장이 안 됐으면 정리도 하지 않는다


def test_rate_limit_429_after_60_posts_per_minute(app, monkeypatch, store):
    uid, other = _make_user(team="PRODUCTION"), _make_user(team="PRODUCTION")
    _allow(monkeypatch, uid, other)
    client = _client(app, uid)
    codes = [client.post(URL, json=_body(seq=1)).status_code for _ in range(61)]
    assert codes[:60] == [200] * 60 and codes[60] == 429
    assert len(store.puts) == 60  # 막힌 요청은 저장하지 않는다
    assert _client(app, other).post(URL, json=_body(seq=1)).status_code == 200  # 대조군: 다른 계정은 그대로


def test_old_folders_cleaned_only_on_seq_zero(app, monkeypatch, store):
    uid = _make_user(team="PRODUCTION")
    _allow(monkeypatch, uid)
    client = _client(app, uid)
    assert client.post(URL, json=_body(seq=1)).status_code == 200
    assert store.deleted == []
    assert client.post(URL, json=_body(seq=0)).status_code == 200
    assert store.deleted == [f"diag/pen-rec/{TODAY - timedelta(days=n)}/" for n in range(31, 38)]
    assert f"diag/pen-rec/{TODAY - timedelta(days=30)}/" not in store.deleted  # 30일 안은 남긴다


def test_cleanup_failure_does_not_fail_the_request(app, monkeypatch, caplog):
    fake = FakeStorage(delete_error=RuntimeError("r2 down"))
    monkeypatch.setattr(pen_rec, "get_storage", lambda: fake)
    uid = _make_user(team="PRODUCTION")
    _allow(monkeypatch, uid)
    with caplog.at_level(logging.WARNING, logger="foms.pen_rec"):
        resp = _client(app, uid).post(URL, json=_body(seq=0))
    assert resp.status_code == 200 and len(fake.puts) == 1
    assert any("지우기 실패" in m for m in _rec_lines(caplog))


def test_storage_delete_prefix_accepts_pen_rec_dates_only():
    from foms.services.storage import StorageAdapter as cls
    fake_self = type("S", (), {"storage_type": "local", "upload_folder": "/nonexistent-pen-rec-test"})()
    assert cls.delete_prefix(fake_self, "diag/pen-rec/2026-11-01/") == 0
    for bad in ("diag/", "diag/pen-rec/", "diag/pen-rec/2026-11-01", "diag/pen-rec/../", "", "orders/"):
        with pytest.raises(ValueError):
            cls.delete_prefix(fake_self, bad)


def test_route_is_in_both_manifests_and_body_cap():
    policy = json.loads((ROOT / "docs/harness/foms_order_mutation_policy_manifest.json").read_text(encoding="utf-8"))
    guard = json.loads((ROOT / "docs/harness/foms_write_guard_manifest.json").read_text(encoding="utf-8"))
    assert policy["routes"][ENDPOINT] == {"mode": "guard", "policy_id": "ACCOUNT_SELF", "rule": URL}
    assert guard["routes"][ENDPOINT] == {"mode": "guard", "rule": URL}
    from foms.platform.request_limits import _MANIFEST
    caps = [cap for cap in _MANIFEST if cap.category == "pen_rec"]
    assert len(caps) == 1 and caps[0].max_body_bytes == 160 * 1024 and caps[0].route_pattern == r"^/api/production/pen-rec$"


@pytest.mark.parametrize("put_ok, delete_error", [(True, None), (False, None), (True, RuntimeError("가짜 지우기 실패"))])
def test_new_code_answers_and_stores_the_same(app, monkeypatch, caplog, put_ok, delete_error):
    from foms.api.production import pen_rec as old
    from foms.areas.production_marks.routes import pen_rec as new

    writer, outsider, stranger = (_make_user(team=team) for team in ("PRODUCTION", "FOO", "PRODUCTION"))
    monkeypatch.setenv("FOMS_PEN_REC_USER_IDS", f" {writer}, 가,,{outsider} ")
    good = [_body(), _body(seq=2)]
    clients = [(app.test_client(), good[:1]), (_client(app, outsider), good[:1]), (_client(app, stranger), good[:1]),
               (_client(app, writer), [*good, *(body for _name, body in _bad_bodies()), *good * 15])]
    asks = [(client, ENDPOINT + "_state", "GET", STATE, None) for client, _sent in clients]
    asks += [(client, ENDPOINT, "POST", URL, body) for client, sent in clients for body in sent]
    stores = {place: FakeStorage(put_ok, delete_error) for place in (old, new)}
    results = []
    for day in (TODAY, date(2027, 1, 31), date(2027, 2, 1)):    # 받는 날 · 마지막 날 · 끝난 뒤
        for place, fake in stores.items():
            monkeypatch.setattr(place, "get_storage", lambda fake=fake: fake)
            monkeypatch.setattr(place, "get_today_kst", lambda day=day: day)
        was, now = send_to_both(app, monkeypatch, caplog, old, new, asks)
        assert now == was and was["new_rows"] == 0
        results.append([answer[0] for answer in was["answers"]])
    first = 200 if put_ok else 503
    assert results[0][:9] == [200] * 4 + [401, 403, 403, first, first] and results[0][-1] == 429
    assert set(results[2][4:]) == {401, 403}
    assert stores[old].puts and (stores[new].puts, stores[new].deleted) == (stores[old].puts, stores[old].deleted)
    assert bool(stores[old].deleted) == (put_ok and delete_error is None)


def test_new_code_counts_the_same(monkeypatch):
    from foms.api.production import pen_rec as old
    from foms.areas.production_marks.routes import pen_rec as new

    count_the_same(monkeypatch, old, new)
