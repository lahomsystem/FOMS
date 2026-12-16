"""재시공 정산 줄 · 알림 계약 — 설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §4 알림 · §정산.

고정하는 것: 처음 시공비 · 처음 시공자는 그대로 · 재방문 줄은 정하기 전에는 합계 0 · 정하면 금액이 첫 시공자 줄에만 ·
운임(다녀온 날)에는 정하기와 상관없이 든다 · 취소 건은 줄이 없다 · 시공팀은 어떤 알림도 받지 않는다(사장님 지시
"그냥 시공팀은 알람을 안 받게 하자"). 이름 · 단가는 꾸민 것.
"""
from __future__ import annotations

import itertools

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.installer_pay.order_input import order_from_structured
from foms.services.installer_pay.remake_lines import decided_total, remake_visits_from
from foms.services.notifications import remake_notice
from foms.services.notifications.recipients import resolve_recipients_for_notification
from foms.services.orders import remake_state as rs
from models import Notification, Order, User
from tests.domains._installer_pay_support import D, calc, person

_seq = itertools.count(1)
RV_DAY = "2026-12-20"


@pytest.fixture(autouse=True)
def _switch_on(monkeypatch):
    """재방문 줄은 스위치를 켜야 생긴다(꺼지면 정산이 지금과 같다)."""
    monkeypatch.setenv(rs.FLAG, "true")


def _sd(*, amount=None, status=rs.MADE, workers=("이이", "박삼")):
    pay = {} if amount is None else {"amount": amount}
    return {"items": [{"uid": "a", "product_name": "붙박이장", "construction_date": D, "u": 4}],
            "shipment": {"construction_date": D, "construction_workers": list(workers), "main_installers": ["김일"]},
            "remake": {"current_cycle_id": "c1", "cycles": [
                {"cycle_id": "c1", "no": 1, "status": status, "items": [{"name": "붙박이장"}],
                 "visit": {"date": RV_DAY, "workers": list(workers)}, "pay": pay}]}}


def _order_in(sd):
    return order_from_structured(1, sd, status="CONSTRUCTION", units_of=lambda item: item.get("u", 4),
                                 workers_of=lambda item: (["김일"], False))


# ── 정산 ─────────────────────────────────────────────────
def test_first_pay_untouched_and_undecided_revisit_is_zero_but_counts_freight():
    c = calc([_order_in(_sd())])
    assert [(ln.worker, ln.day) for ln in c.lines.product_lines] == [("김일", D)]
    lines = c.lines.remake_lines
    assert [(ln.worker, ln.day, ln.amount, ln.decided) for ln in lines] == \
        [("이이", RV_DAY, 0, False), ("박삼", RV_DAY, 0, False)]
    assert decided_total(c.lines) == 0
    assert person(c, "이이").construction == 0
    visited = {k for k in c.lines.visits if k[1] == RV_DAY}
    assert len(visited) == 2    # 운임은 정하기 전에도 든다


def test_decided_amount_goes_to_first_worker_only():
    base = calc([_order_in(_sd())])
    c = calc([_order_in(_sd(amount=70_000))])
    lines = {ln.worker: ln for ln in c.lines.remake_lines}
    assert (lines["이이"].amount, lines["이이"].decided) == (70_000, True)
    assert (lines["박삼"].amount, lines["박삼"].decided) == (0, True)
    assert decided_total(c.lines) == 70_000
    assert person(c, "이이").construction == person(base, "이이").construction + 70_000
    assert person(c, "김일").construction == person(base, "김일").construction   # 처음 시공비 그대로


def test_cancelled_or_unscheduled_cycle_makes_no_line():
    assert remake_visits_from(_sd(status=rs.CANCELLED)) == ()
    sd = _sd()
    sd["remake"]["cycles"][0]["visit"] = {}
    assert remake_visits_from(sd) == ()
    assert calc([_order_in(sd)]).lines.remake_lines == []


# ── 알림 ─────────────────────────────────────────────────
def _user(team: str, *, role: str = "STAFF", lead: bool = False) -> User:
    n = next(_seq)
    user = User(username=f"remake-n-{n}", password=generate_password_hash("pw"), role=role, team=team,
                name=f"가짜{team}{n}", is_active=True, production_lead=lead or None)
    db_session.add(user)
    db_session.commit()
    return user


