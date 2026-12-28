"""시공 시작. 새 방문 기록을 열고 앞 방문의 사진 · 서명이 섞이지 않게 칸을 비운다."""

import uuid
from typing import Any, Optional

from foms.areas.construction_work.queries.attempts import current_attempt, receipt_exists
from foms.areas.construction_work.schemas.policy import CONSTRUCTION_STAGES, POLICY_START, START_ROUTE
from foms.areas.construction_work.service import undo as undo_log
from foms.areas.construction_work.service.requests import (
    Reply,
    WorkRequest,
    audit_construction,
    fresh_evidence,
    record_override,
    request_hash,
    scheduled_date,
    scope_hash,
)
from foms.core.clock import now_utc_naive
from foms.core.order_doc import RevisionError, editing, execute_order_mutation
from foms.services.orders.construction_visit import split_production_start_allowed
from models import Order, OrderConstructionAttempt, OrderEvent


def start_construction(db: Any, order: Order, work: WorkRequest) -> Reply:
    """시공을 시작하고 저장한다. 같은 요청이 다시 오면 방문 기록을 또 만들지 않는다."""
    # 나눠 시공하는 주문은 생산 중에도 먼저 나온 제품의 방문을 연다. 이때 주문 단계는 그대로다.
    production_visit = split_production_start_allowed(order)
    punched: list[str] = []
    if not receipt_exists(db, work.user_id, POLICY_START, work.idem_key):
        refusal = _refusal(db, order, work, production_visit, punched)
        if refusal is not None:
            return refusal

    started: dict[str, str] = {}

    def mutate(sess: Any, orders: list[Order]) -> dict[int, list[str]]:
        started["attempt_id"] = _open_attempt(sess, orders[0], work, production_visit)
        return {orders[0].id: []}

    try:
        execute_order_mutation(
            db, actor_user_id=work.user_id, policy_id=POLICY_START, order_ids=[order.id],
            scope_hash=scope_hash("CONSTRUCTION_START", order.id), request_hash=request_hash(work.body),
            mutation=mutate, idempotency_key=work.idem_key)
    except RevisionError as exc:
        db.rollback()
        return {"success": False, "error": str(exc), "code": exc.error_code}, exc.status_code

    audit_construction(order, "CONSTRUCTION_STARTED", work.user_id)
    record_override(db, order, work, punched, route=START_ROUTE, axis="CONSTRUCTION")
    db.commit()
    return {"success": True, "message": "시공이 시작되었습니다.", "attempt_id": started.get("attempt_id")}, 200


def _refusal(db: Any, order: Order, work: WorkRequest, production_visit: bool, punched: list[str]) -> Optional[Reply]:
    """지금 시작할 수 없으면 거절하는 답. 관리자가 건너뛴 검사는 `punched` 에 적는다."""
    if order.erp_stage_code not in CONSTRUCTION_STAGES and not production_visit:
        if work.override is None:
            return {"success": False, "code": "INVALID_STAGE",
                    "message": "시공 대기 상태에서만 시공을 시작할 수 있습니다."}, 409
        punched.append("INVALID_STAGE")
    # 열린 방문이 둘이 되면 기록이 어긋나므로 관리자도 건너뛰지 못한다.
    if current_attempt(db, order.id) is not None:
        return {"success": False, "code": "ALREADY_STARTED",
                "message": "이미 진행 중인 시공 attempt 가 있습니다."}, 409
    return None


def _open_attempt(sess: Any, order: Order, work: WorkRequest, production_visit: bool) -> str:
    """잠근 주문에 새 방문을 열고 그 id 를 돌려준다. 취소할 때 쓸 앞 값도 적어 둔다."""
    before = undo_log.capture(sess, order)
    now = now_utc_naive()
    user = work.user
    with editing(order) as doc:
        construction = doc.get("construction")
        if not isinstance(construction, dict):
            construction = doc["construction"] = {}
        construction["evidence"] = undo_log.start_evidence(construction, fresh_evidence())
        workflow = doc.get("workflow") or {}
        history = workflow.get("history") or []
        history.append({"stage": "PRODUCTION" if production_visit else "CONSTRUCTION", "updated_at": now.isoformat(),
                        "updated_by": user.name if user else "Unknown", "note": "시공 시작"})
        workflow["history"] = history
        doc["workflow"] = workflow

    attempt = OrderConstructionAttempt(
        id=str(uuid.uuid4()), order_id=order.id, status="IN_PROGRESS", is_current=True, evidence=fresh_evidence(),
        started_at=now, started_by=user.name if user else None, scheduled_date=scheduled_date(doc))
    sess.add(attempt)
    sess.add(OrderEvent(
        order_id=order.id, event_type="CONSTRUCTION_STARTED", created_by_user_id=work.user_id,
        payload={"attempt_id": attempt.id, "domain": "CONSTRUCTION_DOMAIN", "action": "CONSTRUCTION_STARTED"}))
    undo_log.record(sess, order, before, action=undo_log.START, user_id=work.user_id, attempt_id=attempt.id)
    return attempt.id
