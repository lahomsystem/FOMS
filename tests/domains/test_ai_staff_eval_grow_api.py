"""AI 시험 '고친 답 시험 문제' 사장님 확인 — 서버 주소 · 화면 자리(설계서 2026-12-15-ai-eval-grow-from-corrections 3.4 · 3.5 — 단계 U3).

완료 기준:
- GET ``/api/ai-staff/evals/grow``: ADMIN 만 — 기다리는 후보 · 덧붙인 문제가 줄(번호 · 손님 글 · AI 초안 · 직원 답 · 코드)로 오고, 글은
  가린 칸에서 이 요청 때만 읽는다(후보 표 · 감사 줄에는 글이 없다). 다른 직원 404 · 로그인 안 함 401 · 읽기만(아무것도 안 바뀐다).
- POST: ``approve`` · ``reject`` · ``remove`` 가 각각 상태를 바꾸고, 없는 번호 · 이미 처리 409 ``EVAL_GROW_GONE`` · 가득 409
  ``EVAL_ADDED_FULL`` · 꼴 틀림 400 · ADMIN 아님 404 · 감사 줄에 글 없음.
- 화면: ADMIN 에게만 자리(``data-ds-evals-grow``)와 스크립트 · 스타일이 그려진다. 스크립트는 화면 규칙(300줄 · 금지어 · 듣개 한 번)을 지킨다.
합성 글만 — 바깥 호출 없음.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from db import db_session
from foms.services.ai_staff import evals_grow, evals_meaning
from foms.services.ai_staff.evals_settings import ADDED_CAP
from foms.services.graft_flags import FLAGS
from models import SecurityLog, SystemSetting
from tests.domains.test_ai_staff_eval_grow import REPLY, SECRET, _added, _eval_settings, _pool, _q, _turn
from tests.support.api_envelope import private_envelope as _body
from tests.support.brain_screen_support import people
from tests.support.client_helpers import client_for_user_id_or_anon as _client

ROOT = Path(__file__).resolve().parents[2]
URL = "/api/ai-staff/evals/grow"


@pytest.fixture
def who(app, monkeypatch):
    for env in FLAGS.values():
        monkeypatch.delenv(f"{env}_ENABLED", raising=False)
        monkeypatch.delenv(f"{env}_COHORT", raising=False)
    monkeypatch.setenv("FOMS_GRAFT_BRAIN_UI_ENABLED", "1")
    monkeypatch.setenv("FOMS_GRAFT_BRAIN_UI_COHORT", "all")
    ids = {name: user.id for name, user in people(db_session).items()}
    db_session.commit()
    return ids


def _pool_items(*items) -> None:
    """후보 표에 줄을 직접 둔다 — ``(번호, 상태, 코드)``."""
    db_session.merge(SystemSetting(setting_key=evals_grow.POOL_KEY, setting_value={
        "items": [{"id": n, "state": state, "code": code, "at": "2026-12-15T00:00:00"} for n, state, code in items]}))
    db_session.commit()


def _post(app, user, body):
    return _client(app, user).post(URL, json=body)


# ── 읽기 ────────────────────────────────────────────────────────────────
def test_admin_reads_pending_and_added_lines_with_masked_text(app, who):
    waiting, added, plain = _turn(1, draft="합성 가린 초안 하나"), _turn(2), _turn(3)
    _eval_settings(added_ids=[added, plain])
    _pool_items((waiting, "pending", f"{evals_meaning.FAILS[0]},photo"), (added, "auto", "fail_promise"))
    data = _body(_client(app, who["admin"]).get(URL))["data"]
    assert data["added_cap"] == ADDED_CAP
    assert data["pending"] == [{"id": waiting, "question": _q(1), "draft": "합성 가린 초안 하나", "staff": REPLY,
                                "code": f"{evals_meaning.FAILS[0]},photo"}]
    assert [(line["id"], line["code"]) for line in data["added"]] == [(added, "fail_promise"), (plain, "")]  # 표에 없으면 빈 코드
    assert SECRET not in json.dumps(data, ensure_ascii=False)  # 고칠 말 · 자세한 이유 칸은 내보내지 않는다


def test_reading_changes_nothing_and_an_empty_screen_is_empty(app, who):
    _pool_items()
    before = db_session.get(SystemSetting, evals_grow.POOL_KEY).setting_value
    data = _body(_client(app, who["admin"]).get(URL))["data"]
    assert data == {"pending": [], "added": [], "added_cap": ADDED_CAP}
    assert db_session.get(SystemSetting, evals_grow.POOL_KEY, populate_existing=True).setting_value == before


def test_a_line_whose_turn_row_is_gone_is_left_out(app, who):
    row = _turn(1)
    _pool_items((row, "pending", "pass"), (987654, "pending", "pass"))
    assert [line["id"] for line in _body(_client(app, who["admin"]).get(URL))["data"]["pending"]] == [row]


@pytest.mark.parametrize("name", ["cs_mgr", "cs_staff", "viewer", "dr_mgr"])
def test_other_staff_get_404_on_read_and_write(app, who, name):
    row = _turn(1)
    _pool_items((row, "pending", "pass"))
    assert _client(app, who[name]).get(URL).status_code == 404
    assert _post(app, who[name], {"id": row, "action": "approve"}).status_code == 404
    assert evals_grow.pending(db_session) == [row] and _added() == []


def test_nobody_logged_in_gets_401(app, who):
    assert _client(app, None).get(URL).status_code == 401
    assert _post(app, None, {"id": 1, "action": "approve"}).status_code == 401


# ── 쓰기 ────────────────────────────────────────────────────────────────
def test_approve_reject_and_remove_change_the_state(app, who):
    first, second = _turn(1), _turn(2)
    _pool_items((first, "pending", "pass,fail_promise"), (second, "pending", "pass,fail_promise"))
    admin = who["admin"]
    assert _body(_post(app, admin, {"id": first, "action": "approve"}))["data"] == {"id": first, "state": "auto"}
    assert _added() == [first] and _pool()[first][0] == "auto" and evals_grow.pending(db_session) == [second]
    assert _body(_post(app, admin, {"id": second, "action": "reject"}))["data"]["state"] == "rejected"
    assert _pool()[second][0] == "rejected" and evals_grow.pending(db_session) == [] and _added() == [first]
    assert _body(_post(app, admin, {"id": first, "action": "remove"}))["success"] is True
    assert _added() == [] and _pool()[first][0] == "rejected"
    data = _body(_client(app, admin).get(URL))["data"]
    assert data["pending"] == [] and data["added"] == []


def test_a_gone_or_unknown_id_is_409(app, who):
    row = _turn(1)
    _pool_items((row, "rejected", "pass"))
    for body in ({"id": row, "action": "approve"}, {"id": row, "action": "reject"}, {"id": row, "action": "remove"},
                 {"id": 424242, "action": "approve"}):
        reply = _body(_post(app, who["admin"], body), 409)
        assert reply["success"] is False and reply["data"]["code"] == "EVAL_GROW_GONE"
        assert reply["error"] == "이미 처리했거나 없는 문제 후보입니다."


def test_a_full_set_is_409_and_keeps_the_candidate(app, who):
    row = _turn(1)
    _pool_items((row, "pending", "pass,fail_promise"))
    _eval_settings(added_ids=list(range(9001, 9001 + ADDED_CAP)))
    reply = _body(_post(app, who["admin"], {"id": row, "action": "approve"}), 409)
    assert reply["data"]["code"] == "EVAL_ADDED_FULL" and "가득 찼습니다" in reply["error"]
    assert evals_grow.pending(db_session) == [row] and row not in _added()


@pytest.mark.parametrize("body", [
    None, [1], "approve", {}, {"id": 1}, {"action": "approve"}, {"id": "1", "action": "approve"}, {"id": True, "action": "approve"},
    {"id": 0, "action": "approve"}, {"id": -3, "action": "reject"}, {"id": 1.5, "action": "approve"}, {"id": 1, "action": "drop"},
    {"id": 1, "action": ["approve"]}, {"id": 1, "action": "approve", "extra": 1}])
def test_a_wrong_shape_is_400_and_changes_nothing(app, who, body):
    row = _turn(1)
    _pool_items((row, "pending", "pass"))
    assert _body(_post(app, who["admin"], body), 400)["data"]["code"] == "EVAL_SHAPE"
    assert evals_grow.pending(db_session) == [row] and _added() == []


def test_the_audit_lines_and_pool_hold_no_text(app, who):
    first, second = _turn(1), _turn(2)
    _pool_items((first, "pending", "pass,fail_promise"), (second, "pending", "pass,fail_promise"))
    _post(app, who["admin"], {"id": first, "action": "approve"})
    _post(app, who["admin"], {"id": second, "action": "reject"})
    logs = db_session.query(SecurityLog).filter(SecurityLog.action == evals_grow.AUDIT_GROW).all()
    assert len(logs) == 2
    dumped = json.dumps([[log.message, log.detail] for log in logs], ensure_ascii=False)
    dumped += json.dumps(db_session.get(SystemSetting, evals_grow.POOL_KEY, populate_existing=True).setting_value, ensure_ascii=False)
    for text in (SECRET, REPLY, _q(1), _q(2)):
        assert text not in dumped, text


# ── 화면 ────────────────────────────────────────────────────────────────
def test_the_screen_gives_the_grow_place_to_admins_only(app, who):
    admin = _client(app, who["admin"]).get("/brain?tab=agents").get_data(as_text=True)
    assert 'data-ds-evals-grow data-grow-url="/api/ai-staff/evals/grow"' in admin
    assert "ds-agents-grow.js" in admin and "brain-ds-agents-grow.css" in admin and 'style="' not in admin
    manager = _client(app, who["cs_mgr"]).get("/brain?tab=agents").get_data(as_text=True)
    assert "data-ds-evals " in manager  # 대조군 — 칸은 그려졌다
    for gone in ("data-ds-evals-grow", "data-grow-url", "ds-agents-grow.js", "brain-ds-agents-grow.css"):
        assert gone not in manager, gone


def test_the_grow_script_follows_the_screen_rules():
    text = (ROOT / "static" / "js" / "brain" / "ds" / "ds-agents-grow.js").read_text(encoding="utf-8")
    assert len(text.splitlines()) < 300
    for banned in ("innerHTML", "fetch(", "style=", ".style.", "jQuery", "$("):
        assert banned not in text, banned
    assert "window.__FOMS_DS_EVAL_GROW_BOUND = true" in text and "textContent" in text and "'ds:agents-detail'" in text
    for label in ("시험에 넣기", "넣지 않기", "빼기", "넣은 문제", "시험에 넣을지 물어볼 고친 답", "지금은 물어볼 고친 답이 없습니다."):
        assert label in text, label
    for word in ("통과", "사실이 틀림", "없는 약속", "답을 빠뜨림", "규칙에 걸림", "두 번 다 ", "한 번은 ",
                 "직원 답이 사진이라 글만으로는 판단할 수 없습니다"):
        assert word in text, word
    for action in ("approve", "reject", "remove"):
        assert f"'{action}'" in text, action  # 단추 일 = 서버가 받는 일
    css = (ROOT / "static" / "css" / "contexts" / "brain" / "ds" / "brain-ds-agents-grow.css").read_text(encoding="utf-8")
    assert "style=" not in css and "44px" in css
