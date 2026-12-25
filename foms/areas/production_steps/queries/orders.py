"""제작 단계 주소가 함께 쓰는 주문 · 제작 회차 읽기와 기록 남기기."""

import uuid
from typing import Any, Callable

from foms.areas.production_base.service.order_write_helpers import (
    _current_production_run,
    _request_hash,
    _scope_hash,
)
from foms.areas.production_base.service.start_run import mint_current_production_run
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_ACK
from foms.core.auth import log_access
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.assignment import active_assignee_ids
from foms.services.orders.confirm_drawing_gate import production_block_reason
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.revision import IDEMPOTENCY_REPLAY_WINDOW, READ_RECEIPT_TTL
from models import Order, OrderMutationReceipt, ProductionRun, User


def find_live_order(db: Any, order_id: int) -> Order | None:
    """지워지지 않은 주문. 없거나 지워졌으면 None."""
    order = db.get(Order, order_id)
    if not order or order.status == "DELETED" or order.deleted_at is not None:
        return None
    return order


def _record_immutable_ack_receipt(
    db: Any, actor_user_id: Any, order_id: int, idem_key: str,
    body: dict[str, Any], response_body: dict[str, Any],
) -> None:
    """Order 불변 ack 의 idempotency receipt 1건을 기록한다(mutation_version bump 없음).

    execute_order_mutation 은 version 을 무조건 bump 하므로 ack(Order 불변)에는 쓸 수 없다.
    대신 REV-00 receipt 만 receipt-only 경로로 남겨 same-token 재요청을 replay(event 0)로
    수렴시킨다. resulting_versions 는 빈 dict(변경 order 없음)로 둔다.

    (actor, PRODUCTION_CHANGE_ACK, key) unique 제약이 same-token 동시 요청을 막는다 — 두
    번째 insert 는 flush 에서 IntegrityError 를 던져 호출부가 rollback→replay 하게 한다.

    :param db: business 트랜잭션 세션(호출부가 commit 소유).
    :param actor_user_id: 요청 actor(receipt 소유자·idempotency scope).
    :param order_id: 대상 주문 id(scope_hash 구성).
    :param idem_key: idempotency key(≤64자, None 아님 — 호출부가 존재 확인 후 전달).
    :param body: 요청 payload(request_hash 계산).
    :param response_body: replay 시 돌려줄 저장 응답 body.
    """
    now = now_utc_naive()
    db.add(
        OrderMutationReceipt(
            read_receipt_id=str(uuid.uuid4()),
            actor_user_id=actor_user_id,
            policy_id=_POLICY_PRODUCTION_ACK,
            idempotency_key=idem_key,
            scope_hash=_scope_hash("PRODUCTION_CHANGE_ACK", order_id),
            request_hash=_request_hash(body),
            response_status=200,
            response_body=response_body,
            resulting_versions={},
            read_expires_at=now + READ_RECEIPT_TTL,
            expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
        )
    )
    db.flush()


def _drawing_block_response(db: Any, order: Order, sd: dict[str, Any], predicate: Callable[[Any], Any]):
    """도면 때문에 막히면 409 답, 아니면 None. ``predicate`` 는 ``confirm_drawing_gate`` 의 판정 함수다.

    영업 담당 이름은 막혔을 때만 찾는다.
    """
    block = predicate(sd)
    if block is None:
        return None
    # 배정 표에 줄이 없는 옛 주문만 주문 문서에 적힌 담당을 쓴다.
    ids = active_assignee_ids(db, int(order.id), "SALES") or get_assignee_ids(order, "SALES_DOMAIN")
    names = [n for (n,) in db.query(User.name).filter(User.id.in_(ids)).limit(20).all()] if ids else []
    return {
        "success": False, "code": block.code,
        "message": production_block_reason(block, names), "drawing_status": block.drawing_status,
    }, 409


def _reopen_last_production_run(db: Any, order_id: int, sd: dict[str, Any]) -> None:
    """완료를 취소할 때 마지막에 완료로 닫은 회차를 다시 연다.

    그런 회차가 없으면 새로 만든다. 열린 회차가 이미 있으면 아무것도 하지 않는다(한 주문에 하나만 열 수 있다).
    """
    if _current_production_run(db, order_id) is not None:
        return
    last = (
        db.query(ProductionRun)
        .filter(ProductionRun.order_id == order_id, ProductionRun.is_current.is_(False))
        .order_by(ProductionRun.created_at.desc())
        .first()
    )
    if last is not None and last.status == "COMPLETED":
        last.status = "IN_PROGRESS"
        last.is_current = True
        return
    mint_current_production_run(db, order_id, sd)


def _audit_production(
    order: Order,
    action: str,
    user_id: Any,
    note: str | None = None,
    extra: dict[str, Any] | None = None,
) -> None:
    """생산 행위 1건을 구조화 감사로 남긴다(내용은 :func:`build_order_action_audit`)."""
    message, actor, fields = build_order_action_audit(order, action, user_id, note=note, extra=extra)
    log_access(message, actor, **fields)
