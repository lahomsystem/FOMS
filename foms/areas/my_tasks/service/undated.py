"""실측 · 시공 · AS 날짜를 아직 정하지 못한 주문."""

from __future__ import annotations

from foms.areas.my_tasks.queries.mine import MineOrder
from foms.areas.my_tasks.schemas import ScheduleKind, UndatedRow, Unplanned
from foms.areas.my_tasks.service.ages import kst_text
from foms.areas.my_tasks.service.days import last_day, next_day, visit_day
from foms.areas.my_tasks.service.gather import Gathered
from foms.areas.my_tasks.service.row_text import as_text, items_text
from foms.areas.my_tasks.service.stages import before_done, before_drawing
from foms.services.datetime_kst import parse_datetime_utc
from foms.services.erp_permissions import can_edit_construction_schedule
from foms.services.measurement_undated import is_measurement_undated
from foms.services.orders.sales_delivery_link import STATUS_ASSIGNED, derive_display_state
from foms.services.shipment_dashboard_helpers import is_sales_delivery_order

__all__ = ["undated", "unplanned"]

#: 영업이 전하기로만 하고 함께 갈 실측 주문은 아직 안 고른 상태.
_NOT_PLANNED = "unassigned"


def undated(got: Gathered) -> list[UndatedRow]:
    """시공 · AS · 실측 차례이고, 그 안에서는 주문 번호 순이다. AS 와 시공이 둘 다 미정이면 두 줄이다.

    실측한 지 한 달이 넘도록 시공일이 없는 주문은 `unplanned` 가 따로 모은다.

    여기서 넣는 날짜는 시공일뿐이다. 실측일은 CS팀이 잡고, AS 방문일은 AS 화면에서 잡는다.
    """
    can_build = can_edit_construction_schedule(got.user)
    return [
        *(_row(got, one, "construction", can_build) for one in got.mine if _unbuilt(got, one)),
        *(_row(got, one, "as", False) for one in got.mine if _unvisited(got, one)),
        *(_row(got, one, "measurement", False) for one in got.mine if _unmeasured(got, one)),
    ]


def _row(got: Gathered, one: MineOrder, kind: ScheduleKind, can_set: bool) -> UndatedRow:
    item = as_text(got, one.id) if kind == "as" else items_text(got, one.id)
    return UndatedRow(
        kind=kind, id=one.id, name=got.words[one.id].name, item=item, can_set=can_set
    )


def _unmeasured(got: Gathered, one: MineOrder) -> bool:
    """실측일이 있는 주문은 문서째 읽지 않으므로, 문서가 없으면 미정이 아니다."""
    order = got.orders.get(one.id)
    if order is None or not one.maybe_unmeasured or one.self_measured:
        return False
    return is_measurement_undated(order)


def _unbuilt(got: Gathered, one: MineOrder) -> bool:
    """시공일을 잡아야 하는 주문. 지난 시공일이 있으면 미정이 아니라 시공일이 지난 것이다."""
    if before_done(one):
        return not got.days[one.id].construction
    return _measured_only(got, one) and _measured_on(got, one) >= got.month_ago


def unplanned(got: Gathered) -> list[Unplanned]:
    """실측한 지 한 달이 넘도록 시공일이 없는 주문. 최근에 실측한 것부터 선다."""
    rows = [
        Unplanned(
            id=one.id,
            name=got.words[one.id].name,
            phone=got.words[one.id].phone,
            measured=_measured_on(got, one),
            item=items_text(got, one.id),
        )
        for one in got.mine
        if _measured_only(got, one) and _measured_on(got, one) < got.month_ago
    ]
    return sorted(rows, key=lambda row: (row["measured"], row["id"]), reverse=True)


def _measured_only(got: Gathered, one: MineOrder) -> bool:
    """실측은 갔다 왔는데 단계도 그대로고 시공일도 없는 주문. 실측 줄에도 시공 줄에도 안 나오는 것이다.

    AS 를 접수한 적이 있으면 AS 만 받으려고 적은 주문이라 뺀다.
    """
    days = got.days[one.id]
    if not before_drawing(one) or one.had_as or days.construction:
        return False
    return not next_day(days.measurement, got.today.isoformat()) and not _unmeasured(got, one)


def _measured_on(got: Gathered, one: MineOrder) -> str:
    """실측한 날. 자가실측이라 날이 없으면 지금 단계가 된 날이고, 그것도 모르면 빈 글이다."""
    measured = last_day(got.days[one.id].measurement, got.today.isoformat())
    return measured or kst_text(parse_datetime_utc(one.stage_at))[:10]


def _unvisited(got: Gathered, one: MineOrder) -> bool:
    """AS 하러 갈 날이 없는 주문. 영업이 전하는 AS 는 이미 전했거나 택배로 보내면 뺀다."""
    order = got.orders.get(one.id)
    if order is None or not one.as_open:
        return False
    days = got.days[one.id]
    if not is_sales_delivery_order(order):
        return not visit_day(days, got.today)
    state = derive_display_state(order.structured_data)
    return state == _NOT_PLANNED or (state == STATUS_ASSIGNED and not days.delivery)