def _order() -> Order:
    order = Order(received_date="2026-11-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  erp_stage_code="CONSTRUCTION", structured_data={"workflow": {"stage": "CONSTRUCTION"}})
    db_session.add(order)
    db_session.commit()
    return order


@pytest.fixture
def _quiet(monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(remake_notice, "_push", lambda db, rows: None)
    monkeypatch.setattr(remake_notice, "_room", lambda db, order, text: sent.append(text))
    return sent


@pytest.mark.parametrize("kind", [remake_notice.TYPE_REGISTERED, remake_notice.TYPE_TO_FACTORY,
                                  remake_notice.TYPE_MADE])
def test_construction_team_gets_nothing(app, _quiet, kind):
    installer = _user("CONSTRUCTION")
    shipper = _user("SHIPMENT")
    lead = _user("PRODUCTION", lead=True)
    order = _order()
    made = remake_notice.notify(db_session, order, kind, no=1, items=["가짜 붙박이장"], actor_user_id=None)
    rows = db_session.query(Notification).filter_by(order_id=order.id, notification_type=kind).all()
    assert made == len(rows) >= 1
    who = {uid for row in rows for uid, _src in resolve_recipients_for_notification(db_session, row)}
    assert installer.id not in who
    assert all(row.target_team != "CONSTRUCTION" for row in rows)
    if kind == remake_notice.TYPE_TO_FACTORY:
        assert lead.id in who and shipper.id not in who
    else:
        assert shipper.id in who
    assert bool(_quiet) is (kind == remake_notice.TYPE_REGISTERED)


def test_message_has_name_and_item_only(_quiet):
    order = Order(id=1, customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1")
    text = remake_notice.message_text(order, no=2, items=["가짜 신발장"], what="접수했습니다")
    assert text == "가짜고객 — 재시공 2회 가짜 신발장: 접수했습니다"
    assert "010" not in text and "가짜로" not in text


@pytest.mark.parametrize("kind", [remake_notice.TYPE_REGISTERED, remake_notice.TYPE_MADE])
def test_shipment_and_admin_get_it_but_construction_admin_does_not(app, _quiet, kind):
    """사장님 답 "출고팀 + 관리자 둘 다" · 지시 "시공팀은 알람을 안 받게 하자" — 실제 알림 함(state)으로 확인한다."""
    from models import NotificationUserState
    shipper = _user("SHIPMENT")
    admin = _user("SALES", role="ADMIN")
    shipper_admin = _user("SHIPMENT", role="ADMIN")
    installer = _user("CONSTRUCTION")
    installer_admin = _user("CONSTRUCTION", role="ADMIN")
    order = _order()
    remake_notice.notify(db_session, order, kind, no=1, items=["가짜 붙박이장"], actor_user_id=None)
    ids = [r.id for r in db_session.query(Notification).filter_by(order_id=order.id, notification_type=kind)]
    got = [uid for (uid,) in db_session.query(NotificationUserState.user_id)
           .filter(NotificationUserState.notification_id.in_(ids))]
    assert shipper.id in got and admin.id in got
    assert got.count(shipper_admin.id) == 1     # 출고팀이면서 관리자여도 한 번만
    assert installer.id not in got and installer_admin.id not in got


def test_realtime_push_skips_construction_admin(app, monkeypatch):
    """화면에 바로 띄우는 알림도 시공팀(관리자 포함)은 뺀다."""
    sent: list[set] = []
    monkeypatch.setattr(remake_notice, "_room", lambda db, order, text: None)
    monkeypatch.setattr(remake_notice, "enqueue_push_for_notification", lambda nid, db=None: None)
    monkeypatch.setattr(remake_notice, "emit_erp_notification_to_users", lambda ids, payload: sent.append(set(ids)))
    admin = _user("SALES", role="ADMIN")
    installer_admin = _user("CONSTRUCTION", role="ADMIN")
    remake_notice.notify(db_session, _order(), remake_notice.TYPE_MADE, no=1, items=["가짜 붙박이장"])
    assert sent and admin.id in sent[0] and installer_admin.id not in sent[0]



def test_every_line_knows_whose_line_carries_the_money():
    """시공자가 여럿이면 줄마다 금액이 실리는 사람(payer)을 싣는다 — 화면은 그 사람 줄에만 금액 칸을 둔다."""
    c = calc([_order_in(_sd(amount=70_000, workers=("이이", "박삼")))])
    assert [(ln.worker, ln.amount, ln.payer) for ln in c.lines.remake_lines] == \
        [("이이", 70_000, "이이"), ("박삼", 0, "이이")]
