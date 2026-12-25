"""내 주문을 한 번에 골라, 어느 묶음에 넣을지 정하는 데 필요한 칸만 읽는다.

'내 주문' 조건은 무거워서 여기서 한 번만 건다. 다른 조회는 여기서 얻은 주문 번호로 찾는다.
"""

from __future__ import annotations

import datetime
from typing import Any, NamedTuple

from sqlalchemy import and_, case, false, func, or_, select
from sqlalchemy.orm import Session, scoped_session

from foms.services.drawing_workbench_read_model import (
    CONFIRM_STAGE_CODES,
    DRAWING_STAGE_CODES,
    PRODUCTION_TAB_STAGE_CODES,
)
from foms.services.erp_display import self_measurement_four_checks_done
from foms.services.erp_permissions import (
    build_mine_sql_filter,
    is_list_freelancer,
    mine_membership_clause,
)
from foms.services.measurement_undated import measurement_undated_clause
from foms.services.orders.as_axis_read import AS_OPEN_VALUES, AS_VALUES
from foms.services.orders.schedule_row_kind import (
    CONSTRUCTION_STAGE_CODES,
    construction_line_clause,
    remake_visit_line_clause,
)
from models import Order, OrderAssignment, ProductionRun

__all__ = ["BEFORE_DRAWING_STAGES", "MineOrder", "my_orders", "unbuilt_orders"]

#: 도면이 영업에게 와 있는 상태.
_ARRIVED = "TRANSFERRED"

#: 실측이 아직 안 끝난 단계.
BEFORE_DRAWING_STAGES = ("RECEIVED", "주문접수", "MEASURE", "실측")

#: 만들기 전 단계. AS 를 접수했어도 시공일은 처음 시공하러 가는 날이다.
_BEFORE_PRODUCTION = (*BEFORE_DRAWING_STAGES, *DRAWING_STAGE_CODES, *CONFIRM_STAGE_CODES)

#: 도면 상태를 볼 단계. 시공이 끝난 옛 주문에도 도면 상태가 남아 있어 단계로 먼저 좁힌다.
#: 시공 직전에 고친 도면이 오기도 하고, 실측을 마쳤다고 누르기 전에 도면이 오기도 한다.
_DRAWING_STAGES = (*_BEFORE_PRODUCTION, *PRODUCTION_TAB_STAGE_CODES, *CONSTRUCTION_STAGE_CODES)

#: AS 를 접수한 적이 있는 주문의 AS 축 값.
_AS_KNOWN = tuple(value for value in AS_VALUES if value != "NONE")


class MineOrder(NamedTuple):
    """내 주문 한 건에서 묶음을 가르는 칸.

    Attributes:
        stage: 지금 단계. 코드이거나 한글 이름이다.
        stage_at: 지금 단계가 된 시각(UTC, 시간대 표시 없음).
        as_open: AS 가 열려 있는지.
        had_as: AS 를 접수한 적이 있는지. 끝난 AS 도 센다.
        drawing_status: 도면 상태. 시공이 끝난 주문이면 읽지 않고 빈 글이다.
        old_drawing_status: 옛 칸에 적힌 도면 상태. 읽는 조건은 위와 같다.
        as_drawing_status: 마지막 AS 도면의 상태. AS 가 열려 있지 않으면 빈 글이다.
        install_line: 시공일을 시공 일정으로 그리는 주문인지.
        remake_line: 재시공 재방문일을 시공 일정으로 그리는 주문인지.
        maybe_unmeasured: 실측일이 비었는지 확인해 볼 주문인지.
        making: 생산 단계에서 공장이 [제작 시작]을 누른 주문인지.
        self_measured: 자가실측 네 가지를 마쳐 실측하러 갈 일이 없는 주문인지.
    """

    id: int
    stage: str
    stage_at: datetime.datetime | None
    as_open: bool
    had_as: bool
    drawing_status: str
    old_drawing_status: str
    as_drawing_status: str
    install_line: bool
    remake_line: bool
    maybe_unmeasured: bool
    making: bool
    self_measured: bool

    @property
    def awaits_confirm(self) -> bool:
        """고객 컨펌을 기다리는 주문인지. 옛 칸에만 적힌 상태는 처리할 수 없어 보지 않는다."""
        return self.drawing_status == _ARRIVED

    @property
    def drawn(self) -> str:
        """도면이 어디까지 됐는지. 새 칸이 비었으면 옛 칸을 본다(`effective_drawing_status` 와 같다)."""
        return self.drawing_status.strip().upper() or self.old_drawing_status.strip().upper()


