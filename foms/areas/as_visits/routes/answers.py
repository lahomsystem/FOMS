"""AS 저장 주소가 함께 쓰는 것(주문 찾기 · 오류 답 · 요청 열쇠 · 주문 문서 고치기)."""

import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import Response, jsonify, request
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.as_visits.schemas.policies import POLICY_AS_LOG_APPEND
from foms.areas.as_visits.service.content import (
    load_order_structured_data_for_update as _load_order_structured_data_for_update,
)
from foms.areas.as_visits.service.receipts import hash_request, hash_scope
from foms.areas.as_visits.service.upload_anchor import (
    append_as_upload_park,
    lock_as_upload_anchor,
    peek_as_upload_anchor,
)
from foms.core.own_words import own_words
from foms.platform.db_lock_timeout import SAVE_FAILED_MESSAGE
from foms.services.erp_sync_columns import sync_erp_flat_columns
from foms.services.orders.revision import RevisionError, execute_order_mutation
from models import Order

logger = logging.getLogger("foms.api.cs.as_orders")

Answer = Tuple[Response, int]


def read_idempotency_key(body: dict[str, Any]) -> Optional[str]:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def load_active_order(db, order_id):
    """활성 주문을 로드하고, 없거나 삭제됐으면 404 JSON 튜플을 돌려준다."""
    order = db.get(Order, order_id)
    if not order or order.status == "DELETED" or order.deleted_at is not None:
        return None, (jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404)
    return order, None


def why_failed(db, exc: Exception, otherwise: str = SAVE_FAILED_MESSAGE) -> Tuple[str, int]:
    """되돌린 뒤 (화면에 보일 글, 상태 번호)를 정한다. 규칙에 어긋난 것은 409, 그 밖은 500 이다.

    컴퓨터가 만든 글은 화면에 내보내지 않는다. 화면에는 ``otherwise`` 를 보이고 까닭은 기록에만 남긴다.
    """
    db.rollback()
    refused = isinstance(exc, (ValueError, RevisionError))
    message = own_words(exc, otherwise)
    if not refused or message == otherwise:
        logger.error("AS command failed", exc_info=True)
    return message, 409 if refused else 500


def as_error_response(db, exc: Exception):
    """AS 를 저장하다 실패했을 때의 답(:func:`why_failed`)."""
    return _refusal(*why_failed(db, exc))


def _refusal(message: str, status: int) -> Answer:
    return jsonify({"success": False, "message": message}), status


def run_command(
    db: Session, work: Callable[[], Any], *,
    answer: Callable[[str, int], Answer] = _refusal, otherwise: str = SAVE_FAILED_MESSAGE,
) -> Optional[Answer]:
    """AS 명령을 돌린다. 막히면 되돌리고, 규칙에 어긋난 것은 409 로, 그 밖의 오류는 기록한 뒤 500 으로 답한다.

    Args:
        db: 요청 세션.
        work: 저장하는 일. 저장을 확정하는 일은 부른 쪽이 한다.
        answer: 까닭과 상태 코드로 오류 답을 만드는 함수.
        otherwise: 까닭을 그대로 보일 수 없을 때 화면에 보일 글.

    Returns:
        막혔으면 오류 답, 잘 되면 None.
    """
    try:
        work()
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        return answer(*why_failed(db, exc, otherwise))
    return None


def run_sd_mutation(
    db: Session, *, order_id: int, actor_user_id: int, policy_id: str, command_id: str,
    apply: Callable[[Dict[str, Any], Order], None], body: Dict[str, Any],
) -> None:
    """AS cycle 전이가 아닌 sd 기록(as_log·as_billing)을 원자 mutation 으로 감싼다.

    상태축을 바꾸지 않으므로 transition·``OrderEvent``·legacy status 재계산은 하지 않고,
    row lock(lost update 차단)·version bump·idempotency receipt 만 얻는다. ``apply(sd, order)``
    는 잠긴 row 아래에서 무손실 로드한 sd 사본을 mutate 한다(commit 은 호출자 소유).

    Args:
        db: 요청 세션. order_id: 대상 주문. actor_user_id: actor.
        policy_id: receipt 정책 식별자. command_id: scope hash 구성 문자열.
        apply: 잠긴 sd 를 mutate 하는 콜러블. body: 요청 payload(hash·idempotency).

    Returns:
        None. 계약 위반은 ValueError/RevisionError 로 전파된다(호출부가 409 매핑).
    """
    def _mutate(sess: Session, orders: List[Order]) -> Dict[int, List[str]]:
        order = orders[0]
        sd = _load_order_structured_data_for_update(order)
        apply(sd, order)
        order.structured_data = sd
        flag_modified(order, "structured_data")
        sync_erp_flat_columns(order, sd)
        sess.flush()
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    execute_order_mutation(
        db, actor_user_id=actor_user_id, policy_id=policy_id, order_ids=[order_id],
        scope_hash=hash_scope(command_id, order_id), request_hash=hash_request(body),
        mutation=_mutate, idempotency_key=read_idempotency_key(body),
    )


def ensure_as_upload_anchor_on_order(db: Session, order: Order, user) -> str:
    """현재 회차 접수/주차 id 를 돌려준다. 없으면 주차 메모를 만든다.

    업로드 경로가 빈 as_log_id 를 보낼 때와 ``POST .../as/upload-anchor`` 가 공유한다.
    주차 append 는 :func:`run_sd_mutation` 으로만 한다(직접 flag_modified 금지).

    Args:
        db: 요청 세션.
        order: 대상 주문(호출 후 refresh 될 수 있음).
        user: 업로드 직원.

    Returns:
        결합할 as_log 항목 id.

    Raises:
        ValueError: 앵커를 만들거나 읽지 못함.
    """
    lock_as_upload_anchor(db, order.id)
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    existing = peek_as_upload_anchor(sd)
    if existing:
        return existing

    captured: dict[str, str] = {}
    actor_id = int(getattr(user, "id", 0) or 0)

    def _apply(locked_sd: Dict[str, Any], _locked: Order) -> None:
        lock_as_upload_anchor(db, order.id)
        found = peek_as_upload_anchor(locked_sd)
        captured["id"] = found or append_as_upload_park(locked_sd, user)

    run_sd_mutation(
        db,
        order_id=order.id,
        actor_user_id=actor_id,
        policy_id=POLICY_AS_LOG_APPEND,
        command_id="AS_UPLOAD_ANCHOR",
        apply=_apply,
        body={"op": "as-upload-anchor", "order_id": order.id},
    )
    db.refresh(order)
    result = captured.get("id") or peek_as_upload_anchor(
        order.structured_data if isinstance(order.structured_data, dict) else {}
    )
    if not result:
        raise ValueError("AS 첨부 위치를 만들지 못했습니다.")
    return result
