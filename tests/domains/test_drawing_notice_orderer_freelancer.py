"""도면 알림 — 발주사 칸으로만 걸린 켜진 프리랜서도 받는다(2026-12-02 사장님 답 181 "받게 하기").

개인영업 주문은 프리랜서 이름이 발주사 칸에 들어간다. 저장 훅은 그때 연결 줄(``order_freelancer_links``)을 ``ORDERER`` 관계로 만든다
(FCOMM-01 §3.1 · §4.4 — 그 사람이 수수료 주인이다). 그런데 도면 알림의 받는 이름 정하기(``drawing_notice_target``)는 담당 칸 이름만
보았다. 그래서 담당 칸에 그 사람 이름이 없으면 ① 담당이 다른 직원이면 그 직원만 받고 ② 담당이 아무에게도 안 맞으면 영업팀 전체로
퍼지는데 넓은 길은 켜진 프리랜서를 빼므로, 어느 쪽이든 정작 그 프리랜서는 받지 못했다.

고친 뒤: 그 주문에 ``ORDERER`` 연결 줄이 있는 켜진 프리랜서(계정도 켜짐)의 맞출 이름을 받는 이름에 더한다. 판정은 이름 글자가 아니라
저장 훅이 만든 연결 줄로 한다(발주사 칸을 다시 읽어 맞추는 규칙을 두 벌 만들지 않는다). 실제로 받는지는 받는 사람 펼치기가 연결 줄로
다시 본다.

같은 규칙을 쓰는 알림: 도면 전달(바로 반영 포함) · 전달 취소 · AS 도면 전달 · 도면 마감 알림.

지키는 것(대조군, 같은 모집단): 담당 칸으로 맞는 직원 · 담당이 아무에게도 안 맞으면 영업팀 전체(발주사 프리랜서는 거기에 더할 뿐) ·
라홈 · 하우드 · 협력사 주문은 CS · '양산' 주문은 관리자 더함 · 꺼진 프리랜서 · 계정이 꺼진 프리랜서 · 다른 주문의 발주사 프리랜서 ·
직접 등록으로만 걸린 프리랜서(사장님이 묻지 않은 관계라 그대로) · 주문 번호 없이 부르면 예전 그대로.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

import foms.api.drawing.erp_orders_drawing as drawing_api
from db import db_session
from foms.services.notifications import drawing_notice_target as target_mod
from foms.services.notifications import push_sender, realtime_notifications
from foms.services.orders import as_drawing_notify
from foms.services.sales_commission.links import REL_CREATOR, REL_ORDERER, clear_snapshot_cache
from foms.services.sales_commission.settings import load_settings, save_freelancer
from models import Notification, NotificationUserState, Order, OrderFreelancerLink, User
from tests.domains.test_as_drawing_round import _order as _as_order
from tests.domains.test_as_drawing_round import _put, _sheet_png, _start, storage  # noqa: F401 - storage 는 fixture
from tests.domains.test_drawing_collab_fixes import _login, _make_order, _make_user
from tests.support import drawing_deadline_seed as deadline

MATCH = "가짜프리O"        # 프리랜서 설정의 맞출 이름 — 발주사 칸에 이 이름이 들어간다
ACCOUNT = "가짜영업O"      # 같은 프리랜서의 계정 이름(맞출 이름과 다르다)
STAFF = "보통영업O"        # 담당 칸으로 맞는 보통 직원
OTHER = "다른영업O"        # 같은 영업팀 다른 사람(담당 아님)
NOBODY = "없는사람O"       # 어떤 계정에도 안 맞는 담당 이름


@pytest.fixture(autouse=True)
def _no_outside_send(monkeypatch):
    """폰 · 실시간은 가짜로 — 바깥으로 아무것도 안 나간다. 실시간 받는 사람은 모아 둔다."""
    sent: list[set[int]] = []

    def no_push(*_a, **_k):
        return {"enqueued": False}

    def keep_emit(user_ids, *_a, **_k):
        sent.append({int(u) for u in user_ids})

    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", no_push)
    monkeypatch.setattr(as_drawing_notify, "enqueue_push_for_notification", no_push)
    monkeypatch.setattr(realtime_notifications, "emit_erp_notification_to_users", keep_emit)
    monkeypatch.setattr(drawing_api, "emit_erp_notification_to_users", keep_emit)
    return sent


def _designate(user_id: int, match: str, *, active: bool = True) -> None:
    save_freelancer(db_session, user_id, {"match_name": match, "start_month": "2020-01", "tax_type": "NONE",
                                          "active": active},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    clear_snapshot_cache(db_session)


@pytest.fixture()
def world(app):
    """프리랜서(계정 이름 ≠ 맞출 이름) · 보통 영업 · 다른 영업 · CS · 관리자(도면 담당 겸 보내는 사람)."""
    fl = _make_user("fl_o", role="STAFF", team="SALES", name=ACCOUNT)
    _designate(fl.id, MATCH)
    staff = _make_user("staff_o", role="STAFF", team="SALES", name=STAFF)
    other = _make_user("other_o", role="STAFF", team="SALES", name=OTHER)
    cs = _make_user("cs_o", role="STAFF", team="CS", name="가짜상담O")
    admin = _make_user("admin_o", role="ADMIN", name="가짜관리O")
    admin = SimpleNamespace(id=admin.id, username=admin.username, role=admin.role)  # 요청이 세션을 닫아도 읽히게
    return SimpleNamespace(fl=fl.id, staff=staff.id, other=other.id, cs=cs.id, admin=admin)


def _parties(manager: str, orderer: str | None = MATCH) -> dict:
    parties = {"customer": {"name": "가짜고객O"}, "manager": {"name": manager}}
    if orderer is not None:
        parties["orderer"] = {"name": orderer}
    return parties


def _plain_order(manager: str, orderer: str | None = MATCH) -> int:
    """도면 단계 주문(저장 훅이 연결 줄을 만든다) → 주문 번호."""
    return _make_order(manager_name=manager, sd={"parties": _parties(manager, orderer),
                                                  "workflow": {"stage": "DRAWING"}}).id


def _relations(order_id: int, user_id: int) -> set[str]:
    rows = db_session.query(OrderFreelancerLink.relation).filter_by(order_id=order_id, user_id=user_id)
    return {str(rel) for (rel,) in rows}


def _states(notif_id: int) -> set[int]:
    return {uid for (uid,) in db_session.query(NotificationUserState.user_id).filter_by(notification_id=notif_id)}


def _one(order_id: int, notification_type: str) -> Notification:
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=order_id, notification_type=notification_type).one()


def _transfer(client, world, manager: str, orderer: str | None = MATCH) -> int:
    """도면 담당 = 관리자인 주문을 만들고 실제 도면 전달 길로 보낸다 → 주문 번호."""
    _login(client, world.admin)
    order = _make_order(manager_name=manager, sd={
        "parties": _parties(manager, orderer),
        "workflow": {"stage": "DRAWING"},
        "assignments": {"drawing_assignee_user_ids": [world.admin.id]},
    })
    oid = order.id
    assert _relations(oid, world.fl) == {REL_ORDERER}  # 발주사 칸으로만 걸렸다(담당 칸에는 그 사람 이름 없음)
    res = client.post(f"/api/orders/{oid}/transfer-drawing", json={
        "note": "", "mode": "APPEND", "files": [{"key": f"orders/{oid}/drawing_gateway/revisions/a.png", "filename": "a.png"}]})
    assert res.status_code == 200, res.get_json()
    return oid


# --------------------------------------------------------------------------- #
# 실제 길 — 도면 전달 · 전달 취소 · AS 도면 전달 · 도면 마감
# --------------------------------------------------------------------------- #
def test_도면_전달_알림을_발주사_프리랜서도_받는다(client, world, _no_outside_send):
    oid = _transfer(client, world, STAFF)
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, note.target_role) == (None, f"{STAFF}, {MATCH}", None)
    assert _states(note.id) == {world.staff, world.fl}  # 담당 직원은 그대로, 발주사 프리랜서를 더한다
    assert world.fl in _no_outside_send[-1]            # 실시간 받는 사람도 같은 규칙(종 · 폰과 어긋나지 않는다)
    assert world.other not in _no_outside_send[-1]


def test_담당이_아무에게도_안_맞으면_영업팀_전체에_발주사_프리랜서를_더한다(client, world):
    """영업팀 전체로 되돌리는 규칙은 그대로 두고(담당 칸이 아무에게도 안 맞는다), 발주사 프리랜서만 더한다."""
    oid = _transfer(client, world, NOBODY)
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, note.target_role) == ("SALES", MATCH, None)
    assert _states(note.id) == {world.staff, world.other, world.fl}


def test_전달_취소_알림도_받는다(client, world):
    _login(client, world.admin)
    oid = _make_order(manager_name=STAFF, sd={
        "parties": _parties(STAFF), "workflow": {"stage": "DRAWING"}, "drawing_status": "TRANSFERRED",
        "drawing_current_files": [],
        "drawing_transfer_history": [{"action": "TRANSFER", "mode": "APPEND", "files": [], "previous_current_files": []}],
    }).id
    assert _relations(oid, world.fl) == {REL_ORDERER}
    assert client.post(f"/api/orders/{oid}/cancel-transfer").status_code == 200
    note = _one(oid, "DRAWING_TRANSFER_CANCELLED")
    assert (note.target_team, note.target_manager_name) == (None, f"{STAFF}, {MATCH}")
    assert _states(note.id) == {world.staff, world.fl}


def test_AS_도면_전달_알림도_받는다(client, world, storage):  # noqa: F811 - storage fixture
    made = _make_user("as_draw_o", role="STAFF", team="DRAWING")
    drafter = SimpleNamespace(id=made.id, username=made.username, role=made.role, name=made.name)
    oid = _as_order(drawing_ids=[drafter.id])
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["parties"]["manager"] = {"name": STAFF}
    sd["parties"]["orderer"] = {"name": MATCH}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    assert _relations(oid, world.fl) == {REL_ORDERER}
    _login(client, drafter)
    assert _start(client, oid, memo="문짝", as_register={"content": "문 처짐"}).status_code == 200
    assert _put(client, oid, [{"id": "s-1", "name": "냉장고장", "form": {}, "objects": []},
                              {"id": "s-2", "name": "AS 문짝", "form": {}, "objects": []}]).status_code == 200
    assert _sheet_png(client, oid, "s-2", "as1.png").status_code == 200
    assert client.post(f"/api/orders/{oid}/drawing/as/transfer", json={}).status_code == 200
    db_session.expire_all()
    notes = db_session.query(Notification).filter_by(order_id=oid, notification_type="AS_DRAWING_TRANSFERRED").all()
    sales_side = [n for n in notes if n.target_team != "CS"]
    assert [(n.target_team, n.target_manager_name) for n in sales_side] == [(None, f"{STAFF}, {MATCH}")]
    assert _states(sales_side[0].id) == {world.staff, world.fl}
    assert world.other not in set().union(*(_states(n.id) for n in notes))


def test_도면_마감_알림도_받는다(world, monkeypatch):
    deadline.enable(monkeypatch)
    draw = deadline.make_user("장가짜O", "DRAWING")
    oid = deadline.make_order("가짜고객O", "2026-11-25", assignees=((draw, "장가짜O"),), manager=STAFF)
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["parties"]["orderer"] = {"name": MATCH}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    assert _relations(oid, world.fl) == {REL_ORDERER}
    deadline.run(deadline.at("2026-11-23", 8, 2))
    assert deadline.to_ids(oid) == sorted([draw, world.staff, world.fl])  # 영업 쪽 = 담당 직원 + 발주사 프리랜서


# --------------------------------------------------------------------------- #
# 규칙 — 지키던 동작(대조군)
# --------------------------------------------------------------------------- #
def test_주문_번호_없이_부르면_예전_그대로(world):
    _plain_order(STAFF)  # 발주사 줄이 있는 주문이 있어도 번호를 모르면 더하지 않는다
    fn = target_mod.drawing_notice_target
    assert fn(db_session, STAFF) == (None, STAFF, None)
    assert fn(db_session, NOBODY) == ("SALES", None, None)


def test_담당도_발주사도_그_프리랜서면_이름을_한_번만_쓴다(world):
    oid = _plain_order(MATCH)
    assert REL_ORDERER in _relations(oid, world.fl)
    assert target_mod.drawing_notice_target(db_session, MATCH, order_id=oid) == (None, MATCH, None)


def test_담당이_계정_이름으로_이미_맞으면_맞출_이름을_더_붙이지_않는다(world):
    oid = _plain_order(ACCOUNT)
    assert target_mod.drawing_notice_target(db_session, ACCOUNT, order_id=oid) == (None, ACCOUNT, None)


def test_라홈_하우드_협력사_주문은_그대로_CS(world):
    fn = target_mod.drawing_notice_target
    for manager in (f"라홈 {STAFF}", f"하우드, {STAFF}"):
        oid = _plain_order(manager)
        assert _relations(oid, world.fl) == {REL_ORDERER}
        assert fn(db_session, manager, order_id=oid) == ("CS", None, None)
    oid = _plain_order(STAFF)
    assert fn(db_session, STAFF, partner=True, order_id=oid) == ("CS", None, None)


def test_양산_주문은_관리자에_발주사_프리랜서를_더한다(world):
    oid = _plain_order("양산지사")
    assert target_mod.drawing_notice_target(db_session, "양산지사", order_id=oid) == (None, MATCH, "ADMIN")


def test_꺼진_프리랜서는_받지_않는다(world):
    oid = _plain_order(STAFF)
    _designate(world.fl, MATCH, active=False)
    fn = target_mod.drawing_notice_target
    assert fn(db_session, STAFF, order_id=oid) == (None, STAFF, None)
    assert fn(db_session, NOBODY, order_id=oid) == ("SALES", None, None)


def test_계정이_꺼진_프리랜서는_받지_않는다(world):
    oid = _plain_order(STAFF)
    db_session.get(User, world.fl).is_active = False
    db_session.commit()
    clear_snapshot_cache(db_session)
    fn = target_mod.drawing_notice_target
    assert fn(db_session, STAFF, order_id=oid) == (None, STAFF, None)
    assert fn(db_session, NOBODY, order_id=oid) == ("SALES", None, None)  # 받을 사람이 없는 이름을 남기지 않는다


def test_다른_주문의_발주사_프리랜서는_받지_않는다(world):
    _plain_order(STAFF)                       # 이 주문에는 발주사 줄이 있다
    oid = _plain_order(STAFF, orderer=None)   # 알림을 보내는 주문에는 없다
    assert _relations(oid, world.fl) == set()
    assert target_mod.drawing_notice_target(db_session, STAFF, order_id=oid) == (None, STAFF, None)


def test_직접_등록으로만_걸린_프리랜서는_그대로_받지_않는다(world):
    """사장님 물음은 발주사 칸이었다 — 직접 등록(``CREATOR``) 관계는 묻지 않았으므로 지금 그대로 둔다."""
    oid = _plain_order(STAFF, orderer=None)
    db_session.add(OrderFreelancerLink(order_id=oid, user_id=world.fl, relation=REL_CREATOR))
    db_session.commit()
    assert target_mod.drawing_notice_target(db_session, STAFF, order_id=oid) == (None, STAFF, None)
    assert target_mod.drawing_notice_target(db_session, NOBODY, order_id=oid) == ("SALES", None, None)
