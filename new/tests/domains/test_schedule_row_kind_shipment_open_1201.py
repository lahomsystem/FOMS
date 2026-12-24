"""출고만 "열림"을 도면 · 컨펌 단계까지 본다(사장님 2026-12-01 "출고도 세기") — AS 상태인데 아직 만들기 전인 주문.

``test_schedule_row_kind_surfaces.py`` 에서 갈라 낸 묶음이다(파일 크기 래칫 500줄). 주문 만들기 · 로그인 도우미와
캐시 되돌리기 fixture 는 그 파일 것을 그대로 쓴다. 대조군: 완료 · CS 단계 AS 주문은 지금처럼 안 세고,
시공 탭 · AS 접수는 그대로다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.orders import schedule_row_kind as rk
from foms.services.shipment.tablet_day_sheet import build_tablet_day_sheet
from foms.services.shipment_dashboard_display import attach_shipment_row_kinds
from foms.services.shipment_read_model import compute_shipment_panel_aggregates
from models import Order
from tests.domains.test_schedule_row_kind_surfaces import (  # noqa: F401 — _reset_cache 는 fixture
    WORKERS,
    _cut,
    _d,
    _first,
    _loaded,
    _login,
    _order,
    _reset_cache,
    _rows,
)


def test_shipment_open_stages_match_what_the_production_home_counts() -> None:
    """출고가 AS 주문을 세는 단계 = 생산 첫 화면이 세는 단계(도면 · 컨펌 · 생산 · 시공) + 시공중 표기 하나.
    도면 · 컨펌 값은 단계 이름표(영어 코드 · 한글 이름)와 같고, 시공 · AS 화면 묶음은 넓히지 않는다."""
    from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE
    from foms.services.production_home_read_model import PRODUCTION_HOME_STAGE_CODES

    assert set(rk.BEFORE_PRODUCTION_STAGE_CODES) == {
        code for name in ("도면", "고객컨펌") for code in (name, STAGE_NAME_TO_CODE[name])}
    assert set(rk.SHIPMENT_OPEN_STAGE_CODES) - {"CONSTRUCTING"} == set(PRODUCTION_HOME_STAGE_CODES)
    assert not set(rk.BEFORE_PRODUCTION_STAGE_CODES) & set(rk.MAIN_FLOW_OPEN_STAGE_CODES)  # 시공 · AS 화면은 그대로


@pytest.mark.parametrize("stage", ["DRAWING", "도면", "CONFIRM", "고객컨펌"])
def test_row_kind_before_production_is_open_only_for_shipment(stage) -> None:
    order = SimpleNamespace(status="AS_RECEIVED", erp_stage_code=stage)
    ship = rk.SHIPMENT_OPEN_STAGE_CODES
    assert tuple(rk.row_kind(order, on_construction_date=True, on_as_visit_date=False, stages=ship)) == (False, False)
    assert tuple(rk.row_kind(order, on_construction_date=False, on_as_visit_date=True, stages=ship)) == (True, False)
    assert tuple(rk.row_kind(order, on_construction_date=True, on_as_visit_date=True, stages=ship)) == (False, True)
    assert tuple(rk.row_kind(order, on_construction_date=True, on_as_visit_date=False)) == (True, False)  # 시공 · AS 화면
    assert rk.as_hides_main_flow(order) is True and rk.as_hides_main_flow(order, ship) is False


def test_panel_aggregates_count_as_order_still_before_production(app) -> None:
    """견본: AS 상태 + 도면(또는 컨펌) 단계 + 앞날 시공일 → 출고 날짜 단추가 센다(생산 화면과 같은 수).
    대조군: 완료 + AS 의 시공일은 지금처럼 안 센다, AS 아닌 도면 주문 · 생산 + AS 는 그대로 센다."""
    drawing_as = _order("가짜띠도면AS", stage="DRAWING", status="AS_RECEIVED", cons=_d(2), workers=["가짜기사"])
    confirm_as = _order("가짜띠컨펌AS", stage="고객컨펌", status="AS", cons=_d(2))
    done_as = _order("가짜띠완료AS2", stage="COMPLETED", status="AS_RECEIVED", cons=_d(2), workers=["가짜기사"])
    cs_as = _order("가짜띠CS AS2", stage="CS", status="AS_COMPLETED", cons=_d(2))
    plain_drawing = _order("가짜띠도면일반", stage="DRAWING", cons=_d(2))
    prod_as = _order("가짜띠생산AS2", stage="PRODUCTION", status="AS_RECEIVED", cons=_d(2))
    today = get_today_kst()
    agg = compute_shipment_panel_aggregates(_loaded(drawing_as, confirm_as, done_as, cs_as, plain_drawing, prod_as),
                                            today, today + datetime.timedelta(days=14), {"가짜기사": WORKERS[0]})
    assert agg["construction_counts"] == {_d(2): 4}  # 도면 AS · 컨펌 AS · 도면 일반 · 생산 AS
    assert agg["spec_units_by_date"] == {_d(2): 40.0}
    assert agg["assigned_workers_by_date"] == {_d(2): ["가짜기사"]}  # 도면 AS 의 시공자(완료 AS 시공자는 안 센다)


def test_shipment_rows_and_strip_agree_for_as_order_before_production(app, client, monkeypatch) -> None:
    """표 줄 = 단추 + AS 줄: 도면 단계 AS 주문의 시공일 줄은 시공 줄로 그리고 단추에도 센다.
    그 주문의 AS 방문일만 걸린 날은 지금처럼 AS 줄이고 단추에 안 센다. 대조군: 완료 + AS 는 AS 줄 · 안 셈."""
    drawing_as = _order("가짜표도면AS", stage="DRAWING", status="AS_RECEIVED", cons=_d(1), as_visit=_d(3))
    done_as = _order("가짜표완료AS2", stage="COMPLETED", status="AS_RECEIVED", cons=_d(1))
    plain = _order("가짜표일반2", stage="CONSTRUCTION", cons=_d(1))
    _login(client, monkeypatch)
    html = client.get(f"/erp/shipment?date={_d(1)}").get_data(as_text=True)

    def _tr(oid: int) -> str:
        return _cut(html, f'<tr id="shipment-row-{oid}"', "</tr>")

    assert 'data-as="0"' in _tr(drawing_as) and '<span class="badge bg-danger mb-1">AS</span>' not in _tr(drawing_as)
    assert 'data-as="1"' in _tr(done_as)  # 대조군
    assert 'data-as="0"' in _tr(plain)
    strip = _cut(html, f'<a id="date-{_d(1)}"', "</a>")
    assert '<span class="badge badge-count erp-scheduler-count">2</span>' in strip  # 도면 AS + 일반, 완료 AS 는 빠짐
    visit_day = client.get(f"/erp/shipment?date={_d(3)}").get_data(as_text=True)
    assert 'data-as="1"' in _cut(visit_day, f'<tr id="shipment-row-{drawing_as}"', "</tr>")  # AS 방문일만 = AS 줄
    assert '<span class="badge badge-count erp-scheduler-count">0</span>' in _cut(
        visit_day, f'<a id="date-{_d(3)}"', "</a>")  # 단추에 안 셈

    (row,) = _loaded(drawing_as)
    attach_shipment_row_kinds([row], target_date=_d(1))
    assert (row.schedule_row_is_as, row.schedule_as_visit_too) == (False, False)
    sheet = build_tablet_day_sheet([row], WORKERS, _d(1))
    assert [(r["is_as"], r["units"]) for g in sheet["groups"] for r in g["rows"]] == [(False, 10.0)]  # 하루치 출고표


def test_construction_and_as_screens_keep_before_production_as_order_as_before(app) -> None:
    """시공 탭 첫 화면은 도면 단계 AS 집의 시공일을 넣지 않는다. AS 아닌 도면 집은 2026-12-17 부터 '도면 대기'로 든다
    (출고팀이 시공일을 잡으면 단계와 상관없이 보인다).
    AS 접수는 도면 단계 주문의 시공자 칸을 이제 안 비운다(사장님 2026-12-01 답 121 "만들기 전 주문은 시공자 유지" —
    자세한 시험은 test_as_register_keeps_workers_before_production_1201.py)."""
    from foms.services.orders.as_cycle_service import clears_workers_on_register

    drawing_as = _order("가짜시공탭도면AS", stage="DRAWING", status="AS_RECEIVED", cons=_d(0), workers=["가짜기사"])
    plain_drawing = _order("가짜시공탭도면일반", stage="DRAWING", cons=_d(0))
    prod_as = _order("가짜시공탭생산AS", stage="PRODUCTION", status="AS_RECEIVED", cons=_d(0))  # 대조군: 든다
    rows = _rows(_first(selected=_d(0)))
    assert prod_as in rows and drawing_as not in rows  # 대조군: 도면 단계 AS 집의 시공일 줄은 짝이 안 맞아 빠진다
    assert plain_drawing in rows and rows[plain_drawing]["stage"] == "도면 대기"
    assert clears_workers_on_register(db_session.get(Order, drawing_as), {"construction_workers": ["가짜기사"]}) is False
