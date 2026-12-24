"""고객컨펌 완료 알림(사장님 2026-12-15) — 영업이 [고객컨펌 완료]를 누르면 도면팀에 알림이 간다.

받는 사람(도면 담당자 · 누른 본인 제외 · 담당이 없으면 도면팀 전체 · 영업 담당은 뺀다), 본문, 푸시 등록, 라우트에서
단계가 고객컨펌(CONFIRM)일 때만 만들어지는지를 가른다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import itertools
from datetime import date

import pytest

import foms.api.drawing.erp_orders_draftsman as draftsman_api
from db import db_session
from foms.services.notifications import drawing_customer_confirmed as mod
from models import Notification, Order
from tests.support.users import create_user
from foms.services.notifications.link_target import open_target

_n = itertools.count(1)
TYPE = "DRAWING_CUSTOMER_CONFIRMED"


def _sales():
    return create_user(f"cc-sales-{next(_n)}", role="MANAGER", team="SALES", name="확정영업")


def _drafter():
    return create_user(f"cc-draw-{next(_n)}", role="STAFF", team="DRAWING", name="도면담당")


def _login(client, user):
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _order(*, stage="DRAWING", assignees=None):
    order = Order(received_date=date.today().strftime("%Y-%m-%d"), customer_name="컨펌고객", phone="010-7",
                  address="서울", product="붙박이장", status=stage, manager_name="확정영업", is_erp_order=True,
                  erp_stage_code=stage, structured_data={})
    db_session.add(order)
    db_session.commit()
    key = f"orders/{order.id}/drawing_wizard/exports/v1.png"
    sd = {
        "parties": {"customer": {"name": "컨펌고객"}, "manager": {"name": "확정영업"}},
        "workflow": {"stage": stage},
        "drawing_status": "TRANSFERRED",
        "drawing_current_files": [{"key": key, "filename": "v1.png"}],
        "drawing_transfer_history": [{"action": "TRANSFER", "files": [{"key": key}], "previous_current_files": []}],
        "quests": [{
            "stage": "CONFIRM", "title": "고객 컨펌", "description": "", "owner_team": "SALES", "owner_person": "",
            "status": "OPEN", "required_approvals": ["CS", "SALES"], "team_approvals": {},
            "approval_mode": "assignee",
            "assignee_approval": {"approved": False, "approved_by": None, "approved_by_name": None,
                                  "approved_at": None},
            "created_at": "2026-09-16T00:00:00", "updated_at": "2026-09-16T00:00:00",
        }],
    }
    if assignees:
        sd["assignments"] = {"drawing_assignee_user_ids": list(assignees)}
    order.structured_data = sd
    db_session.commit()
    return order.id


def _rows(oid):
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=oid, notification_type=TYPE).all()


@pytest.fixture
def finalized(monkeypatch):
    """커밋 뒤 마무리(푸시 · 실시간)는 밖으로 안 나가게 막고 넘겨받은 줄 번호만 모은다."""
    calls: list[list[int]] = []
    monkeypatch.setattr(draftsman_api, "finalize_drawing_customer_confirmed_alert",
                        lambda db, rows, **_kw: calls.append([r.id for r in rows or []]))
    return calls


def _confirm(client, oid):
    return client.post(f"/api/orders/{oid}/confirm-drawing-receipt", json={})


# ── 본문 · 등록 ──────────────────────────────────────────────────────────────

def test_본문은_고객명과_할_일과_누른_사람을_담는다():
    assert mod.build_message("컨펌고객", "확정영업") == (
        "컨펌고객 — 고객컨펌이 끝났어요. 최종 도면을 올리고 생산으로 넘겨 주세요. (확정영업)")
    assert mod.build_message("", "") == "고객컨펌이 끝났어요. 최종 도면을 올리고 생산으로 넘겨 주세요."
    assert mod.NOTIFICATION_TYPE == TYPE


def test_푸시_유형이_등록돼_있고_누르면_도면_작업실로_간다():
    from foms.services.notifications import push_sender as ps

    assert TYPE in ps._DEFAULT_P1_TYPES
    assert ps._generic_title(False, TYPE) == "고객컨펌 완료"
    assert "생산으로 넘겨" in ps._generic_body(False, TYPE)
    notif = Notification(order_id=77, notification_type=TYPE, title="고객컨펌 완료", message="글")
    assert open_target(notif, None, None, phone=True).url == "/erp/drawing-workbench/77"


# ── 받는 사람 ────────────────────────────────────────────────────────────────

def test_도면_담당자에게만_가고_누른_본인과_영업_담당은_뺀다(app):
    actor = _sales()
    drafter = _drafter()
    oid = _order(assignees=[drafter.id, actor.id])
    rows = mod.apply_drawing_customer_confirmed_alert(
        db_session, db_session.get(Order, oid), actor_user_id=actor.id, actor_name="확정영업")
    db_session.commit()
    assert [(r.target_type, r.target_user_id) for r in rows] == [("USER", drafter.id)]
    assert rows[0].title == "고객컨펌 완료" and "(확정영업)" in rows[0].message
    assert len(_rows(oid)) == 1, "주문 담당 영업 몫 줄은 만들지 않는다"


def test_담당이_없으면_도면팀_전체에게_간다(app):
    actor = _sales()
    oid = _order()
    rows = mod.apply_drawing_customer_confirmed_alert(
        db_session, db_session.get(Order, oid), actor_user_id=actor.id, actor_name="확정영업")
    db_session.commit()
    assert [(r.target_type, r.target_team) for r in rows] == [("ORDER", "DRAWING")]


def test_담당이_누른_본인뿐이면_도면팀_전체에게_간다(app):
    actor = _sales()
    oid = _order(assignees=[actor.id])
    rows = mod.apply_drawing_customer_confirmed_alert(
        db_session, db_session.get(Order, oid), actor_user_id=actor.id, actor_name="확정영업")
    assert [(r.target_type, r.target_team) for r in rows] == [("ORDER", "DRAWING")]


# ── 라우트 ───────────────────────────────────────────────────────────────────

def test_확정하면_단계가_고객컨펌일_때_알림_줄이_만들어지고_커밋_뒤_마무리가_불린다(client, finalized):
    actor = _sales()
    drafter = _drafter()
    drafter_id = drafter.id
    _login(client, actor)
    oid = _order(assignees=[drafter_id])
    res = _confirm(client, oid)
    assert res.status_code == 200, res.get_json()
    assert res.get_json()["new_stage"] == "CONFIRM"
    rows = _rows(oid)
    assert [r.target_user_id for r in rows] == [drafter_id]
    assert "컨펌고객" in rows[0].message and "생산으로 넘겨" in rows[0].message
    assert finalized == [[rows[0].id]]


def test_생산_뒤_재확정은_알림을_만들지_않는다(client, finalized):
    _login(client, _sales())
    oid = _order(stage="PRODUCTION")
    res = _confirm(client, oid)
    assert res.status_code == 200, res.get_json()
    assert res.get_json()["new_stage"] != "CONFIRM"
    assert _rows(oid) == [] and finalized == []


def test_막힌_확정은_알림이_없다(client, finalized):
    _login(client, _sales())
    oid = _order()
    sd = dict(db_session.get(Order, oid).structured_data)
    sd["drawing_status"] = "PENDING"
    db_session.get(Order, oid).structured_data = sd
    db_session.commit()
    assert _confirm(client, oid).status_code == 400
    assert _rows(oid) == [] and finalized == []


def test_알림_줄_만들기가_실패해도_확정은_성공한다(client, finalized, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("알림 실패")

    monkeypatch.setattr(draftsman_api, "apply_drawing_customer_confirmed_alert", boom)
    _login(client, _sales())
    oid = _order()
    res = _confirm(client, oid)
    assert res.status_code == 200, res.get_json()
    db_session.expire_all()
    assert db_session.get(Order, oid).structured_data["drawing_status"] == "CONFIRMED"
    assert _rows(oid) == [] and finalized == []


def test_커밋_뒤_마무리가_실패해도_확정은_성공한다(client, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("푸시 실패")

    monkeypatch.setattr(draftsman_api, "finalize_drawing_customer_confirmed_alert", boom)
    _login(client, _sales())
    oid = _order()
    res = _confirm(client, oid)
    assert res.status_code == 200, res.get_json()
    assert len(_rows(oid)) == 1
