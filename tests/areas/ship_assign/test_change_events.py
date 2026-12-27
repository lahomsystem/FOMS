"""시공일 읽기 · 날마다 시공 수 · 시공일 변경 알림: 새 함수가 옛 함수와 같은 값을 준다."""

from __future__ import annotations

from datetime import date as Date
from types import SimpleNamespace
from typing import Any, Callable

import pytest

from db import db_session
from foms.areas.ship_assign.service import change_alerts as new_alerts
from foms.areas.ship_assign.service import order_days as new_days
from foms.areas.ship_assign.service import separate_days as new_counts
from foms.services import shipment_change_alerts as old_alerts
from foms.services import shipment_dashboard_helpers as old_days
from foms.services.shipment import separate_day_counts as old_counts
from models import Order, OrderEvent, PartnerOrg
from tests.areas.ship_assign.both_ways import first_differences, run_once
from tests.areas.ship_assign.seeds import DAY, NEXT, OURS, OUTSOURCE, add_calendar, add_change, add_order, add_user, add_wished

BOX = {OUTSOURCE: "outsource"}


@pytest.fixture()
def both(app, monkeypatch):
    """``both(씨앗, 옛 일, 새 일)`` 을 돌려 SQL 까지 같은지 보고, 새 값을 준다."""
    def compare(seed: Callable[[], Any], old_act: Callable[[Any], Any], new_act: Callable[[Any], Any]) -> Any:
        with app.app_context():
            _, old = run_once(monkeypatch, seed, old_act)
            got, new = run_once(monkeypatch, seed, new_act)
        assert first_differences(old, new) == []
        return got

    return compare


# 시공일 모으기 ------------------------------------------------------------------------------------------------------------

def _row(kind: str, date: Any) -> SimpleNamespace:
    return SimpleNamespace(kind=kind, date=date)


def _order(sd: Any = None, **more: Any) -> SimpleNamespace:
    return SimpleNamespace(**{"id": 1, "status": "CONSTRUCTION", "is_erp_order": True, "scheduled_date": None, "structured_data": sd,
                              "schedule_dates": None, **more})


def _document(date: Any, *items: Any, visit: Any = None) -> dict[str, Any]:
    return {"schedule": {"construction": {"date": date}, "as_visit": {"date": visit}}, "items": list(items)}


CANCELLED = {"construction_date": "2026-12-25", "cancel": {"at": "2026-12-10"}}
DAYS: dict[str, tuple[SimpleNamespace, set[str]]] = {
    "일정_줄이_있으면_그것만": (_order(_document("2026-01-01"), schedule_dates=[
        _row("construction", DAY), _row("construction", None), _row("construction", ""), _row("as_visit", "2026-12-20"),
        _row("construction", NEXT)]), {DAY, NEXT}),
    "일정_줄이_비었으면_없음": (_order(_document(DAY), schedule_dates=[]), set()),
    "콤마로_이은_날": (_order(_document(f" {DAY} ,, {NEXT},")), {DAY, NEXT}),
    "품목마다_적힌_날": (_order(_document(DAY, {"construction_date": f"{NEXT}, 2026-12-19"}, {"construction_date": None}, {}, "글자")),
                  {DAY, NEXT, "2026-12-19"}),
    "취소_품목은_뺀다": (_order(_document(None, CANCELLED, {"construction_date": NEXT})), {NEXT}),
    "문서가_없으면_옛_칸": (_order(scheduled_date=DAY), {DAY}),
    "문서에_날이_없으면_옛_칸": (_order(_document(""), scheduled_date=DAY), {DAY}),
    "옛_주문은_문서를_안_본다": (_order(_document(NEXT, {"construction_date": NEXT}), is_erp_order=False, scheduled_date=DAY), {DAY}),
    "아무_날도_없음": (_order(_document(None)), set()),
    "문서의_날이_옛_칸을_이긴다": (_order(_document(DAY), scheduled_date=NEXT), {DAY}),
    "빈칸뿐인_조각과_숫자_날": (_order(_document(f"{DAY}, ,", {"construction_date": 20261219})), {DAY, "20261219"}),
    "AS_날이_글로_적힘": (_order(_document(DAY, visit=" 2026-12-21, ,2026-12-22")), {DAY}),
    "AS_날이_숫자로_적힘": (_order(_document(DAY, visit=20261221)), {DAY}),
    "AS_줄이_있으면_글을_안_본다": (_order(_document(None, visit="2026-12-21"), schedule_dates=[
        _row("construction", DAY), _row("as_visit", Date(2026, 12, 20)), _row("as_visit", None)]), {DAY}),
    "AS_줄이_없으면_글을_본다": (_order(_document(None, visit="2026-12-21"), schedule_dates=[_row("construction", DAY)]), {DAY}),
    "품목_칸_이름이_옛것": (_order({"schedule": None, "products": [{"construction_date": NEXT}]}), {NEXT}),
}


