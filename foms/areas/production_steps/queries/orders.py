"""orders.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

import uuid
from typing import Any, Callable

from flask import jsonify

from foms.areas.production_base.service.order_write_helpers import _current_production_run, _request_hash, _scope_hash
from foms.areas.production_base.service.start_run import mint_current_production_run
from foms.areas.production_steps.schemas.orders import _POLICY_PRODUCTION_ACK
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.assignment import active_assignee_ids
from foms.services.orders.confirm_drawing_gate import production_block_reason
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.order_action_audit import build_order_action_audit
from foms.services.orders.revision import IDEMPOTENCY_REPLAY_WINDOW, READ_RECEIPT_TTL
from foms.web.auth import log_access
from models import Order, OrderMutationReceipt, ProductionRun, User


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
            resulting_versions={},  # Order 불변 — bump 없음.
            read_expires_at=now + READ_RECEIPT_TTL,
            expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
        )
    )
    db.flush()


def _drawing_block_response(db: Any, order: Order, sd: dict[str, Any], predicate: Callable[[Any], Any]):
    """도면 게이트(2a-2)에 막히면 409 DRAWING_STATUS 튜플(생산팀용 문구), 아니면 None.

    ``predicate`` 는 ``confirm_drawing_gate`` 의 판정 함수 — CONFIRM 호환 (b) 는 허용 목록
    (:func:`confirm_exit_block`), 생산 단계 run 시작 (a) 는 수정 진행 중(:func:`revision_in_flight_block`).
    영업 담당 이름은 막힐 때만 조회한다(쿼리 1회).
    """
    block = predicate(sd)
    if block is None:
        return None
    # 정본은 배정 표 — 배정 행이 없는 옛 주문만 structured_data 담당 id 로 물러선다.
    ids = active_assignee_ids(db, int(order.id), "SALES") or get_assignee_ids(order, "SALES_DOMAIN")
    names = [n for (n,) in db.query(User.name).filter(User.id.in_(ids)).limit(20).all()] if ids else []
    return jsonify({
        "success": False, "code": block.code,
        "message": production_block_reason(block, names), "drawing_status": block.drawing_status,
    }), 409


# 회차 열기 · 단계 기록은 첫 카드 맡기(§4-8)와 같이 쓰려고 ``foms/services/production/start_run.py`` 로 옮겼다 — 옛 이름은 남긴다.
_mint_current_production_run = mint_current_production_run


def _reopen_last_production_run(db: Any, order_id: int, sd: dict[str, Any]) -> None:
    """완료 취소용: 마지막으로 닫힌 run 이 COMPLETED 면 다시 current IN_PROGRESS 로 연다.

    닫힌 run 이 없거나(레거시 no-run 주문) 마지막 run 이 SUPERSEDED 면 새 run 을 발급한다
    (:func:`_mint_current_production_run`). current run 이 이미 있으면 no-op(부분 유니크 보호).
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
    _mint_current_production_run(db, order_id, sd)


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
