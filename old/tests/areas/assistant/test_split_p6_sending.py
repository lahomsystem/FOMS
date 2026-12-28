"""손님께 보내는 길(메모 · [보내기] · [배우기] · [흘리기])과 감사 원장이 옛것과 같은지 견준다."""

from __future__ import annotations

import contextlib
import importlib
import logging
from types import SimpleNamespace

import pytest
import requests
from sqlalchemy import event, update
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.persistence.main.models import CsAgentTurn
from models import SecurityLog
from tests.areas.assistant.old_and_new import outcome, plain
from tests.areas.assistant.saved_rows import saved_rows, start_over
from tests.domains.test_cs_drafting import channel  # noqa: F401 — fixture
from tests.domains.test_cs_handoff_send import handed, on
from tests.domains.test_cs_send import ACCOUNT, NOW, posted, switches, token, user
from tests.support.cs_agent_fakes import (  # noqa: F401 — keys 는 fixture
    FakeChannel,
    FakeClock,
    api_message,
    at,
    keys,
)

NAMES = {
    "memo": ("memo", "service.memo"),
    "reply": ("send", "service.send.reply"),
    "flow": ("send_flow", "service.send.flow"),
    "handoff": ("handoff_send", "service.handoff.send"),
    "detail": ("edit_detail", "service.edit.detail"),
    "read": ("channel_read", "service.channel_read"),
    "budget": ("read_budget", "service.read_budget"),
}
OLD, NEW = (SimpleNamespace(**{short: importlib.import_module(f"{package}.{pair[column]}")
                               for short, pair in NAMES.items()})
            for column, package in enumerate(("foms.services.cs_agent", "foms.areas.assistant")))
SIDES = (OLD, NEW)
TURNS = CsAgentTurn.__table__


@pytest.fixture(autouse=True)
def _nothing_leaves(monkeypatch, caplog):
    """바깥으로 나가는 요청은 모두 실패로 본다."""
    def refuse(*_args, **_kwargs):
        raise AssertionError("바깥으로 나가면 안 된다")
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(requests.Session, "request", refuse)
    caplog.set_level(logging.INFO)


def _messages(caplog):
    """남긴 기록의 단계와 글(로거 이름은 옛것과 새것이 다르다)."""
    found = [(record.levelno, record.getMessage()) for record in caplog.records]
    caplog.clear()
    return found


@contextlib.contextmanager
def _database_log(log):
    """DB 에 보낸 문장과 커밋 · 되돌리기를 차례대로 적는다."""
    engine = db_session.get_bind()

    def statement(_conn, _cursor, text, *_rest):
        log.append(text)

    def commit(_conn):
        log.append("커밋")

    def rollback(_conn):
        log.append("되돌림")

    pairs = (("before_cursor_execute", statement), ("commit", commit), ("rollback", rollback))
    for name, listener in pairs:
        event.listen(engine, name, listener)
    try:
        yield
    finally:
        for name, listener in pairs:
            event.remove(engine, name, listener)


@contextlib.contextmanager
def _audit_breaks(broken=True):
    """감사 줄을 넣을 때마다 DB 오류를 낸다."""
    def refuse(*_args):
        raise SQLAlchemyError("합성 저장 실패")
    if broken:
        event.listen(SecurityLog, "before_insert", refuse)
    try:
        yield
    finally:
        if broken:
            event.remove(SecurityLog, "before_insert", refuse)


def _audits(rows):
    """상담 차례에 남은 감사 줄."""
    return [row for row in rows["security_logs"] if row["target_type"] == "cs_agent_turn"]


