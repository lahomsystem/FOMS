"""나눈 함수 다섯(보내기 · 초안 검사 · 상담 목록 · 차례 선점 · Sentry 가리기)이 옛것과 같은지 견준다."""

from __future__ import annotations

import copy
import datetime
import importlib
import itertools
import logging
from decimal import Decimal
from types import SimpleNamespace

import pytest
import requests
from sqlalchemy import event, select

from db import db_session
from foms.persistence.main.models import CsAgentTurn
from tests.areas.assistant.old_and_new import outcome

NAMES = {
    "call": ("brain", "service.ai.call"),
    "spend": ("brain_spend", "service.ai.spend"),
    "latest": ("latest_models", "service.latest_models"),
    "draft": ("checks", "service.checks.draft"),
    "read": ("channel_read", "service.channel_read"),
    "turns": ("turns", "service.turns"),
    "sentry": ("runner_support", "schemas.runner_support"),
}
OLD, NEW = (SimpleNamespace(**{short: importlib.import_module(f"{package}.{pair[column]}")
                               for short, pair in NAMES.items()})
            for column, package in enumerate(("foms.services.cs_agent", "foms.areas.assistant")))
UTC = datetime.timezone.utc
NOW = datetime.datetime(2026, 11, 2, 3, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def _nothing_leaves(monkeypatch):
    """바깥으로 나가는 요청은 모두 실패로 본다."""
    def refuse(*_args, **_kwargs):
        raise AssertionError("바깥으로 나가면 안 된다")
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(requests.Session, "request", refuse)


def _messages(caplog):
    """남긴 기록의 단계와 글(로거 이름은 옛것과 새것이 다르다)."""
    found = [(record.levelno, record.getMessage()) for record in caplog.records]
    caplog.clear()
    return found


# ── 보내기 ───────────────────────────────────────────────────────────────
GOOD, BROKEN, NO_REASON = "end_turn", "schema_enforcement_failed", None
#: 첫 답 · 다시 보낸 답으로 넣을 것. 숫자는 그 상태 번호의 실패다.
ANSWERS = (GOOD, BROKEN, NO_REASON, 400, 404, 500)


def _send(side, monkeypatch, caplog, *, first, again, previous, strikes, left, wasted, realtime):
    """가짜 모델로 한 번 보내고, 결과 · 버린 돈 · 부른 차례 · 남긴 기록을 돌려준다."""
    log, script = [], [first, again]
    clock = iter([0.0, *([20.0 - left] * 9)])

    def attempts(_api, params, **kwargs):
        log.append(("보냄", dict(params), {key: value for key, value in kwargs.items() if key != "session"}))
        answer = script.pop(0)
        if isinstance(answer, int):
            raise side.spend.BrainUnavailable(f"fail_{len(log)}", status=answer)
        return SimpleNamespace(stop_reason=answer, order=len(log)), Decimal(len(log))

    def cost(response, *, model):
        log.append(("돈 셈", response.order, model))
        return "토큰", Decimal("0.25")

    def note(name):
        return lambda *args, **kwargs: log.append((name, args[1:], kwargs))

    with monkeypatch.context() as patch:
        patch.setattr(side.call, "_attempts", attempts)
        patch.setattr(side.call, "settle_spend", note("바로잡음"))
        patch.setattr(side.call, "time", SimpleNamespace(monotonic=lambda: next(clock)))
        patch.setattr(side.call.prompt, "usage_cost", cost)
        patch.setattr(side.latest, "resolve", lambda _session, model: side.latest.Pick(model + "-new", previous, strikes))
        patch.setattr(side.latest, "note_success", note("성공 셈"))
        patch.setattr(side.latest, "note_failure", note("실패 셈"))
        cfg = {"realtime_timeout_s": 20, "realtime_retries": 2, "batch_timeout_s": 20}
        try:
            response, took, reserve = side.call._send(
                None, {"model": "m", "max_tokens": 5}, realtime=realtime, session="세션", cap=Decimal(9), now=NOW,
                cfg=cfg, spend_key="돈 줄", wasted=wasted)
            result = (response.stop_reason, response.order, took, reserve)
        except side.spend.BrainUnavailable as exc:
            result = (type(exc).__name__, exc.code, exc.status, type(exc.__context__).__name__)
    return result, wasted, log, _messages(caplog)


@pytest.mark.parametrize("first", ANSWERS)
def test_sending_asks_and_pays_in_the_same_order(first, monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    for again, previous, strikes, left, keep, realtime in itertools.product(
            (GOOD, BROKEN, 400), ("m-old", None), (0, 2), (4.99, 5.0, 12.0), (True, False), (True, False)):
        case = dict(first=first, again=again, previous=previous, strikes=strikes, left=left, realtime=realtime)
        old, new = (_send(side, monkeypatch, caplog, wasted=[] if keep else None, **case) for side in (OLD, NEW))
        assert old == new, case


def test_a_broken_first_answer_is_paid_before_the_older_model_is_asked(monkeypatch, caplog):
    result, wasted, log, messages = _send(NEW, monkeypatch, caplog, first=BROKEN, again=GOOD, previous="m-old",
                                          strikes=0, left=5.0, wasted=[], realtime=True)
    assert [entry[0] for entry in log] == ["보냄", "돈 셈", "바로잡음", "보냄", "실패 셈"]
    assert result[:2] == (GOOD, 4) and wasted == [Decimal("0.25")] and len(messages) == 1


# ── 초안 검사 ────────────────────────────────────────────────────────────
DAY = datetime.date(2026, 11, 20)
MEMO = "이 손님은 지난번 시공 때 벽면 수평이 맞지 않아 다시 방문했다"
TALK, OTHER = "appNaverTalk", "appKakao"
#: (글, 넘기는 값, 나와야 하는 코드 하나). 코드가 None 이면 막히지 않아야 한다.
DRAFTS = [
    ("", {}, "empty"),
    ("네", {}, "empty"),
    ("안녕하세요 고객님, 확인 후 안내드리겠습니다.", {}, None),
    ("자세한 내용은 https://example.com/a 에서 보실 수 있습니다", {"medium": OTHER}, "link_not_allowed"),
    ("자세한 내용은 https://example.com/a 에서 보실 수 있습니다",
     {"medium": OTHER, "allowed_link_hosts": ["www.example.com", "example.com"]}, None),
    ("자세한 내용은 https://example.com/a 에서 보실 수 있습니다",
     {"medium": TALK, "allowed_link_hosts": ["example.com"]}, "talktalk_link"),
    ("자세한 내용은 https://example.com/a 에서 보실 수 있습니다",
     {"medium": "", "allowed_link_hosts": ["example.com"]}, "talktalk_link"),
    ("https://smartstore.naver.com/a 에서 보실 수 있습니다", {"medium": TALK}, None),
    ("금액은 150,000원입니다", {"medium": OTHER}, "number_not_allowed"),
    ("금액은 150,000원입니다", {"medium": OTHER, "allowed_numbers": [150000]}, None),
    ("금액은 150,000원입니다", {"medium": OTHER, "allowed_numbers": ["150,000원"], "human_only_amounts": True},
     "human_only_amount"),
    ("가로 1200mm 로 확인했습니다", {"customer_texts": ["가로 120cm 예요"], "same_values": True}, None),
    ("가로 1200mm 로 확인했습니다", {"customer_texts": ["가로 120cm 예요"]}, "number_not_allowed"),
    ("11월 20일로 적어 두었습니다", {}, "date_not_confirmed"),
    ("11월 20일로 적어 두었습니다", {"confirmed_dates": [DAY]}, None),
    ("11월 20일로 적어 두었습니다", {"rule_dates_from": datetime.date(2026, 11, 2)}, None),
    ("11월 20일 시공이 가능해 보입니다", {"schedule_dates": [DAY]}, None),
    ("11월 20일 시공이 가능합니다", {"schedule_dates": [DAY]}, "date_promise"),
    ("입금 계좌는 123-456-789012 입니다", {}, "account_number"),
    ("입금 계좌는 123-456-789012 입니다", {"allowed_accounts": ["123 456 789012"]}, None),
    ("지난번 시공 때 벽면 수평이 맞지 않아 다시 방문했습니다", {"private_snippets": [MEMO]}, "private_memo_leak"),
    ("지난번 시공 때 벽면 수평이 맞지 않아 다시 방문했습니다",
     {"private_snippets": [MEMO], "customer_texts": [None, MEMO, 3]}, None),
    ("무늬목 색상으로 준비하겠습니다", {"example_only_words": ["무늬목", "목"]}, "example_only_word"),
    ("좋아요 😀😀 https://example.com 150,000원 11월 20일 무늬목",
     {"example_only_words": ["무늬목"], "private_snippets": ["좋아요"]}, "link_not_allowed"),
]


@pytest.mark.parametrize("text, given, code", DRAFTS)
def test_draft_check_finds_the_same_problems(text, given, code):
    old, new = (outcome(side.draft.check_draft, text, brand="LAHOM", **given) for side in (OLD, NEW))
    assert old == new
    codes = NEW.draft.check_draft(text, brand="LAHOM", **given).codes
    assert code in codes if code else codes == ()


def test_draft_problems_keep_their_order():
    text = (f"할인해 드리겠습니다. {MEMO}. 무늬목 150,000원, 카카오톡으로 https://example.com/a 를 보내 드립니다")
    given = {"private_snippets": [MEMO], "example_only_words": ["무늬목"]}
    old, new = (side.draft.check_draft(text, brand="LAHOM", **given).codes for side in (OLD, NEW))
    assert old == new
    wanted = ["link_not_allowed", "talktalk_link", "number_not_allowed", "private_memo_leak", "example_only_word"]
    assert [code for code in new if code in wanted] == wanted


def test_draft_check_refuses_an_unknown_brand():
    old, new = (outcome(side.draft.check_draft, "안녕하세요", brand="없는 곳") for side in (OLD, NEW))
    assert old == new and new[0] == "오류"


# ── 상담 목록 ────────────────────────────────────────────────────────────
def _listed(side, caplog, cursors, *, take=None, **given):
    """쪽마다 다음 자리(cursor)를 정해 두고 끝까지(또는 ``take`` 개만) 읽는다."""
    calls, reader = [], object.__new__(side.read.OpenApiReader)

    def one_page(brand, **asked):
        calls.append((brand, asked))
        index = len(calls)
        return side.read.ChatPage([f"상담 {index}-1", f"상담 {index}-2"], cursors[(index - 1) % len(cursors)])

    reader.list_user_chats = one_page
    result = outcome(lambda: list(itertools.islice(reader.iter_user_chats("LAHOM", **given), take)))
    return result, calls, _messages(caplog)


@pytest.mark.parametrize("cursors", [[None], ["a", None], ["a", "a", None], ["a", "b", "c", "d"], ["a", "", "b"]])
@pytest.mark.parametrize("days", [0, 1, 30, 31, 75])
def test_chat_list_reads_the_same_pages(cursors, days, caplog):
    span = {"changed_from": NOW, "changed_to": NOW + datetime.timedelta(days=days)}
    for state, pages, take in itertools.product((None, "opened"), (0, 1, 3), (None, 1, 3)):
        old, new = (_listed(side, caplog, cursors, take=take, state=state, max_pages=pages, **span)
                    for side in (OLD, NEW))
        assert old == new, (state, pages, take)


def test_chat_list_warns_only_when_the_page_limit_is_reached(caplog):
    span = {"changed_from": NOW, "changed_to": NOW + datetime.timedelta(days=1), "state": "opened", "max_pages": 2}
    assert len(_listed(NEW, caplog, ["a", "b"], **span)[2]) == 1
    assert _listed(NEW, caplog, ["a", None], **span)[2] == []


def test_chat_list_refuses_a_time_without_a_zone_only_when_read(caplog):
    span = {"changed_from": NOW.replace(tzinfo=None), "changed_to": NOW}
    old, new = (_listed(side, caplog, [None], **span) for side in (OLD, NEW))
    assert old == new and new[0][0] == "오류" and new[1] == []


# ── 차례 선점 ────────────────────────────────────────────────────────────
CLAIM = {"brand": "LAHOM", "chat_id": "chat-1", "last_user_message_id": "msg-1", "now": NOW}
#: 미리 있는 줄(상태, 시도 수). None 이면 없는 것.
ROWS = [None, ("failed", 1), ("failed", 2), ("failed", 3), ("failed", 99), ("claimed", 1), ("posted", 1)]


def _claim(side, row, **changed):
    """같은 출발선에서 선점하고 답 · DB 에 보낸 문장 · 남은 줄을 돌려준 뒤 되돌린다."""
    session, sent = db_session, []
    if row is not None:
        before = datetime.datetime(2026, 11, 1)
        session.add(CsAgentTurn(brand="LAHOM", chat_id="chat-1", last_user_message_id="msg-1", state=row[0],
                                attempts=row[1], error_code="old_error", created_at=before, updated_at=before))
        session.flush()

    def watch(_conn, _cursor, statement, parameters, *_rest):
        sent.append((statement, repr(parameters)))

    engine = session.get_bind()
    event.listen(engine, "before_cursor_execute", watch)
    try:
        result = outcome(lambda: _claimed(side, side.turns.claim_turn(session, **{**CLAIM, **changed})))
    finally:
        event.remove(engine, "before_cursor_execute", watch)
    rows = [tuple(found) for found in session.execute(select(CsAgentTurn.__table__))]
    session.rollback()
    return result, sent, rows


def _claimed(side, turn):
    return turn and (turn.id, turn.state, turn.attempts, turn.error_code, getattr(turn, side.turns._CLAIM_ATTR))


@pytest.mark.parametrize("row", ROWS)
@pytest.mark.parametrize("changed", [
    {}, {"owner": "loop:host:1", "ttl": datetime.timedelta(minutes=7)}, {"held_out_percent": 100},
])
def test_claiming_sends_the_same_statements_and_leaves_the_same_row(app, row, changed):
    old, new = (_claim(side, row, **changed) for side in (OLD, NEW))
    assert old == new
    assert new[1], "DB 에 보낸 문장이 적혀야 견준 것이다"
    taken = row is None or (row[0] == "failed" and row[1] < NEW.turns.MAX_ATTEMPTS)
    assert (new[0][1] is not None) == taken


@pytest.mark.parametrize("changed", [
    {"brand": "없는 곳"}, {"chat_id": "빈 칸 있음"}, {"last_user_message_id": None}, {"owner": "빈 칸 있음"},
    {"owner": ""}, {"now": NOW.replace(tzinfo=None)}, {"brand": "없는 곳", "chat_id": None, "owner": ""},
    {"chat_id": None, "owner": ""}, {"owner": "", "now": NOW.replace(tzinfo=None)},
])
def test_claiming_refuses_wrong_values_before_touching_the_db(app, changed):
    old, new = (_claim(side, None, **changed) for side in (OLD, NEW))
    assert old == new and new[0][0] == "오류" and new[1:] == ([], [])


def test_claiming_refuses_an_unknown_kind_of_db():
    session = SimpleNamespace(get_bind=lambda: SimpleNamespace(dialect=SimpleNamespace(name="mysql")))
    old, new = (outcome(side.turns.claim_turn, session, **CLAIM) for side in (OLD, NEW))
    assert old == new and new[1] == "RuntimeError"


# ── Sentry 가리기 ────────────────────────────────────────────────────────
ENTRY = {"type": "ValueError", "value": "손님 글", "stacktrace": {"frames": [
    {"function": "f", "vars": {"a": 1}}, "꼴이 다른 프레임", {"function": "g"}]}}
EVENTS = [
    None, "글", {}, {"exception": None}, {"exception": {}}, {"exception": {"values": "글"}},
    {"exception": {"values": [ENTRY, None, "글", {"value": "글", "stacktrace": None}, ENTRY]}},
    {"threads": {"values": [ENTRY, 3, {"value": "글", "stacktrace": {"frames": None}}, {"stacktrace": []}]}},
    {"exception": {"values": [ENTRY]}, "threads": {"values": [ENTRY]}, "message": "그대로"},
]


@pytest.mark.parametrize("given", EVENTS)
def test_sentry_event_loses_the_same_parts(given):
    old, new = copy.deepcopy(given), copy.deepcopy(given)
    assert OLD.sentry.drop_frame_locals(old) is old
    assert NEW.sentry.drop_frame_locals(new) is new
    assert old == new
    assert "vars" not in repr(new)
