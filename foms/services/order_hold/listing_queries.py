"""보류한 주문을 목록에서 거르고 줄 세우고 세는 조회."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol

from sqlalchemy import String, and_, case, cast, func, not_, or_
from sqlalchemy.orm import Query

from foms.core.clock import get_today_kst
from foms.services.order_hold.listing import is_check_overdue
from foms.services.order_hold.scope import ALL, NONE, ON_HOLD, hold_scope
from models import Order

_HOLD = ("workflow", "hold")
#: 고객과 다시 확인하기로 한 접수. 휴대폰 탭에 수를 보인다.
RECHECK = "RECHECK"
_STEP_IMMINENT = ("measurement_d4", "construction_d3", "production_d2")


class HoldFilters(Protocol):
    """목록을 거르는 값 가운데 보류와 경보에 드는 것."""

    hold: str
    has_alert: str
    alert_type: str


def saved_text(key: str) -> Any:
    """보류에 적힌 값. 적힌 것이 없으면 빈 글이다. SQLite 는 참을 숫자로 내주므로 글로 바꿔 읽는다."""
    return func.coalesce(cast(Order.structured_data[(*_HOLD, key)].as_string(), String), "")


def _is_active() -> Any:
    return saved_text("active").in_(("true", "1"))


def is_held() -> Any:
    """보류한 주문. 일부 제품만 보류한 주문은 상태 글이 바뀌지 않으므로 문서도 함께 본다."""
    return or_(Order.status == ON_HOLD, _is_active())


def is_fully_held() -> Any:
    """주문 전체를 보류한 주문."""
    return and_(is_held(), not_(and_(_is_active(), saved_text("items").not_in(("", "[]")))))


def has_alarm(late: Mapping[str, Any]) -> Any:
    """경보가 붙는 주문. ``late`` 는 늦음 경보마다의 조건이고, 목록의 경보 배지와 같은 주문이 나와야 한다."""
    return or_(Order.erp_urgent.is_(True), and_(or_(*late.values()), not_(is_fully_held())), _is_check_overdue())


def in_hold(found: Query, filters: HoldFilters, late: Mapping[str, Any]) -> Query:
    """보류한 주문이나 경보가 붙은 주문만 남긴다. 보류를 켰을 때만 부른다.

    전체를 보류한 주문은 늦음 경보가 멈춘다. ``late`` 는 늦음 경보마다의 조건이고 위쪽 숫자를 셀 때도 같은 것을 쓴다.
    """
    if filters.hold:
        found = found.filter(is_held())
    if filters.has_alert == "1":
        found = found.filter(has_alarm(late))
    return found.filter(~is_fully_held()) if filters.alert_type in late else found


def _is_check_overdue() -> Any:
    return and_(_is_active(), saved_text("check_date") != "", saved_text("check_date") < get_today_kst().isoformat())


def check_date_order() -> Any:
    """다시 확인할 날이 이른 것부터. 날짜가 없는 옛 보류는 맨 뒤다."""
    day = saved_text("check_date")
    return case((and_(_is_active(), day != ""), day)).asc().nullslast()


def in_check_order(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """한 쪽 안의 주문을 DB 와 같은 차례로 세운다. 날짜가 같으면 DB 가 준 차례를 지킨다."""
    def day(row: dict[str, Any]) -> str:
        hold = ((row["_sd"] or {}).get("workflow") or {}).get("hold") or {}
        return (hold.get("check_date") if hold.get("active") else "") or "9999-99-99"

    return sorted(rows, key=day)


def add_holds(summary: dict[str, Any], stats_query: Any, stage: Any, late: Mapping[str, Any]) -> dict[str, Any]:
    """위쪽 숫자에 보류를 반영한다. 조회는 한 번 더 한다.

    전체를 보류한 주문을 늦음 경보의 수에서 빼고, 전체 · 보류 · 경보 · 재확인 주문 수와 단계마다의 보류 · 경보 수를 더한다.

    Args:
        summary: ``kpis`` 와 ``process_steps``. 이 값을 고친다.
        stats_query: 위쪽 숫자를 셀 주문. 줄 세우는 조건이 없어야 한다.
        stage: 주문을 화면의 단계 이름으로 바꾸는 SQL.
        late: 늦음 경보의 이름마다 그 경보가 붙는 주문의 조건.
    """
    rows = stats_query.with_entities(
        stage.label("stage"), Order.status.label("status"), Order.erp_urgent.label("urgent"),
        Order.structured_data[_HOLD].label("hold"),
        *(case((condition, 1), else_=0).label(name) for name, condition in late.items()),
    ).all()
    kpis, steps = summary["kpis"], {step["label"]: step for step in summary["process_steps"]}
    kpis.update(all_count=len(rows), hold_count=0, alarm_count=0, recheck_count=sum(row.status == RECHECK for row in rows))
    for step in summary["process_steps"]:
        step.update(hold=0, alarm=0)
    for row in rows:
        _count_row(row, kpis, steps.get(row.stage) or {"overdue": 0, "imminent": 0, "hold": 0, "alarm": 0}, late)
    return summary


def _count_row(row: Any, kpis: dict[str, int], step: dict[str, Any], late: Mapping[str, Any]) -> None:
    doc = {"workflow": {"hold": row.hold}}
    scope, lateness = hold_scope(doc, row.status), {name for name in late if getattr(row, name)}
    if scope == ALL:
        for name in lateness:
            kpis[f"{name}_count"] -= 1
        step["overdue"] -= "drawing_overdue" in lateness
        step["imminent"] -= bool(lateness.intersection(_STEP_IMMINENT))
        lateness = set()
    is_alarm = bool(row.urgent or lateness or is_check_overdue(doc))
    kpis["alarm_count"] += is_alarm
    step["alarm"] += is_alarm
    kpis["hold_count"] += scope != NONE
    step["hold"] += scope != NONE
