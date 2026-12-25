"""나눈 주문판 셋이 옛 함수와 같은 화면을 그리는지 본다. 옛 함수를 통째로 불러 넘긴 값과 HTML 을 견준다."""
from __future__ import annotations

import itertools
import logging
from dataclasses import asdict, is_dataclass
from datetime import datetime

import pytest
import time_machine
from flask import template_rendered

from db import db_session
from foms.areas.regional.routes import metro as new_metro
from foms.areas.regional.routes import page as new_page
from foms.services.orders import regional_auto_share as ras
from foms.web.measurement import dashboard as old
from models import Order, OrderEvent
from tests.support.session_login import login_new_user

TODAY = datetime.fromisoformat("2026-12-16T14:00:00+09:00")
BOARDS = {
    "/regional_dashboard": ("dashboards.regional_dashboard", old.regional_dashboard, new_page.regional_dashboard),
    "/self_measurement_dashboard": (
        "dashboards.self_measurement_dashboard", old.self_measurement_dashboard, new_page.self_measurement_dashboard),
    "/metropolitan_dashboard": (
        "dashboards.metropolitan_dashboard", old.metropolitan_dashboard, new_metro.metropolitan_dashboard),
}
STATUSES = ("RECEIVED", "MEASURED", "SCHEDULED", "SHIPPED_PENDING", "ON_HOLD", "COMPLETED", "AS_RECEIVED",
            "AS_COMPLETED", "CS", "DRAWING", "DELETED")
#: 어제 · 오늘 · 내일 · 빈칸 · 못 읽는 글 · 쉼표로 이은 날짜.
DATES = (None, "", "  ", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-15, 2026-12-17", "2026.12.17",
         "없음,2026-12-16", "2026-12-15,")
ADDRESSES = ("부산 해운대구 1", "서울 어딘가 1", "경남 김해시 1", "모르는 곳", "", "대구 수성구 2")


@pytest.fixture(autouse=True)
def _stopped_clock():
    """로그인부터 화면까지 같은 시각에 돌린다."""
    with time_machine.travel(TODAY, tick=False):
        yield


