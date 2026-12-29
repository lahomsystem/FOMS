"""주문 목록의 한 줄에 보일 보류. 이미 읽은 주문만 쓰고 조회하지 않는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.core.clock import get_today_kst
from foms.services.order_hold.access import enabled, staff_can_change
from foms.services.order_hold.reasons import stage_of
from foms.services.order_hold.scope import ALL, NONE, hold_scope, read_hold_doc
from foms.services.order_hold.shown import hold_words

#: 주문 전체를 보류하면 멈추는 늦음 경보. 직원이 손으로 켜는 '긴급'은 늦음이 아니라서 그대로 둔다.
LATE_ALERTS = ("measurement_d4", "construction_d3", "production_d2", "drawing_overdue")
#: 확인일이 지난 보류에 붙는 경보.
CHECK_ALERT = "hold_overdue"


def is_check_overdue(sd: Any) -> bool:
    """다시 확인할 날이 지났는지."""
    return "" < (read_hold_doc(sd).get("check_date") or "") < get_today_kst().isoformat()


def settle_alerts(alerts: dict[str, Any], sd: Any, status: Any) -> dict[str, Any]:
    """보류한 주문의 경보를 고친다. 전체를 보류했으면 늦음 경보를 끄고, 확인일이 지났으면 그 경보를 켠다.

    일부 제품만 보류한 주문은 나머지 제품이 계속 가므로 늦음 경보도 그대로다.
    """
    if not enabled():
        return alerts
    stopped = dict.fromkeys(LATE_ALERTS, False) if hold_scope(sd, status) == ALL else {}
    return {**alerts, **stopped, CHECK_ALERT: is_check_overdue(sd)}


def can_change_in_list(user: Any) -> bool:
    """목록에 단추를 그릴지. 목록에는 볼 수 있는 주문만 나오므로 줄마다 따지지 않고 한 번만 묻는다."""
    return enabled() and staff_can_change(user)


def hold_row(order: Any, sd: dict[str, Any], can_change: bool) -> Optional[dict[str, Any]]:
    """목록의 한 줄에 그릴 표 · 까닭 · 단추. 스위치가 꺼져 있으면 None 이다."""
    if not enabled():
        return None
    scope = hold_scope(sd, order.status)
    button = "" if not can_change or stage_of(order) is None else "hold" if scope == NONE else "free"
    return {**(hold_words(sd, order.status) or {"tag": ""}), "button": button}