@pytest.mark.parametrize("name", DAYS)
def test_시공일을_모두_모은다(app, name) -> None:
    order, days = DAYS[name]
    with app.app_context():
        assert old_days.extract_all_construction_dates(order) == new_days.extract_all_construction_dates(order) == days
        assert old_days.extract_as_visit_dates(order) == new_days.extract_as_visit_dates(order)
        for status in ("CONSTRUCTION", "AS_RECEIVED"):
            order.status = status
            assert old_days.extract_dashboard_target_dates(order) == new_days.extract_dashboard_target_dates(order)


def test_주문_문서가_목록이면_옛것과_똑같이_실패한다(app) -> None:
    """옛 코드가 그렇다. 시공일을 읽는 자리에서 사전 함수를 부른다."""
    for module in (old_days, new_days):
        with app.app_context(), pytest.raises(AttributeError, match="'list' object has no attribute 'get'"):
            module.extract_all_construction_dates(_order(["목록"]))


# 날마다 시공 수 -----------------------------------------------------------------------------------------------------------

def _counted(both, days: list[str], box: dict[str, str], seed: Callable[[], Any] = add_calendar) -> dict[str, int]:
    def act(module: Any):
        return lambda _seed: module.construction_counts_ours(db_session.query(Order).filter(Order.active_filter()), days, box)

    return both(seed, act(old_counts), act(new_counts))


def test_날마다_우리_시공_수를_센다(both) -> None:
    everyone = _counted(both, [DAY, NEXT], {})
    ours = _counted(both, [DAY, NEXT], BOX)
    assert everyone == {DAY: 9, NEXT: 4}
    assert ours == {DAY: 6, NEXT: 1}


@pytest.mark.parametrize("days", [[], [DAY], ["2027-01-01"]])
@pytest.mark.parametrize("box", [{}, BOX, {"다른 이름": "outsource"}])
def test_고른_날과_별도_상자가_달라도_같다(both, days, box) -> None:
    got = _counted(both, days, box)
    assert set(got) <= set(days)


def test_별도뿐인_날은_0이다(both) -> None:
    assert _counted(both, [DAY], BOX, lambda: add_order(workers=[OUTSOURCE])) == {DAY: 0}


def test_희망일뿐인_날도_센다(both) -> None:
    def seed() -> None:
        db_session.add(PartnerOrg(name="가짜협력사"))
        db_session.commit()
        add_wished(db_session.query(PartnerOrg.id).scalar(), [OURS])

    assert _counted(both, [NEXT], BOX, seed) == {NEXT: 1}


# 시공일 변경 알림 ---------------------------------------------------------------------------------------------------------

def _alerts(both, seed: Callable[[], dict[str, Any]]) -> tuple[Any, Any]:
    """모든 주문의 알림과 배너. 씨앗은 ``{"user": 번호}`` 를 준다."""
    def act(module: Any):
        def run(planted: dict[str, Any]) -> tuple[Any, Any]:
            orders = [*db_session.query(Order).order_by(Order.id).all(), SimpleNamespace(id=None), SimpleNamespace()]
            got = module.collect_shipment_change_alerts(db_session, orders, planted["user"])
            return got, module.build_shipment_change_banner(orders, got)
        return run

    return both(seed, act(old_alerts), act(new_alerts))


def _shown(items: list[dict[str, str]]) -> list[str]:
    return [one["detail"] for one in items]


def _many() -> dict[str, Any]:
    me, other = add_user("가짜나"), add_user("가짜동료")
    acked, unread, _quiet = add_order(), add_order(), add_order()
    add_change(acked, "2026-12-10", "2026-12-11", hours_ago=9)
    add_change(acked, None, None, hours_ago=8, ack_by=me)
    add_change(acked, None, None, hours_ago=7, ack_by=me)
    add_change(acked, "2026-12-11", "2026-12-12", hours_ago=7)
    add_change(acked, "2026-12-12", "2026-12-13", hours_ago=2)
    add_change(acked, None, None, hours_ago=1, ack_by=other)
    add_change(unread, "2026-12-13", "2026-12-14", hours_ago=1)
    add_change(unread, "2026-12-12", "2026-12-13", hours_ago=30)
    db_session.add(OrderEvent(order_id=unread, event_type="STATUS_CHANGED", payload={"from": DAY, "to": NEXT}))
    db_session.commit()
    return {"user": me}


def test_내가_확인한_뒤에_바뀐_것만_미확인이다(both) -> None:
    got, banner = _alerts(both, _many)
    assert _shown(got[1]["alerts"]) == ["12/12 → 12/13"] and len(got[1]["history"]) == 3
    assert _shown(got[2]["alerts"]) == ["12/12 → 12/13", "12/13 → 12/14"]
    assert got[3] == {"alerts": [], "history": []} and set(got) == {1, 2, 3}
    assert [(chip["order_id"], chip["from_md"], chip["to_md"], chip["count"]) for chip in banner["chips"]] == [
        (1, "12/12", "12/13", 1), (2, "12/12", "12/14", 2)]


