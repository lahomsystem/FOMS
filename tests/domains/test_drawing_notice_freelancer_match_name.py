"""도면 알림 — 맞출 이름이 계정 이름과 다른 켜진 프리랜서도 자기 주문 알림을 받는다(2026-12-02 사장님 "지금 같이 고치기").

켜진 프리랜서는 주문에 계정 이름이 아니라 수수료 설정의 맞출 이름으로 걸린다(FCOMM-01 J8 — 저장 훅이 연결 줄을 만든다). 도면 알림의
받는 이름 정하기(``drawing_notice_target``)가 계정 이름만 맞춰 보면, 맞출 이름 담당은 "안 맞는 이름"이 되어 ① 담당이 그 사람뿐이면
영업팀 전체로 퍼지고(넓은 길은 켜진 프리랜서를 뺀다) ② 다른 담당이 같이 있으면 그 이름만 남아, 어느 쪽이든 정작 담당 프리랜서는 받지
못했다. 받는 사람 펼치기(``recipients.manager_name_recipient_ids``)는 맞출 이름 + 연결 줄로 이미 받을 수 있었는데 이름 정하기가 그 이름을
버린 것이다.

같은 규칙을 쓰는 알림: 도면 전달(바로 반영 포함) · 전달 취소 · AS 도면 전달 · 도면 마감 알림 · 생산 불량 알림(이름 맞추기를 한 함수로 모음).

지키는 것(대조군, 같은 모집단): 계정 이름으로 맞는 보통 직원 · 이름이 하나도 안 맞으면 영업팀 전체 · 라홈 · 하우드 · 협력사 주문은 CS ·
'양산' 주문은 관리자 더함 · 꺼진 프리랜서 설정 · 계정이 꺼진 프리랜서 · 같은 영업팀 다른 사람은 안 받음.
같은 이름 둘: 보통 직원 계정 이름 = 프리랜서 맞출 이름이면 둘 다 받는다 · 맞출 이름이 같은 프리랜서 둘(설정 저장이 막지만 줄이 그렇게
되어 있으면)은 표가 고른 한 사람만 받는다.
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
from foms.services.orders import as_drawing_notify
from foms.services.notifications import push_sender, realtime_notifications
from foms.services.sales_commission.links import clear_snapshot_cache, load_link_snapshot
from foms.services.sales_commission.settings import (
    SETTINGS_KEY,
    FreelancerSettingsError,
    load_settings,
    save_freelancer,
)
from models import Notification, NotificationUserState, Order, OrderFreelancerLink, SystemSetting, User
from tests.domains.test_as_drawing_round import _order as _as_order
from tests.domains.test_as_drawing_round import _put, _sheet_png, _start, storage  # noqa: F401 - storage 는 fixture
from tests.domains.test_drawing_collab_fixes import _login, _make_order, _make_user, _transferred_order
from tests.support import drawing_deadline_seed as deadline

MATCH = "가짜프리M"        # 프리랜서 설정의 맞출 이름 — 주문 담당 칸에 이 이름이 들어간다
ACCOUNT = "가짜영업M"      # 같은 프리랜서의 계정 이름(맞출 이름과 다르다)
STAFF = "보통영업M"        # 계정 이름으로 맞는 보통 직원
OTHER = "다른영업M"        # 같은 영업팀 다른 사람(대조군 — 담당 아님)


@pytest.fixture(autouse=True)
def _no_outside_send(monkeypatch):
    """폰 · 실시간은 가짜로 — 바깥으로 아무것도 안 나간다(이름으로 가져다 쓰는 곳까지)."""
    def no_push(*_a, **_k):
        return {"enqueued": False}

    def no_emit(*_a, **_k):
        return None

    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", no_push)
    monkeypatch.setattr(as_drawing_notify, "enqueue_push_for_notification", no_push)
    monkeypatch.setattr(realtime_notifications, "emit_erp_notification_to_users", no_emit)
    monkeypatch.setattr(drawing_api, "emit_erp_notification_to_users", no_emit)


def _designate(user_id: int, match: str, *, active: bool = True) -> None:
    save_freelancer(db_session, user_id, {"match_name": match, "start_month": "2020-01", "tax_type": "NONE",
                                          "active": active},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    clear_snapshot_cache(db_session)


@pytest.fixture()
def world(app):
    """프리랜서(계정 이름 ≠ 맞출 이름) · 보통 영업 · 다른 영업 · CS · 관리자(도면 담당 겸 보내는 사람)."""
    fl = _make_user("fl_m", role="STAFF", team="SALES", name=ACCOUNT)
    _designate(fl.id, MATCH)
    staff = _make_user("staff_m", role="STAFF", team="SALES", name=STAFF)
    other = _make_user("other_m", role="STAFF", team="SALES", name=OTHER)
    cs = _make_user("cs_m", role="STAFF", team="CS", name="가짜상담M")
    admin = _make_user("admin_m", role="ADMIN", name="가짜관리M")
    admin = SimpleNamespace(id=admin.id, username=admin.username, role=admin.role)  # 요청이 세션을 닫아도 읽히게
    return SimpleNamespace(fl=fl.id, staff=staff.id, other=other.id, cs=cs.id, admin=admin)


def _states(notif_id: int) -> set[int]:
    return {uid for (uid,) in db_session.query(NotificationUserState.user_id).filter_by(notification_id=notif_id)}


def _one(order_id: int, notification_type: str) -> Notification:
    db_session.expire_all()
    return db_session.query(Notification).filter_by(order_id=order_id, notification_type=notification_type).one()


def _linked(order_id: int, user_id: int) -> bool:
    return db_session.query(OrderFreelancerLink).filter_by(order_id=order_id, user_id=user_id).count() > 0


def _transfer(client, world, manager_sd: dict) -> int:
    """도면 담당 = 관리자인 주문을 만들고 실제 도면 전달 길로 보낸다 → 주문 번호."""
    _login(client, world.admin)
    order = _make_order(manager_name=manager_sd["name"], sd={
        "parties": {"customer": {"name": "가짜고객"}, "manager": manager_sd},
        "workflow": {"stage": "DRAWING"},
        "assignments": {"drawing_assignee_user_ids": [world.admin.id]},
    })
    oid = order.id
    res = client.post(f"/api/orders/{oid}/transfer-drawing", json={
        "note": "", "mode": "APPEND", "files": [{"key": f"orders/{oid}/drawing_gateway/revisions/a.png", "filename": "a.png"}]})
    assert res.status_code == 200, res.get_json()
    return oid


# --------------------------------------------------------------------------- #
# 실제 길 — 도면 전달 · 전달 취소 · AS 도면 전달 · 도면 마감
# --------------------------------------------------------------------------- #
def test_도면_전달_알림을_맞출_이름_프리랜서가_받는다(client, world):
    oid = _transfer(client, world, {"name": MATCH})
    assert _linked(oid, world.fl)  # 저장 훅이 맞출 이름으로 연결 줄을 만들었다
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert (note.target_team, note.target_manager_name, note.target_role) == (None, MATCH, None)
    assert _states(note.id) == {world.fl}  # 영업팀 전체로 퍼지지 않는다


def test_다른_담당과_같이_있어도_프리랜서_이름을_버리지_않는다(client, world):
    oid = _transfer(client, world, {"name": STAFF, "names": [STAFF, MATCH]})
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert note.target_manager_name == f"{STAFF}, {MATCH}"  # 담당 명단 차례 그대로
    assert _states(note.id) == {world.staff, world.fl}


def test_전달_취소_알림도_받는다(client, world):
    _login(client, world.admin)
    oid = _transferred_order(MATCH).id
    assert client.post(f"/api/orders/{oid}/cancel-transfer").status_code == 200
    note = _one(oid, "DRAWING_TRANSFER_CANCELLED")
    assert (note.target_team, note.target_manager_name) == (None, MATCH)
    assert _states(note.id) == {world.fl}


def test_AS_도면_전달_알림도_받는다(client, world, storage):  # noqa: F811 - storage fixture
    made = _make_user("as_draw_m", role="STAFF", team="DRAWING")
    drafter = SimpleNamespace(id=made.id, username=made.username, role=made.role, name=made.name)
    oid = _as_order(drawing_ids=[drafter.id])
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["parties"]["manager"] = {"name": MATCH}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    assert _linked(oid, world.fl)
    _login(client, drafter)
    assert _start(client, oid, memo="문짝", as_register={"content": "문 처짐"}).status_code == 200
    assert _put(client, oid, [{"id": "s-1", "name": "냉장고장", "form": {}, "objects": []},
                              {"id": "s-2", "name": "AS 문짝", "form": {}, "objects": []}]).status_code == 200
    assert _sheet_png(client, oid, "s-2", "as1.png").status_code == 200
    assert client.post(f"/api/orders/{oid}/drawing/as/transfer", json={}).status_code == 200
    db_session.expire_all()
    notes = db_session.query(Notification).filter_by(order_id=oid, notification_type="AS_DRAWING_TRANSFERRED").all()
    sales_side = [n for n in notes if n.target_team != "CS"]
    assert [(n.target_team, n.target_manager_name) for n in sales_side] == [(None, MATCH)]
    assert _states(sales_side[0].id) == {world.fl}
    assert world.other not in set().union(*(_states(n.id) for n in notes))


def test_도면_마감_알림도_받는다(world, monkeypatch):
    deadline.enable(monkeypatch)
    draw = deadline.make_user("장가짜M", "DRAWING")
    oid = deadline.make_order("가짜고객", "2026-11-25", assignees=((draw, "장가짜M"),), manager=MATCH)
    assert _linked(oid, world.fl)
    deadline.run(deadline.at("2026-11-23", 8, 2))
    assert deadline.to_ids(oid) == sorted([draw, world.fl])  # 영업 쪽 = 담당 프리랜서만(영업팀 전체 아님)


# --------------------------------------------------------------------------- #
# 규칙 — 지키던 동작(대조군)
# --------------------------------------------------------------------------- #
def test_이름_정하기가_맞출_이름을_남긴다(world):
    fn = target_mod.drawing_notice_target
    assert fn(db_session, MATCH) == (None, MATCH, None)
    assert fn(db_session, f"없는사람, {MATCH}") == (None, MATCH, None)         # 안 맞는 이름만 빠진다
    assert fn(db_session, f"양산지사, {MATCH}") == (None, MATCH, "ADMIN")     # 관리자 더함은 그대로


def test_지키던_동작은_그대로(world):
    """고치기 전과 뒤가 같아야 하는 경우(대조군)."""
    fn = target_mod.drawing_notice_target
    assert fn(db_session, STAFF) == (None, STAFF, None)                       # 계정 이름으로 맞는 보통 직원
    assert fn(db_session, f"{STAFF}, 없는사람") == (None, STAFF, None)
    assert fn(db_session, "없는사람") == ("SALES", None, None)                 # 하나도 안 맞으면 영업팀 전체
    assert fn(db_session, "") == ("SALES", None, None)
    assert fn(db_session, MATCH, partner=True) == ("CS", None, None)          # 협력사 주문
    assert fn(db_session, f"라홈 {MATCH}") == ("CS", None, None)
    assert fn(db_session, f"하우드, {MATCH}") == ("CS", None, None)
    assert fn(db_session, "양산지사") == (None, None, "ADMIN")
    # 프리랜서의 계정 이름도 지금처럼 계정 이름으로 맞는다(받는지는 펼치기가 연결 줄로 다시 본다 — 아래 쪽 시험).
    assert fn(db_session, ACCOUNT) == (None, ACCOUNT, None)


def test_꺼진_프리랜서_설정의_맞출_이름은_안_맞는_이름이다(world):
    _designate(world.fl, MATCH, active=False)
    assert target_mod.drawing_notice_target(db_session, MATCH) == ("SALES", None, None)


def test_계정이_꺼진_프리랜서의_맞출_이름도_안_맞는_이름이다(world):
    """받을 사람이 없는 이름을 남기면 영업팀 전체로 되돌리지 못해 알림이 사라진다."""
    db_session.get(User, world.fl).is_active = False
    db_session.commit()
    clear_snapshot_cache(db_session)
    assert target_mod.drawing_notice_target(db_session, MATCH) == ("SALES", None, None)


# --------------------------------------------------------------------------- #
# 같은 이름 둘
# --------------------------------------------------------------------------- #
def test_보통_직원_계정_이름이_맞출_이름과_같으면_둘_다_받는다(client, world):
    """설정 저장은 다른 직원 이름과 같은 맞출 이름을 막지만, 그 뒤에 같은 이름 계정이 생길 수 있다."""
    twin = _make_user("twin_m", role="STAFF", team="SALES", name=MATCH).id
    oid = _transfer(client, world, {"name": MATCH})
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert note.target_manager_name == MATCH
    assert _states(note.id) == {twin, world.fl}


def test_맞출_이름이_같은_프리랜서_둘이면_표가_고른_한_사람만_받는다(client, world):
    second = _make_user("fl2_m", role="STAFF", team="SALES", name="가짜영업M2").id
    with pytest.raises(FreelancerSettingsError):  # 정상 길은 막는다
        _designate(second, MATCH)
    db_session.rollback()
    _designate(second, "가짜프리M2")
    row = db_session.query(SystemSetting).filter_by(setting_key=SETTINGS_KEY).one()
    value = copy.deepcopy(row.setting_value)
    value["freelancers"][str(second)]["match_name"] = MATCH  # 줄을 직접 고친 경우
    row.setting_value = value
    flag_modified(row, "setting_value")
    db_session.commit()
    clear_snapshot_cache(db_session)
    picked = load_link_snapshot(db_session).match_map[MATCH]
    [left_out] = {world.fl, second} - {picked}
    oid = _transfer(client, world, {"name": MATCH})
    note = _one(oid, "DRAWING_TRANSFERRED")
    assert note.target_manager_name == MATCH
    assert _states(note.id) == {picked}  # 연결 줄도 표가 고른 사람에게만 생긴다
    assert _linked(oid, picked) and not _linked(oid, left_out)