# ── 메모 올리기 · 손님께 보내기 감싸개 ───────────────────────────────────
GOOD = {"success": True, "message_id": "memo-1", "error": None}
BRAND = OLD.memo.MEMO_BRAND
TEXT = "  합성 답입니다. "
#: (이름, 넣는 값, 채널톡이 준 답이나 오류, 메모의 까닭, 답의 까닭, 채널톡을 부르나)
POSTS = [
    ("다른 브랜드", {"brand": "HAUD"}, GOOD, "brand_not_allowed", "brand_not_allowed", False),
    ("모르는 브랜드", {"brand": "합성"}, GOOD, "brand_not_allowed", "brand_not_allowed", False),
    ("id 가 글이 아님", {"chat_id": None}, GOOD, "no_chat", "no_chat", False),
    ("id 에 길 글자", {"chat_id": "uc-1/.."}, GOOD, "no_chat", "no_chat", False),
    ("빈 글", {"text": "  "}, GOOD, "empty_text", "empty_text", False),
    ("글이 아님", {"text": 3}, GOOD, "empty_text", "empty_text", False),
    ("허용 목록 밖", {"chat_id": "uc-9"}, GOOD, "staging_not_allowed", "staging_not_allowed", False),
    ("빈 허용 목록", {"allowed_chat_ids": []}, GOOD, "staging_not_allowed", "staging_not_allowed", False),
    ("운영이라 해도 목록 밖", {"chat_id": "uc-9", "environment": "production"}, GOOD, "staging_not_allowed",
     "staging_not_allowed", False),
    ("넘긴 허용 목록", {"chat_id": "uc-9", "allowed_chat_ids": ["uc-9"]}, GOOD, None, None, True),
    ("받음", {}, GOOD, None, None, True),
    ("오류 코드", {}, {"success": False, "error": "provider_error"}, "send_provider_error", "send_provider_error", True),
    ("닿았는지 모름", {}, {"success": False, "error": "request_failed"}, "send_request_failed",
     "send_request_failed", True),
    ("오류 글", {}, {"success": False, "error": "합성 오류 글"}, "send_unknown", "send_unknown", True),
    ("오류 없음", {}, {"success": False}, "send_unknown", "send_unknown", True),
    ("id 없이 받음", {}, {"success": True, "message_id": " "}, "no_message_id", None, True),
]


def _post(side, monkeypatch, caplog, kind, given, answer, *, found=True, private=True):
    calls = []

    def send(*args, **kwargs):
        calls.append((args, kwargs))
        if isinstance(answer, Exception):
            raise answer
        return dict(answer)

    def read_messages(brand, chat_id):
        calls.append(("다시 읽음", brand, chat_id))
        return [SimpleNamespace(message_id="memo-1", is_private=private)] if found else []

    values = {"chat_id": "uc-1", "text": TEXT, "brand": BRAND, **given}
    chat_id, text = values.pop("chat_id"), values.pop("text")
    with monkeypatch.context() as patch:
        patch.setattr(side.memo, "_sleep", lambda seconds: calls.append(("기다림", seconds)))
        if kind == "memo":
            patch.setattr(side.memo.channel_memo, "send_private_memo", send)
            got = outcome(side.memo.post_private_memo, chat_id, text, buttons=(("합성", "https://example.com"),),
                          reader=SimpleNamespace(read_messages=read_messages), **values)
        else:
            patch.setattr(side.reply.channel_send, "send_public_bot_message", send)
            got = outcome(side.reply.send_reply, chat_id, text, turn_id=7, **values)
    return got, calls, _messages(caplog)


@pytest.mark.parametrize("name, given, answer, memo_reason, reply_reason, called", POSTS, ids=[p[0] for p in POSTS])
def test_posting_refuses_and_reports_the_same(name, given, answer, memo_reason, reply_reason, called, channel,  # noqa: F811
                                              monkeypatch, caplog):
    for kind, reason in (("memo", memo_reason), ("reply", reply_reason)):
        old, new = (_post(side, monkeypatch, caplog, kind, given, answer) for side in SIDES)
        assert old == new, kind
        (verdict, (_type, fields)), calls, _log = new
        assert verdict == "답" and fields["reason"] == reason
        assert sum(isinstance(call[0], tuple) for call in calls) == (1 if called else 0)


@pytest.mark.parametrize("error, expected", [
    (ValueError("합성"), "bad_buttons"), (TypeError("합성"), "bad_buttons"),
    (OLD.memo.channel_memo.PrivateOptionMissing("합성"), "PrivateOptionMissing"),
    (RuntimeError("합성"), "RuntimeError"),
])
def test_a_memo_the_client_rejects_is_never_reported_as_posted(error, expected, channel, monkeypatch, caplog):  # noqa: F811
    old, new = (_post(side, monkeypatch, caplog, "memo", {}, error) for side in SIDES)
    assert old == new and len(new[1]) == 1
    assert (new[0][1][1]["reason"] if new[0][0] == "답" else new[0][1]) == expected


@pytest.mark.parametrize("found, private, reason, reads", [(False, True, "memo_not_found", 3),
                                                         (True, False, "memo_not_private", 1)])
