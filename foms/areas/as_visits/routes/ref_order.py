"""일정 연결과 영업 택배가 기준으로 삼을 주문을 찾는다."""

from __future__ import annotations

from typing import NamedTuple, Optional, Tuple

from flask import Response, g, jsonify
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import _load_active_order
from foms.services.orders.structured_put_guards import can_read_ref_order
from models import Order

Answer = Tuple[Response, int]


class RefWords(NamedTuple):
    """기준 주문으로 쓸 수 없을 때 알리는 말."""

    no_id: str
    itself: str
    missing: str


def find_ref_order(
    db: Session, raw_ref_id: object, *, as_order_id: int, words: RefWords,
) -> Tuple[Optional[Order], Optional[Answer]]:
    """기준 주문을 찾는다. 읽을 수 없는 주문은 없는 주문과 똑같이 답해 날짜 · 담당자 · 존재가 새지 않는다.

    Args:
        db: 요청 세션.
        raw_ref_id: 요청이나 이미 적힌 연결에서 온 주문 번호.
        as_order_id: 요청을 받은 AS 주문 번호. 자기 자신은 기준이 될 수 없다.
        words: 거절할 때 쓰는 말.

    Returns:
        ``(주문, None)`` 또는 ``(None, (응답, 상태코드))``.
    """
    try:
        ref_id = int(raw_ref_id)  # type: ignore[call-overload]
    except (TypeError, ValueError):
        return None, (jsonify({"success": False, "message": words.no_id}), 400)
    if ref_id == as_order_id:
        return None, (jsonify({"success": False, "message": words.itself}), 400)
    ref, err = _load_active_order(db, ref_id)
    if err or not can_read_ref_order(db, getattr(g, "current_user", None), ref_id):
        return None, (jsonify({"success": False, "message": words.missing}), 404)
    return ref, None
