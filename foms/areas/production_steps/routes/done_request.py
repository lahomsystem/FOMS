"""AS · 날짜 · 공장 완료 주소가 함께 쓰는 권한 확인과 답하는 차례."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import g, request

from foms.areas.production_base.service.write_access import (
    PRODUCTION_WRITE_DENIED_MESSAGE,
    can_write_production,
)
from foms.areas.production_steps.queries.orders import _audit_production
from foms.areas.production_steps.routes.answers import refused_with_code
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from models import Order


def production_writer_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """관리자와 생산팀만 지나는 데코레이터. 거절한 까닭을 ``data.code`` 로 알린다."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = getattr(g, "current_user", None)  # 쓰지 않는 계정과 끊긴 로그인은 여기 오기 전에 비워진다
        if user is None:
            return refused_with_code(401, "AUTH_REQUIRED", "다시 로그인해 주세요.")
        if not can_write_production(user):
            return refused_with_code(403, "FORBIDDEN", PRODUCTION_WRITE_DENIED_MESSAGE)
        return view(*args, **kwargs)

    return wrapped


def forget_production_screens(order: Order) -> None:
    """생산 화면이 이 주문을 새로 읽게 한다. 커밋한 뒤에 불러야 옛 값이 다시 담기지 않는다."""
    invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_PRODUCTION,))


def answer_done_request(order_id: int, read: Callable[[dict[str, Any]], dict[str, Any]],
                        finish: Callable[..., Any]) -> tuple[Any, int]:
    """주문의 한 부분을 완료하거나 완료 취소한다. 저장은 ``finish`` 가 한다.

    Args:
        order_id: 바꿀 주문.
        read: 요청 본문에서 ``finish`` 에 넘길 값을 꺼낸다. 값이 틀리면 거절 글을 담은 ``ValueError`` 를 던진다.
        finish: 할 일. 답 본문이나 (답 본문, 상태 번호)를 준다.
    """
    body = request.get_json(silent=True) or {}
    try:
        picked = read(body)
    except ValueError as exc:
        return refused_with_code(400, "BAD_REQUEST", str(exc))
    db = get_db()
    result = finish(db, order_id, g.current_user, body, _body_first_key(body), audit=_audit_production, **picked)
    payload, status = result if isinstance(result, tuple) else (result, 200)
    if status == 200:
        order = db.get(Order, order_id)
        if order is not None:
            forget_production_screens(order)
    return payload, status


def _body_first_key(body: dict[str, Any]) -> str | None:
    """같은 요청이 다시 왔는지 가리는 키. 다른 주소와 달리 헤더보다 본문을 먼저 본다."""
    key = str(body.get("idempotency_key") or "").strip() or (request.headers.get("Idempotency-Key") or "").strip()
    return key[:64] or None
