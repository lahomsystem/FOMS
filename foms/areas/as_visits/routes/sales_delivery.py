"""영업 택배 주소."""

import logging
from typing import Any, Dict, Optional, Tuple

from flask import jsonify, request, session
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import _as_error_response, _load_active_order, _run_sd_mutation
from foms.areas.as_visits.routes.sales_delivery_plan import (
    _SALES_DELIVERY_ACTION_LABELS,
    DeliveryPlan,
    _plan_sales_delivery,
)
from foms.areas.as_visits.schemas.policies import POLICY_AS_SALES_DELIVERY
from foms.areas.as_visits.service.sales_delivery import _apply_sales_delivery
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_permissions import erp_edit_required
from foms.services.orders import sales_delivery_link as sdl
from models import Order

logger = logging.getLogger("foms.api.cs.as_orders")


def _sales_delivery_payload(sd: Optional[dict], ref_current_date: Optional[str]) -> Dict[str, Any]:
    """성공 응답 조립 — 링크·드리프트·표시 상태·전달 수단(읽기 SSOT 는 순수 서비스).

    Args:
        sd: 커밋 대상 structured_data. ref_current_date: 기준 주문의 현재 실측일(Ds).

    Returns:
        ``{'success', 'link', 'drift', 'display_state', 'method'}``.
    """
    return {
        "success": True,
        "link": sdl.read_link(sd),
        "drift": sdl.evaluate_drift(sd, ref_current_date),
        "display_state": sdl.derive_display_state(sd),
        "method": sdl.read_method(sd),
    }


def _sales_delivery_text(value: object, limit: int = 60) -> Optional[str]:
    """택배사/송장번호 같은 짧은 자유 입력을 정리한다(공백 제거 + 길이 상한).

    Args:
        value: 요청 body 값. limit: 최대 길이.

    Returns:
        정리된 문자열, 비었으면 None.
    """
    text = str(value or "").strip()
    return text[:limit] if text else None


def _changes_nothing(plan: DeliveryPlan) -> bool:
    """이미 푼 배정을 또 풀거나 같은 담당을 또 고른 요청인지.

    이런 요청은 저장하지 않는다. 바뀐 것이 없는데 주문 번호가 오르고 기록이 쌓이기 때문이다.
    """
    if plan.action == "unassign":
        return plan.existing is None
    return plan.action == "set_manager" and plan.existing.get("ref_manager") == plan.ref_manager


def _save_delivery(
    db: Session, order_id: int, plan: DeliveryPlan, data: Dict[str, Any], user_id: Any,
) -> Tuple[Dict[str, Any], Any]:
    """주문을 잠그고 계획대로 고친다. 저장을 확정하는 일은 부른 쪽이 한다.

    Args:
        db: 요청 세션.
        order_id: 대상 전달 건 주문 PK.
        plan: 검증을 마친 요청.
        data: 요청 body.
        user_id: 저장하는 직원 번호.

    Returns:
        ``({'sd': 고친 주문 문서}, None)`` 또는 되돌린 뒤의 ``({}, (응답, 상태코드))``.
    """
    user = get_user_by_id(user_id)
    captured: Dict[str, Any] = {}

    def _apply(sd: Dict[str, Any], _order: Order) -> None:
        """잠긴 sd 에 액션을 적용하고 응답 조립용 사본을 붙든다."""
        captured["sd"] = sd
        _apply_sales_delivery(
            sd, action=plan.action, ref_order_id=plan.ref_order_id, ref_date=plan.ref_date,
            ref_manager=plan.ref_manager, ref_current_date=plan.ref_current_date,
            user_id=user_id, user_name=(user.name if user else ""),
            carrier=_sales_delivery_text(data.get("carrier")),
            tracking_no=_sales_delivery_text(data.get("tracking_no")))

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id,
            policy_id=POLICY_AS_SALES_DELIVERY, command_id="AS_SALES_DELIVERY", body=data,
            apply=_apply,
        )
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        # 409(낙관적 경쟁·무결성)까지 포함해 남긴다 — 배정 실패는 화면에 조용히 묻히면
        # "눌렀는데 안 됐다" 로만 보고되어 재현 근거가 사라진다.
        logger.warning("[AS-SD] sales-delivery mutation failed (order=%s, action=%s)",
                       order_id, plan.action, exc_info=True)
        return {}, _as_error_response(db, exc)
    return captured, None


@login_required
@erp_edit_required
def api_as_sales_delivery(order_id: int):
    """AS 영업 전달 배정 쓰기. body ``{action, ref_order_id?, carrier?, tracking_no?, manager_name?}``.

    실측일(D0)·담당자는 서버가 기준 실측 주문에서 다시 읽는다 — 클라이언트가 보낸
    값은 참고도 하지 않는다. 화면을 열어 둔 사이 바뀌었을 수 있다.

    Args:
        order_id: 대상 전달 건 주문 PK.

    Returns:
        200 ``{'success', 'link', 'drift', 'display_state', 'method'}`` /
        400 잘못된 action·ref 없음·자기참조·실측일 없음·프리랜서 실측 일정·고를 수 없는 담당 / 404 기준 주문 없음·삭제됨 /
        409 링크 없음·무결성.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    plan, plan_err = _plan_sales_delivery(db, order, data)
    if plan_err:
        return plan_err
    if _changes_nothing(plan):
        return jsonify(_sales_delivery_payload(order.structured_data, plan.ref_current_date))
    user_id = session.get("user_id")
    saved, save_err = _save_delivery(db, order_id, plan, data, user_id)
    if save_err:
        return save_err
    _audit_as(order, "AS_SALES_DELIVERY_CHANGED", user_id,
              note=_SALES_DELIVERY_ACTION_LABELS[plan.action],
              extra={"delivery_action": plan.action, "ref_order_id": plan.ref_order_id, "ref_date": plan.ref_date})
    payload = _sales_delivery_payload(saved["sd"], plan.ref_current_date)  # commit 앞 조립
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_sales_delivery", record_only=True, shipment=True)
    return jsonify(payload)
