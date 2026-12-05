"""지방 등록 누락의 달력 경계, 권한, 멱등성, 실제 페이지 계약."""

from datetime import datetime, timedelta, timezone

from bs4 import BeautifulSoup

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications.regional_missing_alert import (
    NOTIFICATION_TYPE, STATE_KEY, preview_regional_missing_alerts, sweep_regional_missing_alerts,
)
from foms.services.orders.regional_missing_orders import (
    MISSING_ORDERS_EDIT_RETURN_URL, MISSING_ORDERS_URL, find_missing_regional_orders,
)
from models import Notification, NotificationEvent, NotificationUserState, Order, OrderEvent, SystemSetting, User


def _order(address: str, *, created_at: datetime | None = None, **overrides) -> Order:
    """현장 주소와 입력한 속성으로 가상 주문을 추가한다."""
    fields = dict(
        received_date="2020-01-01", customer_name="지방 누락 점검", phone="010-0000-0000",
        product="주방가구", address=address, created_at=created_at or now_utc_naive(),
        status="RECEIVED", is_regional=False,
    )
    order = Order(**(fields | overrides))
    db_session.add(order)
    db_session.flush()
    return order


def _user(username: str, role: str, team: str = "CS", *, active: bool = True) -> User:
    """테스트 수신자 또는 대시보드 사용자를 추가한다."""
    user = User(username=username, name=username, password="unused", role=role, team=team, is_active=active)
    db_session.add(user)
    db_session.flush()
    return user


def _login(client, user: User) -> None:
    """인증 세션을 설정하고 HTTP 진입점을 사용한다."""
    db_session.commit()
    with client.session_transaction() as session:
        session.update(user_id=user.id, username=user.username, role=user.role)


def test_registration_window_and_site_address(app) -> None:
    """KST 자정과 최초 이벤트·주소 우선순위를 한 조회에서 확인한다."""
    now = datetime(2026, 12, 4, 1, tzinfo=timezone.utc)
    cutoff = datetime(2026, 11, 13, 15)
    expected = {
        _order("경상남도 창원시 성산구 ○○로", created_at=cutoff).id: "경남 창원시 성산구",
        _order("경북 경주시 황성동", created_at=cutoff, status="COMPLETED").id: "경북 경주시",
        _order("대구광역시 수성구 달구벌대로", created_at=cutoff).id: "대구 수성구",
        _order("울산 남구 번영로", created_at=cutoff).id: "울산 남구",
        _order("부산광역시 해운대구 센텀로", created_at=cutoff).id: "부산 해운대구",
    }
    _order("경남 김해시", created_at=cutoff - timedelta(seconds=1))
    _order("경남 진주시", created_at=now.replace(tzinfo=None) + timedelta(seconds=1))
    _order("서울 강남구 경남아파트", created_at=cutoff)
    _order("수성구 달구벌대로", created_at=cutoff)
    _order("부산 사하구", created_at=cutoff, is_regional=True)
    for status in ("AS_COMPLETED", "CANCELLED", "CANCELED", "DRAFT", "DELETED"):
        _order("부산 기장군", created_at=cutoff, status=status)
    _order("부산 수영구", created_at=cutoff, deleted_at="2026-12-01")
    _order("대구 북구", created_at=cutoff, is_erp_order=True, structured_data={"meta": {"draft": True}})
    old_draft = _order(
        "서울 종로구", created_at=cutoff - timedelta(days=10), is_erp_order=True,
        structured_data={"site": {"address_full": "-", "address_main": "부산 금정구 ○○로"}},
    )
    db_session.add(OrderEvent(order_id=old_draft.id, event_type="ORDER_CREATED", created_at=cutoff))
    expected[old_draft.id] = "부산 금정구"
    _order("부산 강서구", created_at=cutoff, is_erp_order=True,
           structured_data={"site": {"address_full": "서울 강서구 ○○로"}})
    unknown = _order("울산 북구", created_at=cutoff, is_erp_order=True)
    db_session.add(OrderEvent(order_id=unknown.id, event_type="ORDER_DRAFT_CREATED", created_at=cutoff))
    old_registered = _order("경북 안동시", created_at=cutoff)
    for event_date in (cutoff - timedelta(days=2), cutoff + timedelta(days=1)):
        db_session.add(OrderEvent(order_id=old_registered.id, event_type="ORDER_CREATED", created_at=event_date))
    db_session.flush()

    result = find_missing_regional_orders(db_session, now=now)
    assert {row.order_id: row.locality for row in result.orders} == expected
    assert {row.registered_date for row in result.orders} == {"2026-11-14"}
    assert result.unknown_registration == 1