def test_a_memo_is_posted_once_even_when_it_cannot_be_checked(found, private, reason, reads, channel,  # noqa: F811
                                                            monkeypatch, caplog):
    old, new = (_post(side, monkeypatch, caplog, "memo", {}, GOOD, found=found, private=private) for side in SIDES)
    assert old == new and new[0][1][1]["reason"] == reason
    assert [call[0] for call in new[1]].count("다시 읽음") == reads and len(new[1]) == 2 * reads


# ── [보내기] · [배우기] ──────────────────────────────────────────────────
REPLY = "안녕하세요 고객님, 주문 내역 확인해서 다시 안내드리겠습니다."
LINKED = "안녕하세요 고객님, 자세한 내용은 https://example.com/a 에서 보실 수 있습니다."
RISKY = f"안녕하세요 고객님, 계좌 {ACCOUNT} 로 보내 주세요."
SENT = {"posted": True, "message_id": "sent-1", "created_at": at(2, 9, 1)}


def _change(turn_id, **values):
    db_session.execute(update(TURNS).where(TURNS.c.id == turn_id).values(**values))
    db_session.commit()


def _more(transport, _turn_id):
    transport.messages["uc-1"].append(api_message("m-more", at(2, 8, 58), "user", "합성 덧글"))


def _answered(transport, _turn_id):
    transport.messages["uc-1"].append(api_message("m-staff", at(2, 8, 58), "manager", "합성 직원 답"))


def _no_memo(transport, _turn_id):
    transport.messages["uc-1"].pop()


def _unreadable(transport, _turn_id):
    transport.messages.clear()


def _failed_before(_transport, turn_id):
    _change(turn_id, send_state="failed", send_error="앞 실패")


def _failed_and_unreadable(transport, turn_id):
    _failed_before(transport, turn_id)
    _unreadable(transport, turn_id)


def _switched_off(_transport, _turn_id):
    switches(buttons=False)


def _taken(_transport, turn_id):
    _change(turn_id, send_state="unknown")


