"""저장 요청을 지키고 횟수를 세고 시간을 재는 foms/core/guard 를 확인한다."""

from __future__ import annotations

import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from flask import Flask, session

from foms.core.guard import write
from foms.platform import db_leak_trace

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("foms.services.request_write_guard", "foms.core.guard.write"),
        ("foms.services.common.request_phase_profile", "foms.core.guard.phases"),
        ("foms.services.rate_limit", "foms.core.guard.rate"),
        ("foms.services.security.auth_rate.login_lockout", "foms.core.login.lockout"),
        ("foms.services.security.auth_rate.key_state", "foms.core.login.lock_keys"),
        ("foms.services.security.auth_rate.state_ops", "foms.core.login.lock_state"),
        ("foms.services.security.password_policy", "foms.core.login.password"),
        ("foms.services.security.session_guard", "foms.core.login.session_guard"),
        ("foms.services.security.account_requests", "foms.core.login.requests"),
        ("foms.services.post_auth_navigation", "foms.core.login.after"),
    ],
)
def test_old_names_still_point_here(old, new):
    assert importlib.import_module(old) is importlib.import_module(new)


def test_the_old_key_tool_hands_out_the_same_functions():
    """이 파일은 명령으로도 켜지므로 새 모듈을 통째로 가리키지 못하고 이름만 다시 내보낸다."""
    old = importlib.import_module("foms.services.security.auth_rate.crypto")
    new = importlib.import_module("foms.core.login.lock_crypto")
    names = [name for name in vars(new) if callable(getattr(new, name)) and getattr(new, name).__module__ == new.__name__]
    assert {"encrypt_key_material", "decrypt_key_material", "resolve_master_key", "AuthRateCryptoError"} <= set(names)
    assert [name for name in names if getattr(old, name) is not getattr(new, name)] == []


