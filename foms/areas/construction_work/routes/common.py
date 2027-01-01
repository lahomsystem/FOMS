"""시공 처리 주소들이 함께 쓰는 토막. 주문 찾기 · 요청 읽기 · 관리자 넘기기 확인 · 답 만들기."""

from collections.abc import Callable
from typing import Any, Optional

from flask import Response, jsonify, request, session

from foms.areas.construction_work.service.requests import Reply, WorkRequest, idempotency_key, is_gone
from foms.core.auth import get_user_by_id
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception
from foms.services.orders.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    resolve_admin_override,
)
from models import Order

Answer = Response | tuple[Response, int]


def answer(reply: Reply) -> Answer:
    """service 가 돌려준 (JSON, 상태 코드)를 답으로 만든다."""
    body, status = reply
    return jsonify(body), status


def read_order(db: Any, order_id: int) -> Optional[Order]:
    """주문을 잠그지 않고 읽는다."""
    return db.get(Order, order_id)


def with_order(order_id: int, step: Callable[[Any, Order], Answer], *, failed: str, log_as: str,
               find: Callable[[Any, int], Optional[Order]] = read_order,
               missing: str = "Order not found", key: str = "message") -> Answer:
    """살아 있는 주문을 찾아 `step` 에 넘긴다. 없으면 404, 오류가 나면 되돌리고 500 이다.

    Args:
        failed: 오류가 났을 때 화면에 보일 글. 까닭은 화면에 내보내지 않고 기록에만 남긴다.
        log_as: 오류를 기록에 남길 때 붙이는 이름.
        find: 주문을 읽는 함수. 잠그고 읽어야 하면 `lock_order_row` 를 넘긴다.
        missing: 주문이 없을 때의 글.
        key: 404 와 500 의 글을 담는 JSON 열쇠. 주소마다 `message` 나 `error` 로 다르다.
    """
    db = get_db()
    try:
        order = find(db, order_id)
        if is_gone(order):
            return jsonify({"success": False, key: missing}), 404
        return step(db, order)
    except Exception:  # noqa: BLE001 — 어떤 오류든 저장을 되돌리고 화면에 JSON 으로 알린다
        db.rollback()
        log_handled_exception(log_as)
        return jsonify({"success": False, key: failed}), 500


def read_idempotency_key(body: dict[str, Any]) -> Optional[str]:
    """이 요청의 되풀이 열쇠. `Idempotency-Key` 헤더가 본문보다 먼저다."""
    return idempotency_key(request.headers.get("Idempotency-Key"), body)


def read_work(body: dict[str, Any]) -> WorkRequest:
    """요청 본문과 로그인한 사람을 한 묶음으로 읽는다."""
    idem_key = read_idempotency_key(body)
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    return WorkRequest(body, user_id, user, resolve_admin_override(user, body), idem_key)


def refuse_override(db: Any, order: Order, work: WorkRequest, route: str) -> Optional[Answer]:
    """관리자 넘기기를 잘못 쓴 요청이면 기록을 남기고 거절한다. 괜찮으면 None.

    단계나 사진을 보기 전에 부른다. 그래야 관리자가 아닌 사람이 자기가 막힌 까닭을 바로 안다.
    """
    refusal = admin_override_error(work.user, work.body)
    if refusal is not None:
        code = refusal[0].get_json().get("code")
        log_admin_override_denied(db, order_id=order.id, gate=code, route=route, user=work.user)
    return refusal
