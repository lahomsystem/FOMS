"""시공일 안내 한 통을 보내는 일이 옛 코드와 새 코드에서 같은지 본다. 벤더로 나가는 곳은 양쪽 모두 가짜다."""

from __future__ import annotations

import copy
import datetime

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.areas.alimtalk.service import construction as new
from foms.areas.alimtalk.service import send as new_send
from foms.services import kakao_alimtalk as old_send
from foms.services import kakao_alimtalk_construction as old
from models import Order, PartnerOrg, SecurityLog, User

NOW = datetime.datetime(2026, 9, 10, 3, 0, 0)
READY = {"FOMS_GRAFT_CONSTRUCTION_ALIMTALK_ENABLED": "1", "SOLAPI_API_KEY": "k", "SOLAPI_API_SECRET": "s", "SOLAPI_SENDER_PHONE": "0200000000",
         "SOLAPI_PF_ID_HAUD": "PF-H", "SOLAPI_TEMPLATE_CONSTRUCTION_ID_HAUD": "TPL-H"}
SD = {"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": "홍길동", "phone": "010-0000-0000"}, "orderer": {"name": "김철수"}},
      "schedule": {"construction": {"date": "2026-09-20", "time": "오전"}}}


@pytest.fixture
def send(app, monkeypatch, caplog):
    """같은 주문을 옛 코드와 새 코드로 보내고 답 · 나간 것 · 저장된 값 · 보안 기록 · 로그 · SQL 을 견준다."""
    caplog.set_level("INFO", logger=old.logger.name)
    for name in ("SOLAPI_SENDER_PHONE_HAUD", "SOLAPI_SENDER_PHONE_LAHOM"):
        monkeypatch.delenv(name, raising=False)
    for name, value in READY.items():
        monkeypatch.setenv(name, value)
    for home in (old, new):
        monkeypatch.setattr(home, "now_utc_naive", lambda: NOW)

    def run(home, reply, times, manual_by, source, **columns):
        order = Order(**{"received_date": NOW.date(), "customer_name": "홍길동", "phone": "010-0000-0000", "address": "서울", "product": "가구",
                         "status": "PRODUCTION", "is_erp_order": True, "structured_data": copy.deepcopy(SD), **columns})
        db_session.add(order)
        db_session.commit()
        number, sent, said, steps = order.id, [], [], []

        def fake(**kwargs):
            sent.append(kwargs)
            if isinstance(reply, Exception):
                raise reply
            return reply

        for base in (old_send, new_send):
            monkeypatch.setattr(base, "_solapi_send", fake)
        caplog.clear()
        block = home.order_block(order), home.block_reason(order)

        def opened(real=home.base.open_session):
            """새로 연 DB 창구가 저장 · 되돌리기 · 닫기를 한 차례를 적는다."""
            session = real()
            for name in ("commit", "rollback", "close"):
                def told(name=name, act=getattr(session, name)):
                    steps.append(name)
                    return act()

                setattr(session, name, told)
            return session

        monkeypatch.setattr(home.base, "open_session", opened)

        def note(conn, cursor, statement, *rest):
            said.append(statement)

        event.listen(engine, "before_cursor_execute", note)
        try:
            answers = [home.send_construction_alimtalk(number, manual_by=manual_by, dedupe_key="열쇠", source=source) for _ in range(times)]
        except LookupError as error:
            answers = [repr(error)]
        finally:
            event.remove(engine, "before_cursor_execute", note)
        db_session.expire_all()
        audits = [(a.user_id, a.action, a.message.replace(f"#{number}", "#N"), a.detail) for a in db_session.query(SecurityLog).filter_by(target_id=number)]
        logs = [(r.name, r.levelname, r.getMessage().replace(f"order={number}", "order=N")) for r in caplog.records]
        return block, answers, sent, db_session.get(Order, number).structured_data, audits, logs, said, steps

    def both(reply="M1", times=1, manual_by=None, source="erp_action:9", **columns):
        before, after = (run(home, reply, times, manual_by, source, **columns) for home in (old, new))
        assert after == before
        return after

    return both


@pytest.mark.parametrize("reply, error", [("M1", None), (None, None), (TimeoutError("늦음"), "network"), (RuntimeError("모름"), "unknown")])
def test_one_message_same(send, reply, error):
    _, answers, sent, saved, audits, *_ = send(reply)
    assert answers[0]["error"] == error == saved[new.HISTORY_KEY]["error"]
    assert len(sent) == len(audits) == 1 and saved[new.HISTORY_KEY]["dedupe_key"] == "열쇠"


def test_sent_by_a_person_same(send):
    """직원이 손으로 보내면 이력과 보안 기록에 그 직원이 남고, 어디서 보냈는지 모르면 그 칸을 만들지 않는다."""
    person = User(username="hong", password="x", name="홍길동", role="STAFF")
    db_session.add(person)
    db_session.commit()
    number = person.id
    _, _, _, saved, audits, *_ = send(manual_by=number, source=None)
    assert saved[new.HISTORY_KEY]["sent_by"] == number and saved[new.HISTORY_KEY]["sent_by_name"] == "홍길동"
    assert audits[0][0] == number and "source" not in audits[0][3]


def test_broken_history_rolls_back_same(send, monkeypatch):
    """이력을 적다가 넘어지면 되돌리고 닫은 뒤 오류를 그대로 올린다."""
    def broken(*args, **kwargs):
        raise LookupError("이력을 못 적음")

    for home in (old, new):
        monkeypatch.setattr(home, "_record", broken)
    _, answers, _, saved, audits, _, _, steps = send()
    assert "이력을 못 적음" in answers[0] and steps == ["rollback", "close"]
    assert new.HISTORY_KEY not in saved and not audits


def test_second_call_sends_nothing_same(send):
    assert len(send(times=2)[2]) == 1


@pytest.mark.parametrize("columns", [
    {"status": "DELETED"}, {"status": "DRAFT"}, {"structured_data": {}}, {"structured_data": {**SD, "schedule": {}}},
    {"structured_data": {**SD, "parties": {"customer": {"name": "홍길동", "phone": ""}}}},
    {"structured_data": {**SD, "parties": {"customer": {"phone": "010-0000-0000"}, "orderer": {"name": "라홈"}}}}])
def test_blocked_orders_same(send, columns):
    (_, reason), answers, sent, *_ = send(**columns)
    assert reason and answers[0] == {"sent": False, "error": reason} and sent == []


def test_partner_order_same(send):
    org = PartnerOrg(name="합성 협력사")
    db_session.add(org)
    db_session.commit()
    assert send(partner_org_id=org.id)[0][0] == "partner_order"


@pytest.mark.parametrize("missing", list(READY))
def test_missing_setting_same(send, monkeypatch, missing):
    monkeypatch.delenv(missing)
    send()