def _add(number: int, **columns) -> Order:
    values = {
        "received_date": "2026-12-01", "customer_name": f"시험손님{number}", "phone": f"010-0000-{number:04}",
        "address": ADDRESSES[number % len(ADDRESSES)], "product": "붙박이장", "manager_name": f"시험담당{number % 3}",
        "created_at": datetime(2026, 12, 1, 0, number // 60, number % 60),
        "structured_data": {},
    }
    order = Order(**{**values, **columns})
    db_session.add(order)
    return order


def _seed_boards() -> None:
    """지방 · 자가실측은 상태마다 상차일 갈래를, 수도권은 상태마다 실측일 · 설치일 갈래를 모두 넣는다."""
    numbers = itertools.count(1)
    for status, day in itertools.product(STATUSES, DATES):
        number = next(numbers)
        more = {"status": status, "shipping_scheduled_date": day, "scheduled_date": DATES[number % 7],
                "measurement_completed": bool(number % 3), "regional_memo": f"시험메모{number % 4}"}
        erp = {"is_erp_order": True, "structured_data": {"workflow": {"stage": "DRAWING" if number % 2 else "CS"}}}
        _add(number, is_regional=True, **more, **(erp if number % 4 == 0 else {}))
        _add(number, is_self_measurement=True, is_regional=False, **more, **(erp if number % 4 == 1 else {}))
        _add(number, is_regional=False, status=status, measurement_date=day, scheduled_date=DATES[number % 10],
             completion_date=f"2026-12-{1 + number % 28:02}")
    db_session.commit()


def _comparable(value):
    if isinstance(value, Order):
        return ("order", value.id)
    if is_dataclass(value):  # 옛 자리와 새 자리의 클래스는 이름만 같은 다른 클래스라 칸으로 푼다.
        return (type(value).__name__, asdict(value))
    if isinstance(value, dict):
        return {key: _comparable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_comparable(item) for item in value]
    return value


def _open(client, monkeypatch, view, url: str) -> tuple:
    """그 view 로 주소를 열어 (상태, 넘긴 값, HTML)을 준다."""
    seen: list[dict] = []

    def _keep(_sender, template, context, **_extra):
        if (template.name or "").startswith("measurement/"):
            mine = {key: value for key, value in context.items() if key not in ("g", "request", "session", "config")}
            seen.append({"template": template.name, **{
                key: _comparable(value) for key, value in mine.items() if key in _PASSED}})

    monkeypatch.setitem(client.application.view_functions, BOARDS[url.partition("?")[0]][0], view)
    with template_rendered.connected_to(_keep, client.application):
        response = client.get(url)
    return response.status_code, seen, response.get_data(as_text=True)


#: 주문판이 템플릿에 넘기는 이름.
_PASSED = {
    "share_status", "drawing_ctas", "drawing_workbench_ids", "complete_ctas", "pending_orders", "scheduled_orders",
    "completed_orders", "as_orders", "shipping_alerts", "missing_regional_orders", "open_missing_regional_orders",
    "can_fix_missing_regional_orders", "missing_orders_return_to", "STATUS", "SELF_BOARD_STATUS", "METRO_BOARD_STATUS",
    "search_query", "today", "tomorrow", "urgent_alerts", "measurement_alerts", "pre_measurement_alerts",
    "installation_alerts", "hold_orders", "normal_orders",
}


def _same(client, monkeypatch, url: str) -> dict:
    _endpoint, before, after = BOARDS[url.partition("?")[0]]
    was, now = _open(client, monkeypatch, before, url), _open(client, monkeypatch, after, url)
    assert was[0] == 200 and len(was[1]) == 1
    assert now[:2] == was[:2]
    assert now[2] == was[2]
    return was[1][0]


@pytest.mark.parametrize("role", ["ADMIN", "STAFF", "VIEWER"])
@pytest.mark.parametrize("url", list(BOARDS))
def test_boards_draw_the_same_page(client, monkeypatch, url, role):
    login_new_user(client, "qa_board", role)
    _seed_boards()
    context = _same(client, monkeypatch, url)
    filled = [name for name, value in context.items() if name.endswith(("_orders", "_alerts")) and value]
    empty = {name for name in context if name.endswith(("_orders", "_alerts"))} - set(filled)
    # 빈 칸끼리 같은 것은 뜻이 없다. 빠진 주문 목록은 지방 화면의 다른 시험이 채운다.
    assert empty <= {"missing_regional_orders", "open_missing_regional_orders", "can_fix_missing_regional_orders"}


@pytest.mark.parametrize("word", ["시험손님1", "0000-0012", "시험메모2", "시험담당1", "붙박이장", "없는말", "%20%20", "%25"])
@pytest.mark.parametrize("url", list(BOARDS))
def test_boards_find_the_same_orders(client, monkeypatch, url, word):
    login_new_user(client, "qa_board", "STAFF")
    _seed_boards()
    _same(client, monkeypatch, f"{url}?search_query={word}")


def test_missing_regional_orders_are_the_same(client, monkeypatch):
    login_new_user(client, "qa_board", "ADMIN")
    _add(1, status="RECEIVED", is_regional=False, address="부산 해운대구 1", created_at=datetime(2026, 12, 15))
    db_session.commit()
    context = _same(client, monkeypatch, "/regional_dashboard?missing=1")
    assert len(context["missing_regional_orders"]) == 1 and context["open_missing_regional_orders"] is True


def test_share_marks_are_the_same(client, monkeypatch):
    login_new_user(client, "qa_board", "ADMIN")
    orders = [_add(n, status="RECEIVED", is_regional=True, is_erp_order=True) for n in range(4)]
    db_session.commit()
    for order, status in zip(orders, ("sent", "failed", "in_flight")):
        db_session.add(OrderEvent(order_id=order.id, event_type=ras.EVENT_SHARE,
                                  payload={"kind": "bundle", "status": status, "round_at": "2026-12-06T10:00:00"}))
    db_session.commit()
    assert _same(client, monkeypatch, "/regional_dashboard")["share_status"]


def test_share_marks_fail_the_same(client, monkeypatch, caplog):
    """보냄 표시를 못 세면 양쪽 모두 빈 표로 화면을 열고 경고를 남긴다."""
    login_new_user(client, "qa_board", "ADMIN")
    _seed_boards()

    def _broken(*_args):
        raise RuntimeError("시험")

    monkeypatch.setattr(ras, "build_share_status", _broken)
    with caplog.at_level(logging.WARNING):
        assert _same(client, monkeypatch, "/regional_dashboard")["share_status"] == {}
    assert [r.getMessage() for r in caplog.records].count("지방 대시보드 보냄 표시 계산 실패") == 2


@pytest.mark.parametrize("url", list(BOARDS))
def test_boards_send_strangers_to_login_the_same(client, monkeypatch, url):
    _endpoint, before, after = BOARDS[url]
    answers = []
    for view in (before, after):
        monkeypatch.setitem(client.application.view_functions, _endpoint, view)
        response = client.get(url)
        answers.append((response.status_code, response.headers.get("Location")))
    assert answers[0] == answers[1] and answers[0][0] == 302


def test_metro_cuts_long_lists_the_same(client, monkeypatch):
    """진행 중은 20건, 완료는 50건까지만 올린다."""
    login_new_user(client, "qa_board", "STAFF")
    for number in range(60):
        _add(number, is_regional=False, status="SHIPPED_PENDING")
        _add(number, is_regional=False, status="COMPLETED", completion_date=f"2026-{1 + number % 12:02}-01")
    db_session.commit()
    context = _same(client, monkeypatch, "/metropolitan_dashboard")
    assert (len(context["normal_orders"]), len(context["completed_orders"])) == (20, 50)