#: 이름 → (준비, 요청, 나와야 할 코드나 오류, 남아야 할 보내기 상태, 손님께 간 글 수)
#: 준비 칸 — before(누르기 앞) · during(상담 글을 읽을 때) · sent(채널톡 답이나 오류) · at_send(보내는 때) · breaks(오류 낼 이름)
#:          · unread(진짜 검사에는 넘기지 않을 값) · no_audit(감사 줄 저장 실패) · presses(누른 횟수) · draft(AI 초안) · handoff(배우기 창)
EDITED = {"mode": "edited", "text": REPLY}
PRESSES = {
    "보냄": ({}, {}, "sent", "sent", 1),
    "두 번 누름": ({"presses": 2}, {}, "already", "sent", 1),
    "고쳐 보냄": ({}, {**EDITED, "edit_reason": "", "shown_ms": 70}, "sent", "sent", 1),
    "고친다며 그대로": ({"draft": REPLY}, EDITED, "sent", "sent", 1),
    "읽기 실패": ({"before": _unreadable}, {}, "read_failed", None, 0),
    "실패한 뒤 읽기 실패": ({"before": _failed_and_unreadable}, {}, "read_failed", "failed", 0),
    "손님 새 글": ({"before": _more}, {}, "new_message", None, 0),
    "메모 없음": ({"before": _no_memo}, {}, "memo_missing", None, 0),
    "메모 없이 고침": ({"before": _no_memo}, EDITED, "sent", "sent", 1),
    "초안이 막힘": ({"draft": RISKY}, {}, "blocked", None, 0),
    "초안의 링크가 막힘": ({"draft": LINKED}, {}, "blocked", None, 0),
    "고친 글이 막힘": ({}, {**EDITED, "text": RISKY}, "blocked", None, 0),
    "초안의 링크를 남김": ({"draft": LINKED}, {**EDITED, "text": LINKED + " 감사합니다."}, "blocked", None, 0),
    "새 링크는 물어봄": ({}, {**EDITED, "text": LINKED}, "needs_confirm", None, 0),
    "그사이 꺼짐": ({"during": _switched_off}, {}, "switch_off", None, 0),
    "처음부터 꺼짐": ({"before": _switched_off}, {}, "switch_off", None, 0),
    "그사이 바뀜": ({"during": _taken}, {}, "checking", "unknown", 0),
    "못 보냄": ({"sent": {"posted": False, "reason": "send_provider_error"}}, {}, "failed", "failed", 1),
    "결과 모름": ({"sent": {"posted": False, "reason": "send_request_failed"}, "presses": 2}, {}, "checking", "unknown", 1),
    "id 없이 받음": ({"sent": {"posted": True}}, {}, "checking", "unknown", 1),
    "보내는 새 바뀜": ({"at_send": _failed_before}, {}, "checking", "failed", 1),
    "부르기 전 오류": ({"breaks": "with_ontology"}, {}, "RuntimeError", None, 0),
    "실패한 뒤 부르기 전 오류": ({"breaks": "with_ontology", "before": _failed_before}, {}, "RuntimeError", "failed", 0),
    "부른 뒤 오류": ({"sent": RuntimeError("합성 끊김")}, {}, "RuntimeError", "sending", 1),
    "적다가 오류": ({"breaks": "sent_case"}, {}, "RuntimeError", "sending", 1),
}
LEARNS = {
    "배우기": ({}, {}, "sent", "sent", 1),
    "배우기 두 번": ({"presses": 2}, {}, "learn_sent", "sent", 1),
    "배우기 읽기 실패": ({"before": _unreadable}, {}, "read_failed", None, 0),
    "배우기 새 글": ({"before": _more}, {}, "new_message", None, 0),
    "배우기 답 나감": ({"before": _answered}, {}, "answered", None, 0),
    "배우기 막힘": ({}, {"text": RISKY}, "blocked", None, 0),
    "배우기 물어봄": ({}, {"text": LINKED}, "needs_confirm", None, 0),
    "배우기 그사이 꺼짐": ({"during": _switched_off}, {}, "switch_off", None, 0),
    "배우기 못 보냄": ({"sent": {"posted": False, "reason": "send_provider_error"}}, {}, "failed", "failed", 1),
    "배우기 결과 모름": ({"sent": {"posted": False, "reason": "send_request_failed"}, "presses": 2}, {}, "checking",
                   "unknown", 1),
    "배우기 부르기 전 오류": ({"breaks": "with_ontology"}, {}, "RuntimeError", None, 0),
    "배우기 실패한 뒤 오류": ({"breaks": "with_ontology", "before": _failed_before}, {}, "RuntimeError", "failed", 0),
    "배우기 부른 뒤 오류": ({"sent": RuntimeError("합성 끊김")}, {}, "RuntimeError", "sending", 1),
}
ALL = {**PRESSES, **{name: ({**case[0], "handoff": True}, *case[1:]) for name, case in LEARNS.items()}}


def _broken(*_args, **_kwargs):
    raise RuntimeError("합성 오류")


def _reader(side, transport):
    clock = FakeClock()
    return side.read.OpenApiReader(budget=side.budget.LocalChannelBudget(clock=clock), transport=transport,
                                   sleep=clock.sleep)


def _press(side, app, monkeypatch, caplog, setup, asked):
    """같은 출발선에서 누르고, 결과 · 저장된 줄 · DB 와 채널톡을 부른 차례 · 남긴 기록을 돌려준다."""
    start_over()
    transport, log = FakeChannel(), []
    handoff = setup.get("handoff")
    on() if handoff else switches()
    staff = user()
    turn_id = handed(transport) if handoff else posted(transport, **({"draft": setup["draft"]} if "draft" in setup else {}))
    if handoff:
        asked = {"text": REPLY, "manager_id": "mgr-7", "chat_id": "uc-1", **asked}
    else:
        asked = {"token": token(app, turn_id, staff.id), **asked}
    if "before" in setup:
        setup["before"](transport, turn_id)
    waiting = [setup["during"]] if "during" in setup else []

    def get(url, **kwargs):
        log.append(("읽음", url.split("/open/", 1)[1]))
        if waiting:
            waiting.pop()(transport, turn_id)
        return transport(url, **kwargs)

    def sender(chat_id, text, *, brand, turn_id):
        db_session.rollback()
        log.append(("보냄", chat_id, text, brand, turn_id, db_session.get(CsAgentTurn, turn_id).send_state))
        if "at_send" in setup:
            setup["at_send"](transport, turn_id)
        answer = setup.get("sent", SENT)
        if isinstance(answer, Exception):
            raise answer
        return side.reply.SendResult(**answer)

    module, run = (side.handoff, side.handoff.send_handoff) if handoff else (side.flow, side.flow.send_turn)
    check = module.check_draft

    def checked(text, **kwargs):
        log.append(("검사", text, plain(kwargs)))
        return check(text, **{key: value for key, value in kwargs.items() if key not in setup.get("unread", ())})

    results = []
    request = side.flow.SendRequest(turn_id=turn_id, user_id=staff.id, **asked)
    db_session.rollback()
    caplog.clear()
    with monkeypatch.context() as patch, _database_log(log), _audit_breaks("no_audit" in setup):
        patch.setattr(module, "check_draft", checked)
        if "breaks" in setup:
            patch.setattr(module, setup["breaks"], _broken)
        for _ in range(setup.get("presses", 1)):
            results.append(outcome(run, db_session, request, secret_key=app.secret_key, now=NOW,
                                   reader=_reader(side, get), sender=sender))
    return results, log, _messages(caplog), saved_rows()


