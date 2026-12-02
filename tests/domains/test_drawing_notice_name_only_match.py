"""도면 알림 — 담당 칸 이름이 계정과 맞아도 그 주문 알림을 실제로 받을 사람이 없으면 영업팀 전체로(2026-12-02 사장님 답 203
"영업팀 전체로 보내기 — 담당 이름이 하나도 안 맞을 때와 같은 규칙으로, 알림이 사라지지 않게").

담당 칸에 켜진 프리랜서의 **계정 이름**과 같은 글자가 있는데 그 주문에 그 사람 연결 줄이 없으면(이름만 같은 남의 주문) 받는 이름
정하기(``drawing_notice_target``)는 계정 이름이 맞았다고 그 이름만 남겼다. 그런데 받는 사람 펼치기(``recipients.manager_name_recipient_ids``)는
켜진 프리랜서를 그 주문에 연결 줄이 있을 때만 넣는다. 그래서 영업 쪽은 아무도 도면 알림을 받지 못했다(받는 사람 0). 이름 정하기가
"이름이 맞는가"를 보고, 펼치기는 "이 주문에서 받는가"를 보아 두 규칙이 어긋난 것이 원인이다.

고친 뒤: 주문 번호를 아는 도면 알림은 그 주문에서 실제로 받는 사람이 있는 이름만 남긴다(펼치기와 같은 규칙 한 벌). 남은 이름이
없으면 "담당 이름이 하나도 안 맞음"과 똑같이 영업팀 전체로 되돌린다. 전달 완료 안내 글도 실제 받는 쪽 그대로("[영업팀]").
같은 규칙을 쓰는 알림: 도면 전달(바로 반영 포함) · 전달 취소 · AS 도면 전달 · 도면 마감 알림.

지키는 것(대조군, 같은 모집단): 담당 칸으로 맞는 보통 직원 · 맞출 이름으로 걸린 프리랜서 · 발주사 프리랜서(답 184 — 영업팀 전체로 안 보냄) ·
직접 등록만(답 188 — 영업팀 전체 + 그 사람) · 연결 줄이 있으면 계정 이름으로도 받음 · 라홈 · 하우드 · 협력사 · '양산' 주문 ·
같은 이름의 보통 직원 계정(그 직원은 받음) · 주문 번호 없이 부르면 예전 그대로 · 생산 불량 알림(영업팀 전체로 되돌리지 않고 관리자가
받는다 — 받는 사람 그대로).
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
from foms.services.notifications import production_defect_notice as defect_notice
from foms.services.notifications import push_sender, realtime_notifications
from foms.services.orders import as_drawing_notify
from foms.services.production import defect_board
from foms.services.sales_commission.links import REL_CREATOR, REL_MANAGER_PRIMARY, REL_ORDERER, clear_snapshot_cache
from foms.services.sales_commission.settings import load_settings, save_freelancer
from models import Notification, NotificationUserState, Order, OrderFreelancerLink, PartnerOrg, User
from tests.domains.test_as_drawing_round import _order as _as_order
from tests.domains.test_as_drawing_round import _put, _sheet_png, _start, storage  # noqa: F401 - storage 는 fixture
from tests.domains.test_drawing_collab_fixes import _login, _make_order, _make_user
from tests.support import drawing_deadline_seed as deadline
from tests.support import production_part_claim_seed as factory
from tests.support.production_floor_alarm_seed import count_queries

MATCH = "가짜프리Z"        # 프리랜서 설정의 맞출 이름
ACCOUNT = "가짜영업Z"      # 같은 프리랜서의 계정 이름(맞출 이름과 다르다) — 이름만 같은 남의 주문 담당 칸에 이 글자가 있다
STAFF = "보통영업Z"        # 담당 칸으로 맞는 보통 직원
OTHER = "다른영업Z"        # 같은 영업팀 다른 사람
NOBODY = "없는사람Z"       # 어떤 계정에도 안 맞는 담당 이름
PARTNER_NAME = "가짜협력Z"  # 협력사 계정 이름(넓은 길 · 담당 이름 길 모두 협력사 계정은 안 받는다)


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


def _designate(user_id: int, match: str) -> None:
    save_freelancer(db_session, user_id, {"match_name": match, "start_month": "2020-01", "tax_type": "NONE", "active": True},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    clear_snapshot_cache(db_session)


@pytest.fixture()
def world(app):
    """켜진 프리랜서(계정 이름 ≠ 맞출 이름) · 보통 영업 · 다른 영업 · CS · 관리자(도면 담당 겸 보내는 사람) · 협력사 계정."""
    fl = _make_user("fl_z", role="STAFF", team="SALES", name=ACCOUNT)
    _designate(fl.id, MATCH)
    staff = _make_user("staff_z", role="STAFF", team="SALES", name=STAFF)
    other = _make_user("other_z", role="STAFF", team="SALES", name=OTHER)
    cs = _make_user("cs_z", role="STAFF", team="CS", name="가짜상담Z")
    admin = _make_user("admin_z", role="ADMIN", name="가짜관리Z")
    org = PartnerOrg(name="가짜협력사Z")
    db_session.add(org)
    db_session.commit()
    partner = deadline.make_user(PARTNER_NAME, "SALES", "PARTNER", partner_org_id=org.id)
    admin = SimpleNamespace(id=admin.id, username=admin.username, role=admin.role)  # 요청이 세션을 닫아도 읽히게
    return SimpleNamespace(fl=fl.id, staff=staff.id, other=other.id, cs=cs.id, admin=admin, partner=partner,
                           sales_team={staff.id, other.id})


def _parties(manager: str, orderer: str | None = None) -> dict:
    parties = {"customer": {"name": "가짜고객Z"}, "manager": {"name": manager}}
    if orderer is not None:
        parties["orderer"] = {"name": orderer}
    return parties


def _plain_order(manager: str, orderer: str | None = None) -> int:
    """도면 단계 주문(저장 훅이 연결 줄을 만든다) → 주문 번호."""
    return _make_order(manager_name=manager, sd={"parties": _parties(manager, orderer), "workflow": {"stage": "DRAWING"}}).id


def _relations(order_id: int, user_id: int) -> set[str]:
    rows = db_session.query(OrderFreelancerLink.relation).filter_by(order_id=order_id, user_id=user_id)
    return {str(rel) for (rel,) in rows}


def _states(notif_id: int) -> set[int]:
    return {uid for (uid,) in db_session.query(NotificationUserState.user_id).filter_by(notification_id=notif_id)}


def _one(order_id: int, notification_type: str) -> Notification:
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=order_id, notification_type=notification_type).one()


def _send(client, world, manager: str, orderer: str | None = None, *, creator: bool = False) -> tuple[int, str]:
    """도면 담당 = 관리자인 주문을 만들고 실제 도면 전달 길로 보낸다 → (주문 번호, 전달 완료 안내 글)."""
    _login(client, world.admin)
    oid = _make_order(manager_name=manager, sd={
        "parties": _parties(manager, orderer), "workflow": {"stage": "DRAWING"},
        "assignments": {"drawing_assignee_user_ids": [world.admin.id]},
    }).id
    if creator:
        db_session.add(OrderFreelancerLink(order_id=oid, user_id=world.fl, relation=REL_CREATOR))
        db_session.commit()
    res = client.post(f"/api/orders/{oid}/transfer-drawing", json={
        "note": "", "mode": "APPEND", "files": [{"key": f"orders/{oid}/drawing_gateway/revisions/a.png", "filename": "a.png"}]})
    assert res.status_code == 200, res.get_json()
    return oid, res.get_json()["message"]


def _transferred(manager: str) -> int:
    return _make_order(manager_name=manager, sd={
        "parties": _parties(manager), "workflow": {"stage": "DRAWING"}, "drawing_status": "TRANSFERRED",
        "drawing_current_files": [],
        "drawing_transfer_history": [{"action": "TRANSFER", "mode": "APPEND", "files": [], "previous_current_files": []}],
    }).id


# --------------------------------------------------------------------------- #
# 재현 — 실제 길(도면 전달 · 전달 취소 · AS 도면 전달 · 도면 마감)
# --------------------------------------------------------------------------- #
def test_이름만_같은_남의_주문_도면_전달은_영업팀_전체가_받는다(client, world, _no_outside_send):
    oid, message = _send(client, world, ACCOUNT)
    assert _relations(oid, world.fl) == set()  # 그 사람 주문이 아니다 — 계정 이름 글자만 같다
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, note.target_role) == ("SALES", None, None)
    assert _states(note.id) == world.sales_team  # 고치기 전: 받는 사람 0
    assert world.sales_team <= _no_outside_send[-1] and world.fl not in _no_outside_send[-1]
    assert "[영업팀]에 알림이 전송되었습니다" in message  # 안내 글 = 실제 받는 쪽(고치기 전 "[영업팀 - 가짜영업Z]")


def test_이름만_같은_남의_주문_전달_취소도_영업팀_전체가_받는다(client, world):
    _login(client, world.admin)
    oid = _transferred(ACCOUNT)
    assert client.post(f"/api/orders/{oid}/cancel-transfer").status_code == 200
    note = _one(oid, "DRAWING_TRANSFER_CANCELLED")
    assert (note.target_team, note.target_manager_name) == ("SALES", None)
    assert _states(note.id) == world.sales_team


def test_이름만_같은_남의_주문_AS_도면_전달도_영업팀_전체가_받는다(client, world, storage):  # noqa: F811 - storage fixture
    made = _make_user("as_draw_z", role="STAFF", team="DRAWING")
    drafter = SimpleNamespace(id=made.id, username=made.username, role=made.role, name=made.name)
    oid = _as_order(drawing_ids=[drafter.id])
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["parties"]["manager"] = {"name": ACCOUNT}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    assert _relations(oid, world.fl) == set()
    _login(client, drafter)
    assert _start(client, oid, memo="문짝", as_register={"content": "문 처짐"}).status_code == 200
    assert _put(client, oid, [{"id": "s-1", "name": "냉장고장", "form": {}, "objects": []},
                              {"id": "s-2", "name": "AS 문짝", "form": {}, "objects": []}]).status_code == 200
    assert _sheet_png(client, oid, "s-2", "as1.png").status_code == 200
    assert client.post(f"/api/orders/{oid}/drawing/as/transfer", json={}).status_code == 200
    db_session.expire_all()
    notes = db_session.query(Notification).filter_by(order_id=oid, notification_type="AS_DRAWING_TRANSFERRED").all()
    sales_side = [n for n in notes if n.target_team != "CS"]
    assert [(n.target_team, n.target_manager_name) for n in sales_side] == [("SALES", None)]
    assert _states(sales_side[0].id) == world.sales_team


def test_이름만_같은_남의_주문_도면_마감_알림도_영업팀_전체가_받는다(world, monkeypatch):
    deadline.enable(monkeypatch)
    draw = deadline.make_user("장가짜Z", "DRAWING")
    oid = deadline.make_order("가짜고객Z", "2026-11-25", assignees=((draw, "장가짜Z"),), manager=ACCOUNT)
    assert _relations(oid, world.fl) == set()
    deadline.run(deadline.at("2026-11-23", 8, 2))
    assert deadline.to_ids(oid) == sorted({draw} | world.sales_team)  # 고치기 전: 도면 담당만(영업 쪽 0)


# --------------------------------------------------------------------------- #
# 규칙 — 이름은 맞았지만 받을 사람이 없는 다른 꼴도 같은 규칙
# --------------------------------------------------------------------------- #
def test_받을_사람이_있는_이름만_남긴다(world):
    fn = target_mod.drawing_notice_target
    oid = _plain_order(STAFF)
    assert fn(db_session, f"{STAFF}, {ACCOUNT}", order_id=oid) == (None, STAFF, None)  # 안 맞는 이름처럼 빠진다
    assert fn(db_session, f"양산지사, {ACCOUNT}", order_id=oid) == (None, None, "ADMIN")  # 관리자 더함은 그대로


def test_맞출_이름인데_그_주문에_연결_줄이_없어도_영업팀_전체(world):
    oid = _plain_order(MATCH)
    assert _relations(oid, world.fl) == {REL_MANAGER_PRIMARY}
    db_session.query(OrderFreelancerLink).filter_by(order_id=oid, user_id=world.fl).delete()
    db_session.commit()
    assert target_mod.drawing_notice_target(db_session, MATCH, order_id=oid) == ("SALES", None, None)


def test_협력사_계정_이름만_맞아도_영업팀_전체(world):
    oid = _plain_order(PARTNER_NAME)
    assert target_mod.drawing_notice_target(db_session, PARTNER_NAME, order_id=oid) == ("SALES", None, None)


# --------------------------------------------------------------------------- #
# 지키던 동작(대조군)
# --------------------------------------------------------------------------- #
def test_담당_칸으로_맞는_보통_직원은_그대로(client, world):
    oid, message = _send(client, world, STAFF)
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, _states(note.id)) == (None, STAFF, {world.staff})
    assert f"[영업팀 - {STAFF}]에 알림이 전송되었습니다" in message


def test_맞출_이름으로_걸린_프리랜서는_그대로(client, world):
    oid, _message = _send(client, world, MATCH)
    assert _relations(oid, world.fl) == {REL_MANAGER_PRIMARY}
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, _states(note.id)) == (None, MATCH, {world.fl})


def test_연결_줄이_있으면_계정_이름으로도_받는다(client, world):
    oid, _message = _send(client, world, ACCOUNT, orderer=MATCH)  # 발주사 칸 = 그 사람(개인영업)
    assert _relations(oid, world.fl) == {REL_ORDERER}
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, _states(note.id)) == (None, ACCOUNT, {world.fl})
    oid, _message = _send(client, world, ACCOUNT, creator=True)  # 직접 등록
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, _states(note.id)) == (None, ACCOUNT, {world.fl})


def test_발주사_프리랜서만이면_그_사람만_답184(client, world):
    oid, message = _send(client, world, NOBODY, orderer=MATCH)
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, _states(note.id)) == (None, MATCH, {world.fl})
    assert f"[영업팀 - {MATCH}]에 알림이 전송되었습니다" in message


def test_직접_등록만이면_영업팀_전체에_그_사람을_더한다_답188(client, world):
    oid, message = _send(client, world, NOBODY, creator=True)
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name) == ("SALES", MATCH)
    assert _states(note.id) == world.sales_team | {world.fl}
    assert f"[영업팀 전체 · {MATCH}]에 알림이 전송되었습니다" in message


def test_라홈_하우드_협력사_양산_주문은_그대로(world):
    fn = target_mod.drawing_notice_target
    for manager in (f"라홈 {ACCOUNT}", f"하우드, {ACCOUNT}"):
        assert fn(db_session, manager, order_id=_plain_order(manager)) == ("CS", None, None)
    assert fn(db_session, ACCOUNT, partner=True, order_id=_plain_order(ACCOUNT)) == ("CS", None, None)
    assert fn(db_session, "양산지사", order_id=_plain_order("양산지사")) == (None, None, "ADMIN")
    assert fn(db_session, NOBODY, order_id=_plain_order(NOBODY)) == ("SALES", None, None)


def test_같은_이름의_보통_직원_계정이_있으면_그_직원이_받는다(client, world):
    twin = _make_user("twin_z", role="STAFF", team="SALES", name=ACCOUNT).id
    oid, message = _send(client, world, ACCOUNT)
    assert _relations(oid, world.fl) == set()
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, _states(note.id)) == (None, ACCOUNT, {twin})
    assert f"[영업팀 - {ACCOUNT}]에 알림이 전송되었습니다" in message


def test_주문_번호_없이_부르면_예전_그대로(world):
    assert target_mod.drawing_notice_target(db_session, ACCOUNT) == (None, ACCOUNT, None)


def test_생산_불량_알림은_영업팀_전체로_되돌리지_않는다(client, world, monkeypatch):
    """불량 알림은 이름이 안 맞아도 관리자가 받는 것이 정해진 규칙(설계서 2026-12-01 §5-2 의 2) — 받는 사람 그대로."""
    monkeypatch.setenv(defect_board.NOTIFY_ENV, "on")
    lead = factory.make_user("박반장Z", lead=True)
    oid = factory.make_order(1, extra={"parties": _parties(ACCOUNT)}).id
    assert _relations(oid, world.fl) == set()
    assert defect_notice.sales_names(db_session, db_session.get(Order, oid)) == ACCOUNT  # 이름 고르기도 그대로
    factory.login(client, lead)
    assert client.post(f"/api/orders/{oid}/production/defect", json={"reason": "파손"}).status_code == 200
    note = _one(oid, defect_notice.NOTIFICATION_TYPE)
    assert (note.target_team, note.target_manager_name, note.target_role) == (None, ACCOUNT, "ADMIN")
    assert _states(note.id) == {world.admin.id}  # 영업팀 · 그 프리랜서 · 협력사 계정 0


# --------------------------------------------------------------------------- #
# 쿼리 수 — 보통 직원 담당은 이름 맞추기 한 번 그대로
# --------------------------------------------------------------------------- #
def test_이름_정하기_쿼리_수(world):
    staff_oid, name_only_oid = _plain_order(STAFF), _plain_order(ACCOUNT)
    target_mod.drawing_notice_target(db_session, STAFF, order_id=staff_oid)  # 맞출 이름 표 캐시 채우기
    fn = target_mod.drawing_notice_target
    assert len(count_queries(lambda: fn(db_session, STAFF, order_id=staff_oid))[1]) == 2  # 이름 1 + 연결 줄 1
    assert len(count_queries(lambda: fn(db_session, ACCOUNT, order_id=name_only_oid))[1]) == 3  # 이름 1 + 받는지 1 + 연결 줄 1
