"""주문 목록의 한 줄에 보일 보류. 이미 읽은 주문만 쓰고 조회하지 않는다."""

from __future__ import annotations

import datetime
from typing import Any, Optional

from foms.core.clock import get_today_kst
from foms.services.order_hold.access import enabled, staff_can_change
from foms.services.order_hold.reasons import stage_of
from foms.services.order_hold.scope import ALL, NONE, SOME, hold_scope, read_hold_doc
from foms.services.order_hold.view import show_hold

#: 주문 전체를 보류하면 멈추는 늦음 경보. 직원이 손으로 켜는 '긴급'은 늦음이 아니라서 그대로 둔다.
LATE_ALERTS = ("measurement_d4", "construction_d3", "production_d2", "drawing_overdue")
#: 확인일이 지난 보류에 붙는 경보.
CHECK_ALERT = "hold_overdue"

_WEEKDAYS = "월화수목금토일"


def with_particle(name: str) -> str:
    """이름 뒤에 '이'나 '가'를 붙인다. 마지막 글자에 받침이 있으면 '이'다."""
    code = ord(name[-1]) - ord("가")
    has_final = 0 <= code < 11172 and code % 28 != 0
    return f"{name}{'이' if has_final else '가'}"


def short_date(iso: str) -> str:
    """``2027-01-04`` 를 ``1/4(월)`` 로 적는다."""
    day = datetime.date.fromisoformat(iso)
    return f"{day.month}/{day.day}({_WEEKDAYS[day.weekday()]})"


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
    hold = show_hold(sd, order.status)
    if hold is None:
        return {"tag": "", "button": button}
    return {
        "tag": "일부 보류" if scope == SOME else "보류", "button": button,
        "why": hold["reason"] or "까닭 없음", "since": _since(hold), "only": ", ".join(hold["items"]),
        "check": _check_text(hold), "is_overdue": hold["is_overdue"],
    }


def _since(hold: dict[str, Any]) -> str:
    """보류한 지 며칠째인지. 언제 보류했는지 모르는 옛 보류는 빈 글이다."""
    if not hold["held_on"]:
        return ""
    return f"{hold['days']}일째" if hold["days"] > 0 else "오늘부터"


def _check_text(hold: dict[str, Any]) -> str:
    """누가 언제 다시 확인하는지."""
    if not hold["check_date"]:
        return ""
    name = (hold["owner"] or {}).get("name") or "담당"
    left = (datetime.date.fromisoformat(hold["check_date"]) - get_today_kst()).days
    if left < 0:
        return f"{name} 확인일이 {-left}일 지났습니다"
    if left == 0:
        return f"오늘 {with_particle(name)} 다시 확인합니다"
    return f"{with_particle(name)} {short_date(hold['check_date'])}에 다시 확인합니다"
