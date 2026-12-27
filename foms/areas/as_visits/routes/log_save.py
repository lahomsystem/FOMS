"""기록 · 비용 주소가 함께 쓰는 저장과 답."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import Response, jsonify
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import _as_error_response, _run_sd_mutation
from foms.areas.as_visits.routes.pieces import _render_as_log_entry
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from models import Order

Answer = Tuple[Response, int]


def refuse(message: str, status: int = 400) -> Answer:
    """저장하지 않고 까닭만 알리는 답."""
    return jsonify({"success": False, "message": message}), status


def log_entries(order: Order) -> List[Any]:
    """주문에 적힌 AS 기록. 잠그기 전에 읽은 값이다."""
    return ((order.structured_data or {}).get("shipment") or {}).get("as_log") or []


def save_document(
    db: Session, order_id: int, *, user_id: Any, policy_id: str, command_id: str,
    body: Dict[str, Any], apply: Callable[[Dict[str, Any], Order], None],
) -> Optional[Answer]:
    """주문을 잠그고 문서를 고친다. 저장을 확정하는 일은 부른 쪽이 한다.

    Args:
        db: 요청 세션.
        order_id: 대상 주문 PK.
        user_id: 저장하는 직원 번호.
        policy_id: 요청 기록에 남길 정책 이름.
        command_id: 같은 요청인지 가릴 때 쓰는 이름.
        body: 요청 본문.
        apply: 잠긴 문서 사본을 고치는 함수.

    Returns:
        실패하면 되돌린 뒤의 오류 답, 잘 되면 None.
    """
    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=policy_id,
            command_id=command_id, apply=apply, body=body,
        )
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        return _as_error_response(db, exc)
    return None


def finish_entry(
    db: Session, order: Order, saved: Dict[str, Any], *, action: str, user_id: Any, reason: str,
    extra: Dict[str, Any], note: Optional[str] = None, shipment: bool = False,
) -> Response:
    """감사 글을 남기고 저장을 확정한 뒤, 적은 줄과 그 줄의 HTML 을 답한다.

    HTML 은 확정하기 전에 그린다. 템플릿 오류가 "저장은 됐는데 500" 이 되면 화면이 다시 보내
    같은 기록이 두 번 남는다.

    Args:
        db: 요청 세션.
        order: 대상 주문.
        saved: 저장하며 담아 둔 값. ``entry`` 는 적은 줄이고 나머지 칸은 답에 그대로 싣는다.
        action: 감사 글의 행위 이름.
        user_id: 저장한 직원 번호.
        reason: 캐시를 비우는 까닭으로 남길 주소 이름.
        extra: 감사 글에 함께 남길 값.
        note: 감사 글에 덧붙일 말.
        shipment: 출고 화면 캐시도 비울지.
    """
    _audit_as(order, action, user_id, note=note, extra=extra)
    html = _render_as_log_entry(saved["entry"])
    db.commit()
    _invalidate_shipment_asrec_caches(reason, record_only=True, shipment=shipment)
    return jsonify({"success": True, "entry": saved["entry"], "html": html, **saved})
