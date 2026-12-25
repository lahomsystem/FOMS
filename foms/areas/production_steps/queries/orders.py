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
from foms.core.clock import now_utc_naive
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
    """확인했다는 요청을 받았다는 기록만 남긴다. 주문의 버전은 올리지 않는다.

    `execute_order_mutation` 은 버전을 늘 올려서, 주문을 바꾸지 않는 확인에는 쓸 수 없다.
    같은 키로 다시 온 요청은 이 기록을 보고 처음 답을 그대로 돌려준다.
    바뀐 주문이 없으니 `resulting_versions` 는 빈 사전이다.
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
