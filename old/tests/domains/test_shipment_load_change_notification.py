"""상차지 변경 알림 계약(설계서 2026-12-07 출고 탭 상차지 정하기).

* 받는 사람 = 그 주문 시공자(제품별 시공자 포함) 중 계정이 있는 이름. 시공자가 없으면 안 보낸다.
* 종 알림 글 ``주문 #N 고객 — 제품 상차지 1 → 2``, 폰 배너 ``상차지가 바뀌었어요``, 누르면 ``/erp/shipment``.
* 폰은 시공일이 오늘 · 내일(KST)인 주문만 울린다. 그 밖은 종 알림만.
* 60초 안 연속 변경은 한 줄로 합친다(글은 처음 → 마지막, 폰은 처음 한 번) — 품목 참조(uid) 단위라 이름이 같은 제품도 안 섞인다.
  여럿이 같은 방향이면 ``아일랜드 외 2개 상차지 1 → 2``. 원래대로 돌아오면 그 제품을 글에서 빼고 비면 알림을 지운다.
* ``SHIPMENT_LOAD_CHANGED`` 가 ``push_sender._DEFAULT_P1_TYPES`` 에 있다(없으면 소리 없이 안 나간다).
견본 이름은 지어낸 것.
"""
from __future__ import annotations

import copy
import datetime
import itertools

import pytest
from sqlalchemy.orm.attributes import flag_modified
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.notifications import push_sender
from foms.services.notifications.push_sender import _DEFAULT_P1_TYPES, _generic_body, _generic_title
from foms.services.notifications.shipment_load_change import (
    NOTIFICATION_TYPE,
    is_near_install_day,
    message_text,
    title_text,
)
from models import Notification, NotificationUserState, Order, OrderScheduleDate, SystemSetting, User
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture
from foms.services.notifications.link_target import open_target

_seq = itertools.count(1)
U1, U2, U3 = (f"00000000-0000-4000-8000-0000000003{n}0" for n in (1, 2, 3))
INSTALLER = "가짜박성호"
SETTINGS = {"construction_workers": [{"name": INSTALLER, "capacity": 30, "off_dates": []}], "separate_installers": []}


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _order(days: int = 1, workers: list[str] | None = None) -> int:
    if not db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).count():
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    names = {U1: "아일랜드", U2: "붙박이장", U3: "수납장"}
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": "가짜한서윤", "phone": "010-0000-0000"}},
        "workflow": {"stage": "CONSTRUCTION"},
        "items": [{"product_name": name, "spec_width": "3000", "quantity": 1, "uid": uid} for uid, name in names.items()],
        "schedule": {"construction": {"date": _d(days), "time": "오전"}},
        "shipment": {"construction_workers": workers if workers is not None else [INSTALLER]},
    }
    order = Order(received_date=_d(), customer_name="가짜한서윤", phone="010-0000-0000", address="가짜시 가짜구 1",
                  product="가짜장", status="CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code="CONSTRUCTION")
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=_d(days), source="beta_schedule"))
    db_session.commit()
    return order.id


def _user(name: str, *, team: str) -> User:
    n = next(_seq)
    user = User(username=f"loadnotice_{n}", password=generate_password_hash("x"), role="STAFF", team=team, name=name,
                is_active=True)
    db_session.add(user)
    db_session.commit()
    return user


def _login(client) -> None:
    user = _user(f"가짜출고{next(_seq)}", team="SHIPMENT")
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _save(client, oid: int, load: dict):
    return client.post(f"/api/erp/shipment/update/{oid}", json={"item_load": load},
                       headers={"X-Requested-With": "XMLHttpRequest"})


def _notifs(oid: int) -> list[Notification]:
    db_session.expire_all()
    return db_session.query(Notification).filter(Notification.order_id == oid,
                                                 Notification.notification_type == NOTIFICATION_TYPE).all()


@pytest.fixture(autouse=True)
def _pushes(monkeypatch) -> list[int]:
    calls: list[int] = []
    monkeypatch.setattr(push_sender, "enqueue_push_for_notification", lambda nid, db=None: calls.append(nid) or {})
    return calls


def test_type_is_registered_and_banner_text() -> None:
    assert NOTIFICATION_TYPE == "SHIPMENT_LOAD_CHANGED" and NOTIFICATION_TYPE in _DEFAULT_P1_TYPES
    assert _generic_title(False, NOTIFICATION_TYPE) == "상차지 변경"
    assert _generic_body(False, NOTIFICATION_TYPE) == "상차지가 바뀌었습니다. 눌러서 출고 탭을 확인해 주세요"
    assert open_target(Notification(order_id=1, notification_type=NOTIFICATION_TYPE), None, None, phone=True).url == "/erp/shipment?focus_order=1"



