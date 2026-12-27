"""출고 · 시공 화면의 시공자 이름 — AS 를 받은 주문은 시공 줄 = 본 시공자, AS 줄 = 지금 시공자 칸(설계서
``docs/specs/2026-12-15-as-main-installer-and-as-pay_SPEC.md`` §2.3).

견본: 완료 단계 + AS 접수 + 본 시공자 칸 ``가짜본기사`` + 지금 시공자 칸 ``가짜AS기사``, 시공일 12-14 · AS 방문일 12-20.
본 시공자를 보이는 시공 줄은 시공자를 고칠 수 없다 — 거기서 고르면 지금 시공자 칸(AS 담당)이 본 시공자 이름으로 덮인다.
대조군: 본 시공자 칸이 없는 옛 주문은 지금처럼 시공일에도 AS 줄 · 지금 시공자 칸 이름이다. 이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import itertools
from types import SimpleNamespace

from db import db_session
from tests.support import construction_home_paths as home_code
from tests.support.construction_home_paths import _DayRow
from foms.services.orders.schedule_row_kind import row_is_as
from tests.support import ship_board_paths as phone_rows
from tests.support.ship_assign_paths import has_main
from tests.support.ship_board_paths import _row_workers
from tests.support.ship_board_paths import attach_shipment_row_kinds
from tests.support import ship_board_paths as phone_sheet
from models import Order, OrderScheduleDate

CONS, VISIT = "2026-12-14", "2026-12-20"
MAIN, NOW = "가짜본기사", "가짜AS기사"
_seq = itertools.count(1)


def _order(*, main: bool = True, until: str | None = None) -> Order:
    n = next(_seq)
    shipment: dict = {"construction_workers": [NOW]}
    if main:
        shipment["main_installers"] = [MAIN]
    if until:
        shipment["main_installers_until"] = until
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": f"가짜이름손님{n}"}},
        "workflow": {"stage": "COMPLETED"},
        "items": [{"product_name": "가짜장", "spec_width": "3000", "quantity": 1}],
        "site": {"address_full": "가짜시 가짜구 이름로 1"},
        "schedule": {"construction": {"date": CONS, "time": "오전"}, "as_visit": {"date": VISIT, "type": "AS"}},
        "shipment": shipment,
    }
    order = Order(received_date=CONS, customer_name=f"가짜이름손님{n}", phone="010-0000-0000", address="가짜시 가짜구",
                  product="가짜장", status="AS_RECEIVED", manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code="COMPLETED")
    db_session.add(order)
    db_session.flush()
    for kind, day in (("construction", CONS), ("as_visit", VISIT)):
        db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=day, source="beta_schedule"))
    db_session.commit()
    return db_session.get(Order, order.id)


def _names_on(order: Order, day: str) -> tuple[bool, list[str], list[str]]:
    """(AS 줄인가, 폰 목록 줄 이름, 태블릿 하루치 출고표 이름)."""
    attach_shipment_row_kinds([order], target_date=day)
    return row_is_as(order), phone_rows.day_worker_names(order, None, {}), _row_workers(order)


def _user(name: str) -> SimpleNamespace:
    return SimpleNamespace(id=0, username=f"user-{name}", name=name, role="STAFF", team="CONSTRUCTION")


def test_시공_줄은_본_시공자_AS_줄은_지금_칸(app) -> None:
    order = _order()
    assert _names_on(order, CONS) == (False, [MAIN], [MAIN])
    assert _names_on(order, VISIT) == (True, [NOW], [NOW])


def test_옛_주문은_그대로_지금_칸(app) -> None:
    order = _order(main=False)
    assert _names_on(order, CONS) == (True, [NOW], [NOW])  # 본 흐름이 닫힌 옛 AS 주문 = 날짜와 무관하게 AS 줄
    assert _names_on(order, VISIT) == (True, [NOW], [NOW])


def test_폰_내_줄은_본_시공자에게_시공_줄_AS_기사에게_AS_줄(app) -> None:
    order = _order()
    main_user, as_user = _user(MAIN), _user(NOW)
    assert phone_rows.not_my_day(order, CONS, main_user, {}) is False
    assert phone_rows.not_my_day(order, VISIT, main_user, {}) is True
    assert phone_rows.not_my_day(order, CONS, as_user, {}) is True
    assert phone_rows.not_my_day(order, VISIT, as_user, {}) is False


def test_시공_화면_시공자_칸_거르기도_줄_종류로(app) -> None:
    """시공 첫 화면 시공자 칸 — 그날 줄(줄 종류가 붙은 _DayRow)로 이름을 읽는다(주문만 보면 AS 줄도 본 시공자로 읽혔다)."""
    order = _order()
    cons_row = _DayRow(order, CONS, has_cons=True, has_as=False)
    as_row = _DayRow(order, VISIT, has_cons=False, has_as=True)
    rows = [cons_row, as_row]
    assert home_code.absent_pairs(rows, worker=NOW) == {(order.id, CONS)}
    assert home_code.absent_pairs(rows, worker=MAIN) == {(order.id, VISIT)}


def test_폰_세부_창_본_시공자_줄은_본_시공자_칸을_고친다(app, monkeypatch) -> None:
    """사장님 2026-12-17 — 본 시공자 줄도 폰에서 고른다. 단추는 본 시공자 이름을 받고, 저장은 main_row 로 본 시공자 칸만."""
    monkeypatch.setattr(*phone_sheet.patch_target("can_edit_shipment"), lambda _u: True)
    monkeypatch.setattr(*phone_sheet.patch_target("is_list_freelancer"), lambda _u: False)
    order, old = _order(), _order(main=False)
    user = _user("가짜출고팀")
    main = phone_sheet.phone_assign_view(order, [], None, {}, user, is_as=False)
    assert main is not None and main["main"] is True and main["main_workers"] == [MAIN]
    as_row = phone_sheet.phone_assign_view(order, [], None, {}, user, is_as=True)
    assert as_row is not None and as_row["main"] is False and as_row["main_workers"] == []
    plain = phone_sheet.phone_assign_view(old, [], None, {}, user, is_as=False)  # 대조군 — 본 시공자 칸이 없는 주문
    assert plain is not None and plain["main"] is False
    monkeypatch.setattr(*phone_sheet.patch_target("can_edit_shipment"), lambda _u: False)
    assert phone_sheet.phone_assign_view(order, [], None, {}, user, is_as=False) is None  # 권한 없으면 그대로 없다


def test_폰_세부_창_틀은_본_시공자_줄에_표시를_단다() -> None:
    from pathlib import Path

    src = (Path(__file__).resolve().parents[2] / "templates/shipment/partials/shipment_phone_sheet.html").read_text(encoding="utf-8")
    assert "' data-ship-main-row' if phone_assign.main" in src
    assert src.count('<div class="ship-ph-wk"{{ _wk_main }}') == 2  # 품목 여럿 · 하나 둘 다
    assert "data-workers='{{ _wk_names|tojson }}'" in src
    assert "_load_edit = _edit and phone_assign and not phone_assign.main" in src  # 상차지는 예전처럼 읽기만


def _render_tablet_grid(flask_app, order: Order, *, main_row: bool) -> str:
    from flask import render_template

    order.ship_row_main = main_row
    row = SimpleNamespace(order=order, workers=[{"name": MAIN, "color_index": 1}], marks=None, no=1, units=3.0,
                          is_as=False, as_visit_too=False, item_lines=None)
    sheet = {"groups": [{"rows": [row], "unassigned": False, "separate": False}], "people": [], "total": 1,
             "unassigned": 0}
    with flask_app.test_request_context("/"):
        return render_template("shipment/partials/tablet_ship_grid.html", tablet_day_sheet=sheet,
                               can_edit_shipment=True, shipment_freelancer_view=False)


def test_태블릿_표_본_시공자_줄은_본_시공자_칸을_고친다(app) -> None:
    """2026-12-17 사장님 결정 — 본 시공자 줄도 고를 수 있고, 칸 표시(data-ship-main-row)로 저장이 본 시공자 칸만 고친다."""
    order = _order()
    attach_shipment_row_kinds([order], target_date=CONS)
    # 라우트가 붙이는 값과 같은 판정(foms/web/shipment/dashboard.py — 시공 줄이고 본 시공자 칸이 있으면 참).
    assert (not row_is_as(order) and has_main(order.structured_data)) is True
    main = _render_tablet_grid(app, order, main_row=True)
    assert MAIN in main and "data-ship-worker-cell" in main and "data-ship-main-row" in main
    plain = _render_tablet_grid(app, order, main_row=False)  # 대조군: 보통 줄엔 표시가 없다
    assert "data-ship-worker-cell" in plain and "data-ship-main-row" not in plain


def test_PC_표_본_시공자_줄은_편집_칸을_감춘다(app) -> None:
    from pathlib import Path

    src = Path("templates/shipment/partials/dashboard_main.html").read_text(encoding="utf-8")
    cell = src[src.index('class="shipment-field-cell shipment-worker-cell'):src.index('data-label="담당자"')]
    assert '<td{% if _wk_main %} data-ship-main-row{% endif %} class="shipment-field-cell shipment-worker-cell' in src
    assert "r.ship_row_main" in src and "r.ship_row_workers" in src
    assert "can_edit_shipment" not in cell and "_pc_assign" not in cell  # 칸 안 단추는 모두 _wk_edit · _wk_assign 로 막는다


def test_본_시공자_칸을_적은_접수_날_뒤의_새_시공일은_지금_칸(app) -> None:
    """강제 단계 변경으로 다시 시공하면 새 시공일 줄은 지금 시공자 칸이다(본 시공자 칸은 그 칸을 적은 접수 날까지만)."""
    assert _names_on(_order(until=CONS), CONS) == (False, [MAIN], [MAIN])   # 접수 날 당일까지는 본 시공자
    assert _names_on(_order(until="2026-12-13"), CONS) == (False, [NOW], [NOW])
