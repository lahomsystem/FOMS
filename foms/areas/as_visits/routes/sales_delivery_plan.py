"""영업 택배로 보낼 주문을 찾고 어떻게 적을지 정한다."""

from typing import Any, Dict, NamedTuple, Optional, Tuple

from flask import jsonify
from sqlalchemy.orm import Session

from foms.areas.as_visits.queries.measurement_ref import (
    _current_measurement_date,
    _ref_measurement_date,
    _ref_measurement_manager,
)
from foms.areas.as_visits.routes.ref_order import Answer, RefWords, find_ref_order
from foms.services.orders import sales_delivery_link as sdl
from foms.services.orders.sales_delivery_staff import is_freelancer_name, resolve_assignable_manager
from models import Order

# --------------------------------------------------------------------------- #
# AS 영업 전달 배정(sales_delivery) — 배정 / 재배정 / 확인 / 해제 / 전달 / 택배
# --------------------------------------------------------------------------- #
# 스키마·상태 판정은 순수 서비스(foms/services/orders/sales_delivery_link.py)가 SSOT 고,
# 여기서는 요청을 검증하고 기준 실측 주문을 다시 읽는다.
# `schedule.as_visit.schedule_link`(일정 연결)과 **다른 축**이다 — 서로 건드리지 않는다.
_SALES_DELIVERY_ACTIONS = (
    "assign", "reassign", "ack", "unassign", "deliver", "undeliver", "parcel", "parcel_cancel",
    "set_manager",
)

_SALES_DELIVERY_ACTION_LABELS = {
    "assign": "배정", "reassign": "재배정", "ack": "일정변경 확인", "unassign": "배정 해제",
    "deliver": "전달 완료", "undeliver": "전달 완료 취소",
    "parcel": "택배 전환", "parcel_cancel": "택배 전환 취소",
    "set_manager": "전달 담당 변경",
}

# 링크가 있어야만 성립하는 액션(없으면 409).
_SALES_DELIVERY_LINK_REQUIRED = ("reassign", "ack", "deliver", "undeliver", "set_manager")


_REF_WORDS = RefWords(
    no_id="기준 실측 주문 id가 필요합니다.",
    itself="자기 자신에게 전달을 배정할 수 없습니다.",
    missing="기준 실측 주문을 찾을 수 없습니다.",
)


class DeliveryPlan(NamedTuple):
    """검증을 마친 요청. 잠그고 저장할 때 이 값을 그대로 쓴다."""

    action: str
    ref_order_id: Optional[int]
    ref_date: Optional[str]
    ref_manager: Optional[str]
    ref_current_date: Optional[str]
    existing: Optional[Dict[str, Any]]


def _resolve_sales_delivery_ref(
    db: Session, raw_ref_id: object, *, as_order_id: int,
) -> Tuple[Optional[Tuple[int, str, Optional[str]]], Optional[Answer]]:
    """기준 실측 주문을 검증·로드하고 실측일·담당자를 서버 기준으로 확정한다.

    클라이언트가 보낸 ``ref_date``/``ref_manager`` 는 채택하지 않는다 — 모달을 열어둔
    사이 실측일이 바뀌었을 수 있어 링크의 D0 가 처음부터 틀어진다.

    Args:
        db: 요청 세션. raw_ref_id: 기준 주문 id 원본. as_order_id: 요청 대상 주문 id.

    Returns:
        ``((ref_order_id, ref_date, ref_manager), None)`` 또는 ``(None, (응답, 상태코드))``.
    """
    ref, err = find_ref_order(db, raw_ref_id, as_order_id=as_order_id, words=_REF_WORDS)
    if err:
        return None, err
    ref_date = _ref_measurement_date(ref)
    if not ref_date:
        return None, (
            jsonify({"success": False, "message": "기준 주문에 실측일이 없어 배정할 수 없습니다."}),
            400)
    ref_manager = _ref_measurement_manager(ref)
    if is_freelancer_name(db, ref_manager):
        return None, (
            jsonify({"success": False, "message": "프리랜서 실측 일정에는 태울 수 없습니다."}), 400)
    return (ref.id, ref_date, ref_manager), None


def _plan_sales_delivery(
    db: Session, order: Order, data: Dict[str, Any],
) -> Tuple[Optional[DeliveryPlan], Optional[Answer]]:
    """요청을 검증해 실행 계획을 확정한다(쓰기 전 단계 — 잠금 없이 판단 가능한 것만).

    Args:
        db: 요청 세션. order: 대상 전달 건 주문. data: 요청 body.

    Returns:
        ``(계획, None)`` 또는 ``(None, (응답, 상태코드))``.
    """
    action = str(data.get("action") or "").strip()
    if action not in _SALES_DELIVERY_ACTIONS:
        return None, (jsonify({"success": False, "message": "지원하지 않는 action 입니다."}), 400)
    existing = sdl.read_link(order.structured_data or {})
    if action in _SALES_DELIVERY_LINK_REQUIRED and existing is None:
        return None, (jsonify({"success": False, "message": "배정된 실측 일정이 없습니다."}), 409)
    if action in ("assign", "reassign"):
        raw_ref = data.get("ref_order_id")
        if raw_ref is None and existing is not None:
            raw_ref = existing.get("ref_order_id")
        resolved, err = _resolve_sales_delivery_ref(db, raw_ref, as_order_id=order.id)
        if err:
            return None, err
        ref_id, ref_date, ref_manager = resolved
        return DeliveryPlan(action, ref_id, ref_date, ref_manager, ref_date, existing), None
    ref_current = (
        _current_measurement_date(db, existing.get("ref_order_id")) if existing else None)
    if action == "set_manager":
        if existing.get("status") == sdl.STATUS_DELIVERED:
            return None, (
                jsonify({"success": False, "message": "이미 전달을 마친 건은 담당을 바꿀 수 없습니다."}), 409)
        picked = resolve_assignable_manager(db, data.get("manager_name"))
        if picked is None:
            return None, (jsonify({"success": False, "message": "고를 수 없는 담당입니다."}), 400)
        return DeliveryPlan(action, None, None, picked, ref_current, existing), None
    return DeliveryPlan(action, None, None, None, ref_current, existing), None
