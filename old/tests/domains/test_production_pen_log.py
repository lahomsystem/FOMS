"""생산 태블릿 펜 진단 로그 받기 — ``POST /api/production/pen-log`` (2026-12-10).

- 로그인 없음 401 · 생산 화면을 못 보는 계정 403 · 정상 몸 200 + 획마다 ``foms_pen`` 로그 한 줄(사용자 번호 · 줄인 값).
- 나쁜 키 · 값 · 획 수는 400 이고 로그는 한 줄도 없다. 1분 120번 넘으면 429. 매니페스트 두 곳 · 몸 크기 상한.
되돌리면 실패: 검사 없이 로그에 쓰기 · 일부만 로그에 남기기 · 받은 몸을 그대로 로그에 쓰기. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from tests.support.production_marks_paths import forget_pen_counts
from tests.support.production_pen_pair import count_the_same, send_to_both
from tests.domains.test_admin_user_production_part import (  # noqa: F401 — _reset_rate_limits 는 자동 fixture
    _login,
    _make_user,
    _reset_rate_limits,
)

ROOT = Path(__file__).resolve().parents[2]
URL = "/api/production/pen-log"
ENDPOINT = "production_pen_log.api_production_pen_log"


@pytest.fixture(autouse=True)
def _fresh_rate_table():
    forget_pen_counts("pen_log")
    yield
    forget_pen_counts("pen_log")


def _client(app, uid: int):
    client = app.test_client()
    _login(client, uid)
    return client


def _pen_lines(caplog) -> list[dict]:
    return [json.loads(r.getMessage()) for r in caplog.records if r.name == "foms.pen"]


def _body(**over):
    body = {"dev": {"w": 1194, "h": 834, "ua": "ipad"}, "strokes": [{"n": 12, "ms": 340.12345, "pts": [1, 2.5, -3]}]}
    body.update(over)
    return body


def test_login_and_team_gates(app):
    assert app.test_client().post(URL, json=_body()).status_code == 401
    outsider = _make_user(team="FOO")  # 생산 화면을 못 보는 계정
    resp = _client(app, outsider).post(URL, json=_body())
    assert resp.status_code == 403 and resp.get_json()["data"]["code"] == "FORBIDDEN"


def test_good_body_logs_one_line_per_stroke(app, caplog):
    uid = _make_user(team="PRODUCTION")
    body = _body(strokes=[{"n": 12, "ms": 340.12345, "pts": [1, 2.5, -3.14159], "kind": "pen_a-1.x"}, {"n": 3}])
    with caplog.at_level(logging.INFO, logger="foms.pen"):
        resp = _client(app, uid).post(URL, json=body)
    assert resp.status_code == 200
    assert resp.get_json() == {"success": True, "data": {"n": 2}, "error": None}
    assert resp.headers["Cache-Control"] == "private, no-store"
    lines = _pen_lines(caplog)
    assert len(lines) == 2 and all(line["event"] == "foms_pen" and line["user"] == uid for line in lines)
    assert lines[0]["dev"] == {"w": 1194, "h": 834, "ua": "ipad"}
    assert lines[0]["s"] == {"n": 12, "ms": 340.123, "pts": [1, 2.5, -3.142], "kind": "pen_a-1.x"}
    assert lines[1]["s"] == {"n": 3}


def test_dev_is_optional(app, caplog):
    uid = _make_user(team="PRODUCTION")
    with caplog.at_level(logging.INFO, logger="foms.pen"):
        resp = _client(app, uid).post(URL, json={"strokes": [{"n": 1}]})
    assert resp.status_code == 200 and _pen_lines(caplog)[0]["dev"] == {}


def _bad_bodies():
    yield "not a dict", [1, 2]
    yield "no strokes", {"dev": {}}
    yield "strokes empty", {"strokes": []}
    yield "strokes not list", {"strokes": {"n": 1}}
    yield "too many strokes", {"strokes": [{"n": 1}] * 21}
    yield "stroke not dict", {"strokes": [5]}
    yield "dev not dict", {"dev": [1], "strokes": [{"n": 1}]}
    yield "key upper", {"strokes": [{"N": 1}]}
    yield "key digit", {"strokes": [{"a1": 1}]}
    yield "key too long", {"strokes": [{"abcdefghi": 1}]}
    yield "too many keys", {"strokes": [{chr(97 + i // 26) + chr(97 + i % 26): 1 for i in range(41)}]}
    yield "bool value", {"strokes": [{"n": True}]}
    yield "null value", {"strokes": [{"n": None}]}
    yield "huge number", {"strokes": [{"n": 1000001}]}
    yield "huge negative", {"strokes": [{"n": -1000001.5}]}
    yield "nested dict", {"strokes": [{"n": {"a": 1}}]}
    yield "list too long", {"strokes": [{"n": list(range(65))}]}
    yield "list with string", {"strokes": [{"n": [1, "a"]}]}
    yield "list with bool", {"strokes": [{"n": [1, False]}]}
    yield "string with space", {"strokes": [{"n": "a b"}]}
    yield "string upper", {"strokes": [{"n": "Pen"}]}
    yield "string korean", {"strokes": [{"n": "펜"}]}
    yield "string empty", {"strokes": [{"n": ""}]}
    yield "string too long", {"strokes": [{"n": "a" * 25}]}
    yield "string newline", {"strokes": [{"n": "a\nb"}]}
    yield "dev bad value", {"dev": {"u": "http://x"}, "strokes": [{"n": 1}]}


@pytest.mark.parametrize("name,body", list(_bad_bodies()), ids=[n for n, _ in _bad_bodies()])
def test_bad_body_is_400_and_logs_nothing(app, caplog, name, body):
    uid = _make_user(team="PRODUCTION")
    with caplog.at_level(logging.INFO, logger="foms.pen"):
        resp = _client(app, uid).post(URL, json=body)
    assert resp.status_code == 400 and resp.get_json()["data"]["code"] == "BAD_LOG", name
    assert resp.get_json()["success"] is False and _pen_lines(caplog) == []


def test_one_bad_stroke_blocks_the_whole_batch(app, caplog):
    uid = _make_user(team="PRODUCTION")
    with caplog.at_level(logging.INFO, logger="foms.pen"):
        resp = _client(app, uid).post(URL, json={"strokes": [{"n": 1}, {"n": 2}, {"n": "BAD"}]})
    assert resp.status_code == 400 and _pen_lines(caplog) == []  # 앞 두 획도 남지 않는다


def test_edge_values_pass(app, caplog):
    uid = _make_user(team="PRODUCTION")
    stroke = {"a": 1000000, "b": -1000000.0, "c": list(range(64)), "d": "a" * 24, "e": 0}
    with caplog.at_level(logging.INFO, logger="foms.pen"):
        resp = _client(app, uid).post(URL, json={"strokes": [stroke] * 20})
    assert resp.status_code == 200 and resp.get_json()["data"] == {"n": 20} and len(_pen_lines(caplog)) == 20


def test_raw_body_never_reaches_the_log(app, caplog):
    uid = _make_user(team="PRODUCTION")
    with caplog.at_level(logging.INFO, logger="foms.pen"):
        _client(app, uid).post(URL, json={"extra": "SECRETTOKEN", "strokes": [{"n": 1}]})
        _client(app, uid).post(URL, json={"strokes": [{"n": 1, "tok": "SECRETTOKEN"}]})
    assert "SECRETTOKEN" not in caplog.text


def test_rate_limit_429_after_120_posts_per_minute(app, caplog):
    uid, other = _make_user(team="PRODUCTION"), _make_user(team="PRODUCTION")
    client = _client(app, uid)
    with caplog.at_level(logging.INFO, logger="foms.pen"):
        codes = [client.post(URL, json={"strokes": [{"n": 1}]}).status_code for _ in range(121)]
        assert codes[:120] == [200] * 120 and codes[120] == 429
        assert client.post(URL, json={"strokes": [{"n": 1}]}).status_code == 429
        assert len(_pen_lines(caplog)) == 120  # 막힌 요청은 로그를 남기지 않는다
        assert _client(app, other).post(URL, json={"strokes": [{"n": 1}]}).status_code == 200  # 대조군: 다른 계정은 그대로


def test_rate_table_is_capped_by_clearing(monkeypatch):
    from foms.api.production import pen_log

    monkeypatch.setattr(pen_log, "_MAX_TRACKED_USERS", 3)
    for uid in (1, 2, 3):
        pen_log._too_many(uid)
    assert set(pen_log._recent) == {1, 2, 3}
    pen_log._too_many(4)
    assert set(pen_log._recent) == {4}


def test_route_is_in_both_manifests_and_body_cap():
    policy = json.loads((ROOT / "docs/harness/foms_order_mutation_policy_manifest.json").read_text(encoding="utf-8"))
    guard = json.loads((ROOT / "docs/harness/foms_write_guard_manifest.json").read_text(encoding="utf-8"))
    assert policy["routes"][ENDPOINT] == {"mode": "guard", "policy_id": "ACCOUNT_SELF", "rule": URL}
    assert guard["routes"][ENDPOINT] == {"mode": "guard", "rule": URL}
    from foms.platform.request_limits import _MANIFEST
    caps = [cap for cap in _MANIFEST if cap.category == "pen_log"]
    assert len(caps) == 1 and caps[0].max_body_bytes == 32 * 1024 and caps[0].route_pattern == r"^/api/production/pen-log$"


def test_new_code_answers_and_logs_the_same(app, monkeypatch, caplog):
    from foms.api.production import pen_log as old
    from foms.areas.production_marks.routes import pen_log as new

    bodies = [_body(), {"strokes": [{"n": 1, "ms": 0.12345}] * 20}, _body(dev=None), *(body for _name, body in _bad_bodies())]
    writer, outsider = _make_user(team="PRODUCTION"), _make_user(team="FOO")
    clients = [(app.test_client(), bodies[:1]), (_client(app, outsider), bodies[:1]),
               (_client(app, writer), bodies + bodies[:1] * 100)]
    asks = [(client, ENDPOINT, "POST", URL, body) for client, sent in clients for body in sent]
    was, now = send_to_both(app, monkeypatch, caplog, old, new, asks)
    assert [answer[0] for answer in was["answers"][:5]] == [401, 403, 200, 200, 200] and was["answers"][-1][0] == 429
    assert len(was["logs"]) > 22 and was["new_rows"] == 0
    assert now == was


def test_new_code_counts_the_same(monkeypatch):
    from foms.api.production import pen_log as old
    from foms.areas.production_marks.routes import pen_log as new

    count_the_same(monkeypatch, old, new)