def test_the_list_of_unguarded_addresses_is_the_one_in_the_repository():
    """이 파일을 못 찾으면 서버가 켜지지 않는다."""
    wanted = ROOT / "docs" / "harness" / "foms_write_guard_manifest.json"
    assert Path(write._MANIFEST_PATH).resolve() == wanted
    assert write.load_write_guard_manifest() == json.loads(wanted.read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", ["foms.core.login.password", "foms.core.login.session_guard"])
def test_password_and_session_rules_load_without_the_database(name):
    """시험 준비 파일은 DB 주소를 정하기 전에 비밀번호 규칙을 부른다. 이때 DB 가 따라 불리면 엉뚱한 DB 에 붙는다."""
    code = f"import sys, {name}; print(sorted({{'db', 'models', 'foms.core.db'}} & set(sys.modules)))"
    env = {key: value for key, value in os.environ.items() if key != "DATABASE_URL"}
    done = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "[]"


def test_the_leak_report_skips_the_timer_around_the_connection():
    """요청 재기가 DB 연결을 여는 함수를 감싸고 있어, 건너뛰지 않으면 새는 곳을 적는 줄에 늘 이 파일이 낀다."""
    timer = os.path.normcase(importlib.import_module("foms.core.guard.phases").__file__)
    assert any(part in timer for part in db_leak_trace._SKIP_PARTS)


_OPEN_ADDRESSES = {
    "auth.login",
    "auth.password_reset_request",
    "auth.register",
    "channel_functions.handle_function",
    "channel_webhooks.handle_webhook",
    "foms_rum.ingest_rum_event",
    "notifications_push.push_event",
    "ops_ingest.backup_heartbeat",
}
_BLOCKED_BODY = {
    "success": False,
    "data": None,
    "error": "요청 검증에 실패했습니다. 페이지를 새로고침한 뒤 다시 시도해 주세요.",
}


@pytest.fixture
def blocked_log(monkeypatch):
    """막은 요청의 보안 기록을 DB 대신 목록에 모은다."""
    rows = []
    monkeypatch.setattr(write, "record_access_denied", lambda message, **rest: rows.append({"message": message, **rest}))
    return rows


def test_every_saving_address_is_blocked_without_a_token(app, monkeypatch, blocked_log):
    """토큰 없이 받는 여덟 곳 말고는, 이 앱의 모든 저장 주소가 막혀야 한다."""
    monkeypatch.setitem(app.config, "WRITE_GUARD_ENABLED", True)
    blocked, passed = set(), set()
    for rule in app.url_map.iter_rules():
        for method in sorted(rule.methods & {"POST", "PUT", "PATCH", "DELETE"}):
            with app.test_request_context("/", method=method) as ctx:
                ctx.request.url_rule = rule
                answer = write.enforce_csrf_origin()
            if answer is None:
                passed.add(rule.endpoint)
                continue
            assert (answer.status_code, answer.headers["X-Write-Guard"]) == (403, "blocked")
            assert answer.get_json() == _BLOCKED_BODY
            blocked.add(rule.endpoint)
    assert passed == _OPEN_ADDRESSES
    assert len(blocked) > 300
    assert {row["structured_action"] for row in blocked_log} == {"WRITE_BLOCKED"}


def test_the_real_app_checks_every_request_once(app):
    checks = app.before_request_funcs[None]
    assert checks.count(write.enforce_csrf_origin) == 1


@pytest.fixture
def small_app():
    """확인만 건 작은 앱. 화면까지 가면 200 이다."""
    box = Flask(__name__)
    box.secret_key = "test-only"
    write.register_write_guard(box)

    @box.route("/save", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def save():
        return "saved"

    @box.route("/old-way", methods=["GET", "POST"])
    @write.require_same_origin_write("X-Old-Way")
    def old_way():
        return "saved"

    return box


def _token_of(box, **who) -> str:
    with box.test_request_context("/"):
        session.update(who)
        return write.generate_csrf_token()


def _sign_in(client, **who) -> None:
    with client.session_transaction() as kept:
        kept.update(who)


#: 옛 코드가 비밀값 ``test-only`` 로 7번에게 내주던 토큰.
_TOKEN_OF_SEVEN = (
    ".eJwFwQkBACEIBMAuJljxAI3Dt_0j3MzyHfFoJfBd-YKYr03zHYAHDum6Rmq03GoXVs5lm7EVNusHZscSuw"
    ".LZurNU7QvXsTzKQxiuba-4gVNiw"
)
_HERE = "http://localhost"
_ELSEWHERE = "http://elsewhere.example"


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
@pytest.mark.parametrize(
    ("headers", "reason"),
    [
        ({}, None),
        ({"Origin": _HERE, "Referer": f"{_HERE}/orders?page=2"}, None),
        ({"Origin": _ELSEWHERE}, "invalid_origin"),
        ({"Origin": "https://localhost"}, "invalid_origin"),
        ({"Origin": "http://localhost:8080"}, "invalid_origin"),
        ({"Origin": "null"}, "invalid_origin"),
        ({"Referer": f"{_ELSEWHERE}/orders"}, "invalid_referer"),
        ({"Origin": _HERE, "Referer": f"{_ELSEWHERE}/orders"}, "invalid_referer"),
        ({"Origin": _ELSEWHERE, "Referer": f"{_ELSEWHERE}/orders"}, "invalid_origin"),
    ],
)
def test_a_right_token_still_needs_the_right_place(small_app, blocked_log, method, headers, reason):
    client = small_app.test_client()
    _sign_in(client, user_id=7)
    answer = client.open("/save", method=method, headers={"X-CSRF-Token": _token_of(small_app, user_id=7), **headers})
    if reason is None:
        assert (answer.status_code, answer.text, blocked_log) == (200, "saved", [])
        return
    assert (answer.status_code, answer.headers["X-Write-Guard"], answer.get_json()) == (403, "blocked", _BLOCKED_BODY)
    assert blocked_log == [
        {
            "message": f"요청 차단(write-guard): {method} /save guard=csrf-origin reason={reason}",
            "user_id": 7,
            "ip": "127.0.0.1",
            "endpoint": "save",
            "action": f"write-guard:{reason}",
            "structured_action": "WRITE_BLOCKED",
            "detail": {"endpoint": "save", "reason": reason},
        }
    ]


def _with_token(place: str, token: str) -> dict:
    return {
        "header": {"headers": {"X-CSRF-Token": token}},
        "other header": {"headers": {"X-CSRFToken": token}},
        "form": {"data": {"csrf_token": token}},
        "file form": {"data": {"csrf_token": token}, "content_type": "multipart/form-data"},
        "json": {"json": {"csrf_token": token}},
        "json list": {"json": [token]},
        "address": {"query_string": {"csrf_token": token}},
        "plain body": {"data": json.dumps({"csrf_token": token}), "content_type": "text/plain"},
    }[place]


@pytest.mark.parametrize(
    ("place", "status"),
    [
        ("header", 200),
        ("other header", 200),
        ("form", 200),
        ("file form", 200),
        ("json", 200),
        ("json list", 403),
        ("address", 403),
        ("plain body", 403),
    ],
)
def test_where_a_token_may_be(small_app, blocked_log, place, status):
    client = small_app.test_client()
    _sign_in(client, user_id=7)
    assert client.post("/save", **_with_token(place, _token_of(small_app, user_id=7))).status_code == status
    assert [row["detail"]["reason"] for row in blocked_log] == ([] if status == 200 else ["invalid_csrf_token"])


def test_the_header_is_looked_at_before_the_body(small_app, blocked_log):
    """머리글에 토큰이 있으면 그것으로만 가린다. 틀린 머리글을 본문의 맞는 토큰이 살리지 못한다."""
    client = small_app.test_client()
    _sign_in(client, user_id=7)
    right = _token_of(small_app, user_id=7)
    assert client.post("/save", headers={"X-CSRF-Token": "wrong"}, data={"csrf_token": right}).status_code == 403
    assert client.post("/save", headers={"X-CSRF-Token": right}, data={"csrf_token": "wrong"}).status_code == 200


@pytest.mark.parametrize(
    ("made_for", "used_by", "status"),
    [
        ({"user_id": 7}, {"user_id": 7}, 200),
        ({"user_id": 7}, {"user_id": 8}, 403),
        ({"user_id": 7}, {}, 403),
        # 관리자 1번이 7번으로 바꿔 보는 동안에는 관리자의 토큰과 7번의 토큰을 모두 받는다.
        ({"user_id": 1}, {"user_id": 7, "impersonating_from": 1}, 200),
        ({"user_id": 7}, {"user_id": 7, "impersonating_from": 1}, 200),
        ({"user_id": 7, "impersonating_from": 1}, {"user_id": 1}, 200),
        ({"user_id": 7, "impersonating_from": 1}, {"user_id": 7}, 403),
        ({"_csrf_seed": "before-login"}, {"_csrf_seed": "before-login"}, 200),
        ({"_csrf_seed": "before-login"}, {"_csrf_seed": "before-login", "user_id": 7}, 200),
        ({"_csrf_seed": "before-login"}, {"_csrf_seed": "another"}, 403),
    ],
)
def test_whose_token_is_taken(small_app, blocked_log, made_for, used_by, status):
    client = small_app.test_client()
    _sign_in(client, **used_by)
    token = _token_of(small_app, **made_for)
    assert client.post("/save", headers={"X-CSRF-Token": token}).status_code == status


def test_a_token_signed_with_another_secret_is_refused(small_app, blocked_log):
    client = small_app.test_client()
    _sign_in(client, user_id=7)
    token = _token_of(small_app, user_id=7)
    small_app.secret_key = "another"
    _sign_in(client, user_id=7)
    assert client.post("/save", headers={"X-CSRF-Token": token}).status_code == 403


def test_tokens_already_on_open_screens_keep_working(small_app):
    """만드는 법이 달라지면 올리는 순간 열려 있던 모든 화면의 저장이 막힌다. 그래서 값을 그대로 적어 둔다."""
    assert _token_of(small_app, user_id=7) == _TOKEN_OF_SEVEN


def test_reading_and_missing_addresses_are_not_blocked(small_app, blocked_log):
    client = small_app.test_client()
    outside = {"Origin": _ELSEWHERE}
    assert client.get("/save", headers=outside).status_code == 200
    assert client.options("/save", headers=outside).status_code == 200
    assert client.post("/nowhere", headers=outside).status_code == 404
    assert blocked_log == []


def test_the_guard_is_off_only_when_testing_or_told_so(small_app, blocked_log):
    client = small_app.test_client()
    assert client.post("/save").status_code == 403
    small_app.testing = True
    assert client.post("/save").status_code == 200
    small_app.config["WRITE_GUARD_ENABLED"] = True
    assert client.post("/save").status_code == 403
    small_app.testing = False
    small_app.config["WRITE_GUARD_ENABLED"] = False
    assert client.post("/save").status_code == 200


def test_a_blocked_request_is_still_refused_when_the_record_fails(small_app, monkeypatch):
    def broken(*_args, **_kwargs):
        raise RuntimeError("no database")

    monkeypatch.setattr(write, "record_access_denied", broken)
    assert small_app.test_client().post("/save").status_code == 403


def test_the_old_way_of_guarding_still_guards(small_app, blocked_log):
    small_app.config["WRITE_GUARD_ENABLED"] = False
    client = small_app.test_client()
    mark = {"X-Old-Way": "1"}
    assert client.get("/old-way").status_code == 200
    assert client.post("/old-way", headers={**mark, "Origin": _HERE}).text == "saved"
    answers = [
        client.post("/old-way"),
        client.post("/old-way", headers={"X-Old-Way": "true"}),
        client.post("/old-way", headers={**mark, "Origin": _ELSEWHERE}),
        client.post("/old-way", headers={**mark, "Referer": _ELSEWHERE}),
    ]
    assert [answer.status_code for answer in answers] == [403] * 4
    assert [answer.get_json()["error"] for answer in answers] == [
        "write header is required",
        "write header is required",
        "invalid request origin",
        "invalid request referer",
    ]
    assert [row["detail"]["reason"] for row in blocked_log] == [
        "missing_header",
        "missing_header",
        "invalid_origin",
        "invalid_referer",
    ]
    assert not any("X-Write-Guard" in answer.headers for answer in answers)