@pytest.mark.parametrize("name", ALL)
def test_a_press_sends_at_most_once_and_saves_the_same(name, app, channel, monkeypatch, caplog):  # noqa: F811
    setup, asked, code, state, count = ALL[name]
    old, new = (_press(side, app, monkeypatch, caplog, setup, asked) for side in SIDES)
    for before, after in zip(old, new):
        assert before == after
    results, log, _written, rows = new
    last = results[-1]
    assert (last[1][1]["code"] if last[0] == "답" else last[1]) == code
    (turn,) = rows["cs_agent_turns"]
    assert turn["send_state"] == state
    sends = [entry for entry in log if entry[0] == "보냄"]
    assert len(sends) == count and all(entry[-1] == "sending" for entry in sends)
    assert len(_audits(rows)) == (0 if last[0] == "오류" else setup.get("presses", 1))


def test_the_check_before_sending_gets_every_rule(app, channel, monkeypatch, caplog):  # noqa: F811
    seen = []
    for side in SIDES:
        with monkeypatch.context() as patch:
            patch.setattr(side.flow, "allowed_from", lambda _lines: ("합성 값",))
            patch.setattr(side.flow, "_schedule_days", lambda _session, lines: ("합성 날", len(lines)))
            patch.setattr(side.flow, "date_rule_from", lambda _cfg, _today: "합성 규칙")
            seen.append(_press(side, app, monkeypatch, caplog, {"unread": ("rule_dates_from", "schedule_dates")},
                               {**EDITED, "text": LINKED}))
    assert seen[0] == seen[1]
    checks = [entry for entry in seen[1][1] if entry[0] == "검사"]
    assert len(checks) == 2 and checks[0][2] == checks[1][2]
    assert "합성 값" in checks[0][2]["allowed_numbers"][1] and checks[0][2]["rule_dates_from"] == "합성 규칙"
    assert checks[0][2]["schedule_dates"][1][0] == "합성 날"


# ── [흘리기] · [배우기로 바꾸기] ─────────────────────────────────────────
#: 이름 → (부를 함수, 앞 상태, 이미 배웠나, 나와야 할 코드, 남아야 할 끝난 꼴)
CHOICES = {
    "흘림": ("skip_learning", {}, False, "skipped", "discarded"),
    "보낸 답을 흘림": ("skip_learning", {"outcome": "direct", "send_state": "sent"}, False, "skipped", "discarded"),
    "배운 뒤 흘림": ("skip_learning", {}, True, "skipped_learned", "discarded"),
    "이미 흘림": ("skip_learning", {"outcome": "discarded"}, False, "skipped", "discarded"),
    "보내는 중 흘림": ("skip_learning", {"send_state": "sending"}, False, "checking", None),
    "되돌림": ("unskip_learning", {"outcome": "discarded"}, False, "unskipped_open", None),
    "보낸 답 되돌림": ("unskip_learning", {"outcome": "discarded", "send_state": "sent"}, False, "unskipped_sent", "direct"),
    "데스크 답 되돌림": ("unskip_learning", {"outcome": "discarded", "staff_reply_masked": "합성 답"}, False,
                  "unskipped_desk", None),
    "흘리지 않음": ("unskip_learning", {}, False, "not_skipped", None),
    "직접 답은 그대로": ("unskip_learning", {"outcome": "direct", "send_state": "sent"}, False, "not_skipped", "direct"),
    "결과 모름 되돌림": ("unskip_learning", {"outcome": "discarded", "send_state": "unknown"}, False, "checking", "discarded"),
}


