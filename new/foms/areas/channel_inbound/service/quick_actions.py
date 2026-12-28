"""채널톡 명령에 주문 요약으로 답한다."""

from __future__ import annotations

import logging
from typing import Any

from foms.areas.channel_inbound.queries.identity import get_user_by_manager_id
from foms.core.db import get_db
from foms.persistence.main.models import Order
from foms.services.orders.manager_names import order_manager_label
from foms.services.orders.order_mutation_policy import user_can_read_order

logger = logging.getLogger("foms.services.channel_quick_actions")

STATUS_MAP = {
    "RECEIVED": "접수",
    "MEASURE": "실측",
    "DRAWING": "도면",
    "CONFIRM": "컨펌",
    "PRODUCTION": "생산",
    "CONSTRUCTION": "시공",
    "CS": "CS",
    "COMPLETED": "완료",
    "AS": "AS",
}

__all__ = [
    "STATUS_MAP",
    "parse_foms_command",
    "process_foms_command",
]


def parse_foms_command(text: str) -> tuple[str, str]:
    """'주문 1234' 같은 명령을 (무엇을, 번호)로 나눈다. 낱말이 모자라면 둘 다 빈 글자다."""
    parts = str(text).strip().split()
    if len(parts) >= 2:
        cmd_type = parts[0]
        order_num = parts[1]
        return cmd_type, order_num
    return "", ""


#: 받아 주는 명령. 그 밖에는 쓰는 법을 알려 준다.
_ORDER_COMMANDS = ("주문", "일정", "담당")

_USAGE_TEXT = (
    "[안내] 사용 가능한 명령어:\n"
    "- /foms 주문 {번호}\n"
    "- /foms 일정 {번호}\n"
    "- /foms 담당 {번호}"
)

#: 볼 수 없을 때 보내는 글. 주문이 없는지 권한이 없는지 가리지 않는다.
_NO_DATA_TEXT = "요청하신 정보를 조회할 수 없습니다. FOMS 계정 연동과 주문 조회 권한을 확인해주세요."


def _text_result(text: str) -> dict[str, Any]:
    """채널톡이 알아듣는 글 답의 모양."""
    return {"result": {"type": "text", "text": text}}


def _no_data_result() -> dict[str, Any]:
    """보여 줄 수 없을 때의 답. 까닭이 무엇이든 똑같다."""
    return _text_result(_NO_DATA_TEXT)


def _load_readable_order(user: Any, order_num: str) -> Order | None:
    """그 직원이 볼 수 있는 주문이면 준다. 볼 수 없거나, 없거나, 읽지 못했으면 None 이다."""
    if user is None:
        return None
    try:
        db = get_db()
        order = db.query(Order).filter(Order.id == int(order_num), Order.active_filter()).first()
    except Exception as e:  # noqa: BLE001 — 무엇이 잘못됐든 볼 수 없다고만 답하고 까닭은 기록에 남긴다
        logger.error("[QuickAction] readable-order load failed: %s", e)
        return None
    if order is None or not user_can_read_order(user, order):
        return None
    return order


def _format_order_summary(order: Order) -> str:
    """주문 요약 글."""
    status_kr = STATUS_MAP.get(order.status, order.status)
    return (
        f"📦 주문 #{order.id} 요약\n"
        f"- 고객명: {order.customer_name or '-'}\n"
        f"- 연락처: {order.phone or '-'}\n"
        f"- 주소: {order.address or '-'}\n"
        f"- 현재 상태: {status_kr}\n"
        f"- 수주 제품: {order.product or '-'}"
    )


def _format_order_schedule(order: Order) -> str:
    """접수일 · 실측일 · 시공일 글."""
    sd = order.structured_data or {}
    sched = sd.get("schedule", {})
    recv = order.received_date or "-"
    measure = sched.get("measurement", {}).get("date", order.measurement_date or "-")
    const = sched.get("construction", {}).get("date", order.scheduled_date or "-")
    return (
        f"📅 주문 #{order.id} 일정 정보\n"
        f"- 접수일: {recv}\n"
        f"- 실측일: {measure}\n"
        f"- 시공일: {const}"
    )


def _format_order_manager(order: Order) -> str:
    """담당 매니저 · 도면 · 시공 담당자 글."""
    sd = order.structured_data or {}
    shipment = sd.get("shipment", {})
    draw_managers = shipment.get("drawing_managers", [])
    draw_mgr_str = ", ".join(draw_managers) if draw_managers else shipment.get("drawing_manager", "-")
    const_workers = shipment.get("construction_workers", [])
    const_wkr_str = ", ".join(const_workers) if const_workers else "-"
    return (
        f"👤 주문 #{order.id} 담당자 정보\n"
        f"- 담당 매니저: {order_manager_label(sd, order.manager_name) or '-'}\n"
        f"- 도면 담당자: {draw_mgr_str}\n"
        f"- 시공 담당자: {const_wkr_str}"
    )


_COMMAND_FORMATTERS = {
    "주문": _format_order_summary,
    "일정": _format_order_schedule,
    "담당": _format_order_manager,
}


def process_foms_command(text: str, manager_id: str | None = None) -> dict[str, Any]:
    """채널톡의 ``/foms`` 명령에 답한다. 주문은 읽기만 한다.

    Args:
        text: 명령 글(예: ``"주문 1234"``).
        manager_id: 명령을 친 채널톡 매니저의 번호. 없거나 우리 직원과 이어지지 않으면 주문을 보여 주지 않는다.
    """
    cmd_type, order_num = parse_foms_command(text)

    if cmd_type not in _ORDER_COMMANDS or not order_num.isdigit():
        return _text_result(_USAGE_TEXT)

    user = get_user_by_manager_id(manager_id) if manager_id else None
    order = _load_readable_order(user, order_num)
    if order is None:
        return _no_data_result()

    return _text_result(_COMMAND_FORMATTERS[cmd_type](order))