def test_로그인한_사람이_없으면_모두_미확인이다(both) -> None:
    got, _ = _alerts(both, lambda: {**_many(), "user": None})
    assert got[1]["alerts"] == got[1]["history"] and len(got[1]["alerts"]) == 3


def test_날짜_표기가_달라도_같은_글을_만든다(both) -> None:
    changes = [("2026-12-10,2026-12-11,2026-12-12,2026-12-13", DAY), (["2026-12-10", "2026-12-11"], ""), ("2026/12/09", "2026.12.10"),
               ("모르는 날", DAY), ("", DAY), ("2026-12-10, 엉뚱", None),
               ("2026-12-10,2026-12-11,2026-12-12", 20261217), ([20261210, "2026-12-11"], DAY)]

    def seed() -> dict[str, Any]:
        order_id = add_order()
        for hours, (before, after) in enumerate(changes):
            add_change(order_id, before, after, hours_ago=50 - hours)
        for payload in (["목록"], "글자", None):
            db_session.add(OrderEvent(order_id=order_id, event_type="CONSTRUCTION_DATE_CHANGED", payload=payload))
        db_session.commit()
        return {"user": None}

    got, _ = _alerts(both, seed)
    assert _shown(got[1]["history"]) == ["12/10, 12/11, 12/12 외 1 → 12/17", "12/10, 12/11 → 미정", "12/9 → 12/10", "12/10 → 미정",
                                          "12/10, 12/11, 12/12 → 미정", "12/11 → 12/17"]


def test_확인한_때는_내가_남긴_확인_기록만_본다() -> None:
    def row(by: int | None, at: Any, kind: str = "SHIPMENT_CHANGE_ACK") -> SimpleNamespace:
        return SimpleNamespace(event_type=kind, created_by_user_id=by, created_at=at)

    rows = [row(1, 3), row(1, 5), row(1, None), row(1, 9, "CONSTRUCTION_DATE_CHANGED"), row(2, 8), row(None, 7)]
    for user, want in ((1, 5), (2, 8), (3, None), (None, None)):
        assert old_alerts.compute_shipment_ack_window(rows, user) == new_alerts.compute_shipment_ack_window(rows, user) == want


def test_바뀐_기록만_때와_번호_차례로_세운다() -> None:
    def row(number: int | None, at: int | None, before: str, kind: str = "CONSTRUCTION_DATE_CHANGED") -> SimpleNamespace:
        return SimpleNamespace(id=number, event_type=kind, created_at=at, payload={"from": before, "to": DAY})

    rows = [row(4, 5, "2026-12-04"), row(2, 5, "2026-12-02"), row(None, 5, "2026-12-01"), row(9, 3, "2026-12-09"),
            row(5, None, "2026-12-05"), row(6, 4, "2026-12-06", "SHIPMENT_CHANGE_ACK")]
    for window, unread in ((None, 4), (3, 3), (5, 0)):
        got = new_alerts._split_alerts_history(rows, window)
        assert got == old_alerts._split_alerts_history(rows, window) and len(got[0]) == unread
        assert [one["from_md"] for one in got[1]] == ["12/9", "12/1", "12/2", "12/4"]


def test_배너의_손님_이름은_주문_칸이_먼저다() -> None:
    document = {"parties": {"customer": {"name": " 문서손님 "}}}
    people = [(" 칸손님 ", document, "칸손님"), (" ", document, "문서손님"), (None, document, "문서손님"), (7, None, "7"), ("", {"parties": None}, ""),
              ("", ["목록"], ""), ("", {"parties": {"customer": {"name": None}}}, "")]
    alerts = {1: {"alerts": [{"from_md": "1/1", "to_md": "1/2"}]}}
    for column, sd, want in people:
        order = SimpleNamespace(id=1, customer_name=column, structured_data=sd)
        got = new_alerts.build_shipment_change_banner([order], alerts)
        assert got == old_alerts.build_shipment_change_banner([order], alerts) and got["chips"][0]["customer_name"] == want
    others = [SimpleNamespace(id=1), SimpleNamespace(id=None, customer_name="번호없음"), SimpleNamespace(id=2), SimpleNamespace(id=3)]
    alerts.update({None: alerts[1], 3: {"alerts": None}})
    got = new_alerts.build_shipment_change_banner(others, alerts)
    assert got == old_alerts.build_shipment_change_banner(others, alerts) and [chip["order_id"] for chip in got["chips"]] == [1]


def test_주문이_없으면_읽지_않는다(both) -> None:
    got, banner = _alerts(both, lambda: {"user": 1})
    assert got == {} and banner == {"count": 0, "chips": [], "overflow": 0}


def test_배너는_다섯_집까지만_보인다(both) -> None:
    def seed() -> dict[str, Any]:
        for _ in range(7):
            add_change(add_order(), "2026-12-15", DAY, hours_ago=1)
        return {"user": None}

    _, banner = _alerts(both, seed)
    assert (banner["count"], len(banner["chips"]), banner["overflow"]) == (7, 5, 2)