def _choose(side, monkeypatch, caplog, name, before, learned, *, raced=False):
    start_over()
    on()
    turn_id, log = handed(FakeChannel()), []
    if before:
        _change(turn_id, **before)
    gate = side.handoff._open_for_choice

    def then_taken(*args, **kwargs):
        found = gate(*args, **kwargs)
        _change(turn_id, send_state="sending")
        return found

    caplog.clear()
    with monkeypatch.context() as patch, _database_log(log):
        if learned:
            patch.setattr(side.handoff, "used_ids", lambda _session: frozenset({turn_id}))
        if raced:
            patch.setattr(side.handoff, "_open_for_choice", then_taken)
        got = outcome(getattr(side.handoff, name), db_session, turn_id=turn_id, chat_id="uc-1", manager_id="mgr-7", now=NOW)
    return got, log, _messages(caplog), saved_rows()


@pytest.mark.parametrize("name", CHOICES)
def test_choosing_not_to_learn_changes_the_same_row(name, channel, monkeypatch, caplog):  # noqa: F811
    function, before, learned, code, left = CHOICES[name]
    old, new = (_choose(side, monkeypatch, caplog, function, before, learned) for side in SIDES)
    assert old == new
    assert new[0][1][1]["code"] == code and new[3]["cs_agent_turns"][0]["outcome"] == left


@pytest.mark.parametrize("function, before", [("skip_learning", {}), ("unskip_learning", {"outcome": "discarded"})])
def test_a_turn_that_starts_sending_meanwhile_is_left_alone(function, before, channel, monkeypatch, caplog):  # noqa: F811
    old, new = (_choose(side, monkeypatch, caplog, function, before, False, raced=True) for side in SIDES)
    assert old == new and new[3]["cs_agent_turns"][0]["outcome"] == before.get("outcome")


# ── 감사 원장 ────────────────────────────────────────────────────────────
def _audit(side, caplog, kind, user_id, broken):
    start_over()
    staff = user()
    if user_id == "직원":
        user_id = staff.id
    log = []
    caplog.clear()
    with _database_log(log), _audit_breaks(broken):
        if kind == "flow":
            result = side.flow.FlowResult("sent", 200, {"message_id": "남기지 않는 값"})
            got = outcome(side.flow._audited, db_session, "CS_AGENT_SEND", "7", user_id, result, manager_id=8, kind="handoff")
        elif kind == "plain":
            got = outcome(side.flow._audited, db_session, "CS_AGENT_SEND", 7, user_id, side.flow.FlowResult("failed", 502))
        else:
            result = side.detail.DetailResult("saved", 200, {"chars": 3, "seq": 1, "key": "남기지 않는 값"})
            got = outcome(side.detail._audit, db_session, "CS_AGENT_EDIT_DETAIL", 7, user_id, result)
    return got, log, _messages(caplog), saved_rows()


@pytest.mark.parametrize("broken", [False, True])
@pytest.mark.parametrize("user_id", ["직원", None])
@pytest.mark.parametrize("kind", ["flow", "plain", "detail"])
def test_the_audit_row_is_the_same_and_its_failure_keeps_the_result(kind, user_id, broken, channel, caplog):  # noqa: F811
    old, new = (_audit(side, caplog, kind, user_id, broken) for side in SIDES)
    assert old == new
    got, _log, written, rows = new
    saved = _audits(rows)
    if kind == "detail" and user_id is None:
        assert got[:2] == ("오류", "TypeError") and not saved
        return
    assert got[0] == "답" and len(saved) == (0 if broken else 1)
    assert [level for level, _text in written] == ([logging.WARNING] if broken else [])
    if saved:
        assert "남기지 않는 값" not in str(saved) and saved[0]["target_id"] == 7


def test_a_sent_reply_stays_sent_when_the_audit_row_cannot_be_saved(app, channel, monkeypatch, caplog):  # noqa: F811
    setup = {"presses": 2, "no_audit": True}
    old, new = (_press(side, app, monkeypatch, caplog, setup, {}) for side in SIDES)
    assert old == new
    assert [entry[0] for entry in new[1]].count("보냄") == 1 and not _audits(new[3])
    assert new[3]["cs_agent_turns"][0]["send_state"] == "sent"