def test_alerts_rollback_repeat_and_recurrence(client) -> None:
    """미리보기·롤백은 알림을 남기지 않고 수신자에게 새 누락마다 한 번 도달한다."""
    admin = _user("missing-admin", "ADMIN", "")
    cs = _user("missing-cs", "STAFF")
    _user("missing-sales", "STAFF", "SALES")
    _user("missing-viewer", "VIEWER")
    _user("missing-inactive", "STAFF", active=False)
    order_id = _order("울산 남구").id
    other_order_id = _order("경북 경주시").id
    _login(client, admin)
    recipients = {admin.id, cs.id}
    assert preview_regional_missing_alerts(db_session)["eligible_recipients"] == len(recipients)
    assert db_session.get(SystemSetting, STATE_KEY) is None
    assert db_session.query(Notification).count() == 0
    assert len(sweep_regional_missing_alerts(db_session)[1]) == 2
    db_session.rollback()
    assert db_session.query(Notification).count() == 0
    _, delivery = sweep_regional_missing_alerts(db_session)
    db_session.commit()
    assert {note.user_id for note in delivery} == recipients
    assert {note.message for note in delivery} == {"지방 대시보드에 빠진 주문이 2건 있습니다"}
    assert db_session.query(NotificationUserState).count() == db_session.query(NotificationEvent).count() == 2
    assert not sweep_regional_missing_alerts(db_session)[1]
    notes = client.get("/erp/api/notifications").get_json()["notifications"]
    assert [(note["notification_type"], note["deep_link_url"]) for note in notes] == [(NOTIFICATION_TYPE, MISSING_ORDERS_URL)]
    db_session.get(Order, order_id).is_regional = True
    db_session.get(Order, other_order_id).address = "서울 종로구"
    db_session.commit()
    assert not sweep_regional_missing_alerts(db_session)[1]
    db_session.commit()
    db_session.get(Order, order_id).is_regional = False
    db_session.commit()
    assert {note.user_id for note in sweep_regional_missing_alerts(db_session)[1]} == recipients


def test_board_search_does_not_scope_missing_orders_and_legacy_form_can_fix(client) -> None:
    """검색 중에도 집계, 링크, 기존 수정 저장을 거쳐 알림이 사라진다."""
    admin = _user("dashboard-missing-admin", "ADMIN")
    order = _order("경남 김해시 비공개상세주소")
    payload = {"received_date": order.received_date, "customer_name": order.customer_name, "phone": order.phone,
               "address": order.address, "product": order.product, "status": order.status,
               "is_regional": "on", "construction_type": "하우드 시공"}
    _login(client, admin)
    response = client.get("/regional_dashboard?search_query=없는검색어&missing=1")
    assert response.status_code == 200
    soup = BeautifulSoup(response.data, "html.parser")
    panel = soup.select_one("#regional-missing-orders[open]")
    assert panel is not None and "누락 1건" in panel.get_text()
    assert "비공개상세주소" not in panel.get_text()
    assert panel.find_next(id="regional-jumpbar") is not None
    href = panel.select_one(".regional-missing__order")["href"]
    form_page = BeautifulSoup(client.get(href).data, "html.parser")
    form = form_page.select_one("#editOrderForm")
    assert form.select_one('[name="referrer"]')["value"] == MISSING_ORDERS_EDIT_RETURN_URL
    saved = client.post(form["action"], data=payload)
    assert saved.status_code == 302 and saved.location == MISSING_ORDERS_EDIT_RETURN_URL
    resolved = BeautifulSoup(client.get(saved.location).data, "html.parser")
    assert resolved.select_one("#regional-missing-orders") is None


def test_erp_missing_order_displays_customer_and_opens_erp_tab(client) -> None:
    """ERP 고객명과 기존 ERP Order 바로가기 계약을 확인한다."""
    admin = _user("regional-missing-erp-admin", "ADMIN")
    order_id = _order(
        "부산 연제구", is_erp_order=True,
        structured_data={"parties": {"customer": {"name": "ERP 고객 테스트"}}},
    ).id
    _login(client, admin)
    response = client.get("/regional_dashboard?missing=1")
    panel = BeautifulSoup(response.data, "html.parser").select_one("#regional-missing-orders")
    assert "ERP 고객 테스트" in panel.get_text()
    link = panel.select_one(".regional-missing__order")
    assert link.get_text(strip=True) == "ERP Order 열기"
    assert link["href"] == f"/edit/{order_id}?return_to=regional_missing_orders&open=erp-order"