def test_tap_opens_the_shipment_board_of_that_order_install_day() -> None:
    """내일 시공 주문의 상차지가 바뀌면 누를 때 내일 출고판이 열린다(오늘 출고판이면 그 주문이 안 보인다)."""
    sd = {"schedule": {"construction": {"date": _d(1)}}}
    row = Notification(order_id=1, notification_type=NOTIFICATION_TYPE)
    assert open_target(row, sd, None, phone=True).url == f"/erp/shipment?date={_d(1)}&focus_order=1"
    assert open_target(Notification(notification_type=NOTIFICATION_TYPE), sd, None, phone=True).url == "/erp/shipment"
    # 주문 칸은 닷새 뒤인데 제품 하나가 내일 시공이라 폰이 울렸으면 — 내일 출고판(폰을 울린 날)이 열린다.
    mixed = {"schedule": {"construction": {"date": _d(5)}}, "items": [{"construction_date": _d(1)}]}
    assert open_target(row, mixed, None, phone=True).url == f"/erp/shipment?date={_d(1)}&focus_order=1"

def test_one_change_makes_bell_text_and_rings_phone_once(app, client, _pushes) -> None:
    oid = _order()
    installer_id = _user(INSTALLER, team="CONSTRUCTION").id
    _login(client)
    assert _save(client, oid, {U1: 2}).get_json()["data"]["load_notified"] == [INSTALLER]
    (row,) = _notifs(oid)
    assert row.title == "상차지 변경 — 가짜한서윤"
    assert row.message == f"주문 #{oid} 가짜한서윤 — 아일랜드 상차지 1 → 2"
    states = db_session.query(NotificationUserState).filter_by(notification_id=row.id).all()
    assert installer_id not in [s.user_id for s in states]  # 시공팀은 알림을 받지 않는다(사장님 12-12, muted_teams)
    assert _pushes == [row.id]  # 푸시 발송 함수가 시공팀을 거른다


def test_three_changes_in_a_row_one_bell_one_ring_first_to_last(app, client, _pushes) -> None:
    oid = _order()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    _save(client, oid, {U1: 2})
    _save(client, oid, {U2: 2})
    _save(client, oid, {U1: 1})  # 아일랜드는 처음(1)으로 돌아왔다 — 글에서 빠진다
    (row,) = _notifs(oid)
    assert row.message == f"주문 #{oid} 가짜한서윤 — 붙박이장 상차지 1 → 2"
    assert _pushes == [row.id]  # 폰은 처음 한 번만


def test_revert_to_original_deletes_notification(app, client, _pushes) -> None:
    oid = _order()
    installer_id = _user(INSTALLER, team="CONSTRUCTION").id
    _login(client)
    _save(client, oid, {U3: 2})
    assert len(_notifs(oid)) == 1
    res = _save(client, oid, {U3: 1})
    assert res.get_json()["data"]["load_notified"] == []
    assert _notifs(oid) == []
    assert db_session.query(NotificationUserState).filter_by(user_id=installer_id).count() == 0


def test_phone_rings_only_for_today_or_tomorrow(app, client, _pushes) -> None:
    near = _order(days=0)
    far = _order(days=10)
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    assert _save(client, far, {U1: 2}).get_json()["data"]["load_notified"] == [INSTALLER]  # 종은 남는다
    assert len(_notifs(far)) == 1 and _pushes == []
    _save(client, near, {U1: 2})
    (row,) = _notifs(near)
    assert _pushes == [row.id]


def test_no_installer_sends_nothing(app, client, _pushes) -> None:
    oid = _order(workers=[])
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    res = _save(client, oid, {U1: 2})
    assert res.status_code == 200 and res.get_json()["data"]["load_notified"] == []
    assert _notifs(oid) == [] and _pushes == []


def test_installer_without_account_gets_nothing(app, client, _pushes) -> None:
    oid = _order(workers=["계정없는사람"])
    _login(client)
    assert _save(client, oid, {U1: 2}).get_json()["data"]["load_notified"] == []
    assert _notifs(oid) == [] and _pushes == []


def test_is_near_install_day_boundaries() -> None:
    def sd(day: str) -> dict:
        return {"schedule": {"construction": {"date": day}}}

    assert is_near_install_day(sd(_d(0))) and is_near_install_day(sd(_d(1)))
    assert not is_near_install_day(sd(_d(2))) and not is_near_install_day(sd(_d(-1)))
    assert not is_near_install_day({}) and not is_near_install_day(sd(""))


