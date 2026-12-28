"""생산으로 안 넘긴 주문 알림(2026-12-16) — 시공일이 오늘~모레인데 아직 고객컨펌 단계인 주문을 도면팀에 하루 한 번 알린다.

대상과 음성 대조군(사흘 뒤 · 생산 단계 · 날짜 아님 · 보류), 9시 전, 같은 날 두 번째, 다음 날, 받는 사람(담당 · 팀 전체),
본문, 푸시 등록, 루프 배선을 가른다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import itertools

from db import db_session
from foms.services.notifications import drawing_handoff_due as mod
from models import Notification, Order
from tests.domains.test_loop_heartbeat_wiring import _REPO_ROOT, _load
from tests.support.users import create_user
from foms.services.notifications.link_target import open_target

_n = itertools.count(1)
TYPE = "DRAWING_HANDOFF_DUE"
TODAY = datetime.date(2026, 12, 16)


def _at(day: datetime.date = TODAY, hour: int = 9) -> datetime.datetime:
    return datetime.datetime(day.year, day.month, day.day, hour, 5)


def _drafter():
    return create_user(f"hd-draw-{next(_n)}", role="STAFF", team="DRAWING", name="도면담당")


def _order(*, days: int | None = 1, stage="CONFIRM", status="CONFIRM", assignees=None, raw_date=None, name="반올림건축"):
    date_text = raw_date if raw_date is not None else (TODAY + datetime.timedelta(days=days)).isoformat()
    sd = {"parties": {"customer": {"name": name}}, "workflow": {"stage": stage}}
    if assignees:
        sd["assignments"] = {"drawing_assignee_user_ids": list(assignees)}
    order = Order(received_date=TODAY.isoformat(), customer_name=name, phone="010-7", address="서울", product="붙박이장",
                  status=status, is_erp_order=True, erp_stage_code=stage, erp_construction_date=date_text,
                  structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _rows(oid):
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=oid, notification_type=TYPE).all()


def _run(now):
    got = mod.remind_confirm_orders_near_construction(db_session, now=now)
    db_session.commit()
    return got


# ── 본문 · 등록 ──────────────────────────────────────────────────────────────

def test_본문은_시공일과_고객명과_주문번호를_담는다():
    order = Order(id=6385, customer_name="반올림건축")
    assert mod.build_message(order, datetime.date(2026, 12, 17)) == (
        "시공일이 12/17인데 아직 생산으로 넘기지 않았어요 · 반올림건축 #6385")
    assert mod.build_message(Order(id=5, customer_name=""), datetime.date(2026, 1, 2)) == (
        "시공일이 1/2인데 아직 생산으로 넘기지 않았어요 · #5")
    assert mod.NOTIFICATION_TYPE == TYPE


def test_푸시_유형이_등록돼_있고_누르면_도면_작업실로_간다():
    from foms.services.notifications import push_sender as ps

    assert TYPE in ps._DEFAULT_P1_TYPES
    assert ps._generic_title(False, TYPE) == "생산 안 넘김"  # 폰 제목은 push_text 표(2026-12-17 §4-1)
    assert "생산으로 안 넘겼습니다" in ps._generic_body(False, TYPE)
    notif = Notification(order_id=77, notification_type=TYPE, title=mod.TITLE, message="글")
    assert open_target(notif, None, None, phone=True).url == "/erp/drawing-workbench/77"


# ── 대상 · 음성 대조군 ────────────────────────────────────────────────────────

def test_시공일이_오늘부터_모레까지인_고객컨펌_주문만_알린다(app):
    hits = [_order(days=d) for d in (0, 1, 2)]
    misses = [
        _order(days=3),                                   # 사흘 뒤
        _order(days=-1),                                  # 어제(이미 지남)
        _order(days=1, stage="PRODUCTION", status="PRODUCTION"),  # 이미 넘김
        _order(days=1, stage="DRAWING", status="DRAWING"),        # 아직 도면 단계
        _order(raw_date="미정"),                           # 날짜 아님
        _order(days=1, status="ON_HOLD"),                 # 보류
        _order(days=1, status="CANCELLED"),               # 취소
    ]
    got = _run(_at())
    assert got["reminded"] == 3
    for oid in hits:
        assert len(_rows(oid)) == 1, oid
    for oid in misses:
        assert _rows(oid) == [], oid


def test_9시_전에는_알리지_않는다(app):
    oid = _order(days=1)
    got = _run(_at(hour=8))
    assert got == {"checked": 0, "reminded": 0, "created_notification_ids": [], "recipient_user_ids": []}
    assert _rows(oid) == []


def test_같은_날_두_번째_바퀴는_다시_알리지_않고_다음_날엔_다시_알린다(app):
    oid = _order(days=1)
    assert _run(_at())["reminded"] == 1
    assert _run(_at(hour=15))["reminded"] == 0
    assert len(_rows(oid)) == 1
    assert _run(_at(TODAY + datetime.timedelta(days=1)))["reminded"] == 1  # 하루 지나도 아직 안 넘겼으면 또
    assert len(_rows(oid)) == 2


# ── 받는 사람 ────────────────────────────────────────────────────────────────

def test_도면_담당이_있으면_담당에게만_간다(app):
    drafter = _drafter()
    drafter_id = drafter.id
    oid = _order(days=2, assignees=[drafter_id])
    got = _run(_at())
    rows = _rows(oid)
    assert [(r.target_type, r.target_user_id) for r in rows] == [("USER", drafter_id)]
    assert rows[0].title == f"{mod.TITLE} — 반올림건축"  # 종 목록 제목 꼴: 무슨 일 — 고객 이름(2026-12-17)
    assert rows[0].facts is None or rows[0].facts.get("date")
    expected_day = TODAY + datetime.timedelta(days=2)
    assert rows[0].message == f"시공일이 {expected_day.month}/{expected_day.day}인데 아직 생산으로 넘기지 않았어요 · 반올림건축 #{oid}"
    assert drafter_id in got["recipient_user_ids"]


def test_담당이_없으면_도면팀_전체에게_간다(app):
    oid = _order(days=0)
    _run(_at())
    assert [(r.target_type, r.target_team) for r in _rows(oid)] == [("ORDER", "DRAWING")]


# ── 루프 배선 ────────────────────────────────────────────────────────────────

def test_알림_루프가_부르고_실패해도_다른_알림을_막지_않는다(app, monkeypatch):
    runner = _load(_REPO_ROOT / "scripts" / "maintenance" / "run_notification_escalation.py")
    calls = []

    def boom(db):
        calls.append(db)
        raise RuntimeError("handoff boom")

    monkeypatch.setattr(runner.drawing_handoff_due, "remind_confirm_orders_near_construction", boom)
    with app.app_context():
        result = runner._sweep_once(False)
    assert calls and result["drawing_handoff_due"] == {"error": "sweep_failed"}
    assert "partner_statement_reminder" in result and "error" not in result["partner_statement_reminder"]