def _scope() -> Any:
    """협력사 주문 · 초안 · 지운 주문을 빼고, 끝난 지 오래된 주문은 AS 가 열려 있을 때만 넣는다."""
    return and_(
        Order.partner_org_id.is_(None),
        or_(
            Order.dashboard_active_filter(),
            and_(Order.active_filter(), Order.as_axis_status.in_(AS_OPEN_VALUES)),
        ),
    )


def _mine(user: Any, scope: Any) -> Any:
    """담당 이름이 나이거나, 담당 이름은 달라도 영업 담당으로 따로 지정된 주문. 누구인지 모르면 한 건도 맞지 않는다.

    주문을 등록할 때 저절로 적힌 담당은 보지 않는다. 등록만 한 사람(대부분 CS)이 적혀 있기 때문이다.
    """
    named = mine_membership_clause(build_mine_sql_filter(user, scope="sales"), scope_conds=[scope])
    if named is None:
        return false()
    if is_list_freelancer(user):
        return named
    assigned = select(OrderAssignment.order_id).where(
        OrderAssignment.domain == "SALES",
        OrderAssignment.active.is_(True),
        OrderAssignment.user_id == user.id,
        OrderAssignment.source != "INITIAL_OWNER",
    )
    return or_(named, Order.id.in_(assigned))


def _flag(condition: Any) -> Any:
    return case((condition, 1), else_=0)


def _text_when(condition: Any, value: Any) -> Any:
    """조건에 맞는 주문만 문서를 열어 글을 꺼낸다."""
    return func.coalesce(case((condition, value)), "")


def _making() -> Any:
    """공장이 만들기 시작한 주문. 생산 화면이 '제작 대기'를 가르는 조건과 같다."""
    started = select(ProductionRun.id).where(
        ProductionRun.order_id == Order.id, ProductionRun.is_current.is_(True)
    )
    return and_(Order.erp_stage_code.in_(PRODUCTION_TAB_STAGE_CODES), started.exists())


def my_orders(db: Session | scoped_session, user: Any, only: int | None = None) -> list[MineOrder]:
    """내 주문 전부. 조회는 한 번이다.

    Args:
        only: 주면 그 번호의 주문만 본다. 내 주문이 아니면 빈 목록이다.
    """
    scope = _scope() if only is None else and_(Order.id == only, _scope())
    return _read(db, scope, _mine(user, scope))


def unbuilt_orders(db: Session | scoped_session) -> list[MineOrder]:
    """누구 것인지 가리지 않고, 시공이 아직 안 끝난 주문 전부. 조회는 한 번이다."""
    return _read(db, _scope(), Order.erp_stage_code.in_(_DRAWING_STAGES))


def _read(db: Session | scoped_session, *conditions: Any) -> list[MineOrder]:
    drawing_stage = Order.erp_stage_code.in_(_DRAWING_STAGES)
    as_open = Order.as_axis_status.in_(AS_OPEN_VALUES)
    doc = Order.structured_data
    rows = (
        db.query(
            Order.id,
            func.coalesce(Order.erp_stage_code, ""),
            Order.erp_stage_updated_at,
            _flag(as_open),
            _flag(Order.as_axis_status.in_(_AS_KNOWN)),
            _text_when(drawing_stage, doc["drawing_status"].as_string()),
            _text_when(drawing_stage, doc[("drawing", "status")].as_string()),
            _text_when(as_open, doc["as_drawing_status"].as_string()),
            _flag(or_(Order.erp_stage_code.in_(_BEFORE_PRODUCTION), construction_line_clause(Order))),
            _flag(remake_visit_line_clause(Order)),
            _flag(measurement_undated_clause()),
            _flag(_making()),
            Order.is_self_measurement,
            Order.measurement_completed,
            Order.regional_sales_order_upload,
            Order.regional_blueprint_sent,
            Order.regional_order_upload,
        )
        .filter(*conditions)
        .order_by(Order.id)
        .all()
    )
    return [
        MineOrder(
            row[0], row[1], row[2], bool(row[3]), bool(row[4]), *row[5:8], *map(bool, row[8:12]),
            self_measurement_four_checks_done(row),
        )
        for row in rows
    ]