def test_message_text_groups_same_direction_into_others_count() -> None:
    assert message_text(7, "이○○", [("아일랜드", 1, 2)]) == "주문 #7 이○○ — 아일랜드 상차지 1 → 2"
    assert message_text(7, "이○○", [("아일랜드", 1, 2), ("붙박이장", 1, 2), ("수납장", 1, 2)])         == "주문 #7 이○○ — 아일랜드 외 2개 상차지 1 → 2"
    assert message_text(7, "이○○", [("아일랜드", 1, 2), ("붙박이장", 2, 1), ("수납장", 1, 2)])         == "주문 #7 이○○ — 아일랜드 외 1개 상차지 1 → 2, 붙박이장 상차지 2 → 1"
    assert title_text("이○○") == "상차지 변경 — 이○○"


def test_three_products_in_a_row_read_as_one_grouped_line(app, client, _pushes) -> None:
    oid = _order()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    _save(client, oid, {U1: 2})
    _save(client, oid, {U2: 2})
    _save(client, oid, {U3: 2})
    (row,) = _notifs(oid)
    assert row.message == f"주문 #{oid} 가짜한서윤 — 아일랜드 외 2개 상차지 1 → 2"
    assert _pushes == [row.id]


def test_two_products_with_the_same_name_do_not_merge_into_each_other(app, client, _pushes) -> None:
    """이름이 같은 두 제품 — 품목 참조 단위로 합치니 한쪽만 되돌려도 다른 쪽은 남는다."""
    oid = _order()
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["items"][1]["product_name"] = "아일랜드"
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    _save(client, oid, {U1: 2})
    _save(client, oid, {U2: 2})
    (row,) = _notifs(oid)
    assert row.message == f"주문 #{oid} 가짜한서윤 — 아일랜드 외 1개 상차지 1 → 2"
    _save(client, oid, {U1: 1})  # 첫 아일랜드만 돌아왔다 — 둘째는 아직 바뀐 채
    (row,) = _notifs(oid)
    assert row.message == f"주문 #{oid} 가짜한서윤 — 아일랜드 상차지 1 → 2"
    _save(client, oid, {U2: 1})
    assert _notifs(oid) == []


def test_all_reverted_deletes_notification_for_several_products(app, client, _pushes) -> None:
    oid = _order()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    _save(client, oid, {U1: 2, U2: 2})
    assert len(_notifs(oid)) == 1
    res = _save(client, oid, {U1: 1, U2: 1})
    assert res.get_json()["data"]["load_notified"] == [] and _notifs(oid) == []


def test_change_after_the_window_makes_a_new_notification(app, client, _pushes) -> None:
    """60초가 지나면 새 사슬 — 지난 알림은 그대로 두고 새 알림이 이번 변경만 말한다."""
    oid = _order()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    _save(client, oid, {U1: 2})
    (old,) = _notifs(oid)
    old.created_at = old.created_at - datetime.timedelta(seconds=120)
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["load_chain"]["at"] = (datetime.datetime.fromisoformat(sd["shipment"]["load_chain"]["at"])
                                          - datetime.timedelta(seconds=120)).isoformat()
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _save(client, oid, {U2: 2})
    rows = sorted(_notifs(oid), key=lambda r: r.id)
    assert [r.message for r in rows] == [f"주문 #{oid} 가짜한서윤 — 아일랜드 상차지 1 → 2",
                                         f"주문 #{oid} 가짜한서윤 — 붙박이장 상차지 1 → 2"]
    assert len(_pushes) == 2


def test_idx_refs_notify_by_uid_and_merge_with_uid_refs(app, client, _pushes) -> None:
    """uid 없는 옛 품목에 ``idx:0`` 으로 바꾸고 이어 uid 로 되돌리면 같은 품목이라 알림이 지워진다."""
    oid = _order()
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    for item in sd["items"]:
        item.pop("uid")
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    _save(client, oid, {"idx:0": 2})
    assert len(_notifs(oid)) == 1
    uid0 = db_session.get(Order, oid).structured_data["items"][0]["uid"]
    _save(client, oid, {uid0: 1})
    assert _notifs(oid) == []


def test_tap_opens_the_board_of_the_changed_item_install_day(app, client) -> None:
    """붙박이장은 오늘, 아일랜드는 내일 시공 — 아일랜드 상차지를 바꾸면 내일 출고판이 열린다."""
    oid = _order(days=0)
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    sd["items"][0]["construction_date"] = _d(1)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _user(INSTALLER, team="CONSTRUCTION")
    _login(client)
    _save(client, oid, {U1: 2})
    (row,) = _notifs(oid)
    assert row.facts == {"kind": "shipment_load_changed", "date": _d(1)}
    sd_now = db_session.get(Order, oid).structured_data
    assert open_target(row, sd_now, None, phone=True).url == f"/erp/shipment?date={_d(1)}&focus_order={oid}"
