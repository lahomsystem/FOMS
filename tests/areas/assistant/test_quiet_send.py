"""보내기 · 직원 알림 · 말 끝남 · 작은 창의 드문 갈래를 옛 함수와 새 함수에 똑같이 태워 견준다.

데이터베이스와 채널톡은 부른 차례를 적는 가짜로 바꾼다.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from sqlalchemy.exc import SQLAlchemyError

from tests.areas.assistant.test_quiet_learning import NOW, TODAY, boom, both, note

ROW = SimpleNamespace(id=7, brand="LAHOM", chat_id="chat1", memo_message_id="memo1", last_user_message_id="u1",
                      rewrite_count=0, rewrite_state=None, send_state=None)
REQUEST = SimpleNamespace(turn_id=7, user_id=1, token="t", manager_id=None, chat_id=None, mode="edit",
                          shown_ms=None)


def _stop(log):
    return SimpleNamespace(check=lambda: log.append("멈춤 살핌"), reader_sleep=None)


def test_a_second_click_that_loses_the_claim(monkeypatch, caplog):
    def stubs(_module, log):
        return {"_gate": lambda *_a, **_k: (ROW, None), "_closed": lambda _r: None, "_validate": lambda _r: None,
                "chat_busy": lambda *_a: False, "start_sending": note(log, "start", False)}

    def run(module, session):
        return module._send_turn(session, REQUEST, secret_key="k", now=NOW, reader="읽개", sender=None)

    assert both(monkeypatch, caplog, "send_flow", run, stubs)[0][0] == "답"


def test_a_note_that_cannot_be_masked_is_refused(monkeypatch, caplog):
    def stubs(module, log):
        return {"_gate": lambda *_a, **_k: (ROW, None), "_closed": lambda _r: None,
                "read_settings": lambda *_a, **_k: {"realtime_enabled": True},
                "draft_mode": lambda _s: module.DRAFT_MEMO, "masked_or_none": boom(module.MaskLeak({"phone": 1}))}

    def run(module, session):
        return module.request_rewrite(session, turn_id=7, user_id=1, token="t", note="더 짧게", secret_key="k",
                                      now=NOW)

    assert both(monkeypatch, caplog, "send_flow", run, stubs)[0][0] == "답"


@pytest.mark.parametrize("days", [None, (TODAY,), ()])
def test_schedule_days_come_from_the_urgent_read(monkeypatch, caplog, days):
    read = None if days is None else SimpleNamespace(days=days)

    def stubs(_module, log):
        return {"read_settings": lambda *_a, **_k: {}, "schedule_on": lambda _c: True,
                "customer_texts": lambda _l: ("문 언제 오나요",), "get_today_kst": lambda: TODAY,
                "read_urgent": note(log, "read_urgent", read)}

    def run(module, session):
        return module._schedule_days(session, [])

    assert both(monkeypatch, caplog, "send_flow", run, stubs)[0][0] == "답"


@pytest.mark.parametrize("rows, stopping", [((), False), (("a", "b"), False), (("a",), True)])
def test_reconcile_opens_a_reader_only_when_needed(monkeypatch, caplog, rows, stopping):
    logs = []

    def stubs(_module, log):
        logs.append(log)
        return {"_pending": lambda *_a: list(rows), "OpenApiReader": note(log, "reader", "읽개"),
                "reconcile_turn": note(log, "turn", "sent")}

    def run(module, session):
        stop = _stop(logs[-1]) if stopping else None
        return module.reconcile_sends(session, now=NOW, reader=None, stop=stop)

    assert both(monkeypatch, caplog, "send_record", run, stubs)[0][0] == "답"


@pytest.mark.parametrize("case", ["read_failed", "no_memo", "stale"])
def test_send_page_when_the_chat_moved_on(monkeypatch, caplog, case):
    def stubs(module, log):
        lines = (boom(module.ChannelReadError("x", status=503)) if case == "read_failed" else note(log, "읽음", []))
        return {"read_lines": lines, "freshness": lambda *_a: "stale_new_message" if case == "stale" else None,
                "OpenApiReader": note(log, "reader", "읽개")}

    def run(module, _session):
        return module._with_draft({"token": "t", "blocked": None}, ROW, None)

    assert both(monkeypatch, caplog, "send_view", run, stubs)[0][0] == "답"


def test_draft_alert_without_any_receiver(monkeypatch, caplog):
    def stubs(_module, _log):
        on = {"staff_push_enabled": True, "send_buttons_enabled": True}
        return {"read_settings": lambda *_a, **_k: on, "in_business_hours": lambda *_a: True,
                "recipients": lambda _s: []}

    def run(module, session):
        return module.notify_draft_ready(session, turn_id=7, brand="LAHOM", chat_id="chat1", now=NOW)

    assert both(monkeypatch, caplog, "staff_alert", run, stubs)[0][0] == "답"


@pytest.mark.parametrize("failure", ["stopped", "error", "nothing"])
def test_turn_end_judge_failures(monkeypatch, caplog, failure):
    def stubs(_module, _log):
        return {"turn_end_mode": lambda _c: "on"}

    def run(module, session):
        judge = (lambda *_a, **_k: None) if failure == "nothing" else boom(
            module.PassStopped() if failure == "stopped" else KeyError("x"))
        chats = {"chat1": SimpleNamespace(last_user_at=module.naive_utc(NOW.replace(hour=1)))}
        memory: dict = {}
        out = module.judge_pending(session, [("chat1", "u1")], chats, cfg={module.FAST_FIELD: 0}, now=NOW,
                                   memory=memory, stop=SimpleNamespace(check=lambda: None, reader_sleep=None),
                                   reader="읽개", judge=judge)
        return out, sorted(memory.values())

    answer = both(monkeypatch, caplog, "turn_end", run, stubs)[0]
    assert answer[0] == ("오류" if failure == "stopped" else "답")


# ── 채널톡 작은 창 ────────────────────────────────────────────────────────
def test_a_choice_that_fails_is_reported_in_one_line(monkeypatch, caplog):
    def stubs(_module, _log):
        return {"_decide_one": boom(KeyError("손님 글"))}

    def run(module, session):
        return module._decide(session, 7, {"with_action": 3}, 1, NOW)

    answer = both(monkeypatch, caplog, "wam_functions", run, stubs)
    assert answer[0][0] == "답" and "손님 글" not in str(answer[2])


@pytest.mark.parametrize("method", ["GET", "SEND"])
def test_the_window_answers_when_the_database_fails(monkeypatch, caplog, method):
    def stubs(_module, _log):
        broken = boom(SQLAlchemyError("x"))
        return {"_get": broken, "_send": broken, "_turn": lambda _p: 7, "_chat": lambda _p: "chat1"}

    def run(module, session):
        return module.handle(getattr(module, method), {}, "9", session=session, secret_key="k", now=NOW)

    assert both(monkeypatch, caplog, "wam_functions", run, stubs)[0][0] == "답"
