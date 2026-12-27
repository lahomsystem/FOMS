"""제품 하나의 시공 끝 표시를 되돌린다."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
from typing import Any, Callable, List, Mapping, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.construction_visit import names_for_uids
from foms.areas.order_rules.service.item_construction_done import remove_done_mark
from foms.areas.order_rules.service.mutation import RevisionError, execute_order_mutation
from foms.areas.order_rules.service.policy import POLICY_REGISTRY, evaluate_policy
from foms.areas.order_rules.service.state_axes import read_main_stage
from foms.areas.order_stage.queries.item_done_undo import order_exists
from foms.core.db import get_db
from foms.services.audit_message_display import describe_order_action
from foms.services.audit_writer import normalize_security_detail
from foms.services.feature_flags import is_item_construction_done_enabled
from foms.services.orders.audit_order_context import order_audit_context
from models import Order, OrderEvent, SecurityLog

logger = logging.getLogger("foms.api.orders.item_construction_done")  # 운영 기록에 남는 이름을 옛것과 같게 둔다
ITEM_CONSTRUCTION_DONE_UNDO_POLICY_ID = "ITEM_CONSTRUCTION_DONE_UNDO"
ITEM_CONSTRUCTION_DONE_UNDONE = "ITEM_CONSTRUCTION_DONE_UNDONE"

#: 되돌리기를 받는 단계. 생산과 시공이다.
_UNDO_STAGES = ("PRODUCTION", "CONSTRUCTION")
_REASON_MAX = 200
_ERR_REASON = "되돌리는 이유를 적어 주세요."
_ERR_NOT_FOUND = "주문을 찾을 수 없습니다."
_ERR_NOT_DONE = "시공 끝 표시가 없는 제품이에요."
_ERR_STAGE = "생산 · 시공 단계 주문만 되돌릴 수 있어요."
_ERR_IF_MATCH = "If-Match 형식이 올바르지 않습니다."
_ERR_SERVER = "시공 끝 표시를 되돌리지 못했어요."
_ERR_FEATURE_OFF = "지금은 쓸 수 없는 기능이에요."

#: 답 — ``(본문, 상태 번호, 덧붙일 헤더)``. 응답으로 바꾸는 일은 라우트가 한다.
Reply = tuple[dict, int, Mapping[str, str]]


class _UndoRejected(Exception):
    """잠금 아래에서 본 상태가 되돌리기를 받지 않는다 — 쓰기 없이 되감고 그 응답을 돌려준다."""

    def __init__(self, error: str, status: int, code: str) -> None:
        super().__init__(error)
        self.error, self.status, self.code = error, status, code


def _fail(error: str, status: int, **extra: Any) -> Reply:
    payload: dict = {"success": False, "data": None, "error": error}
    payload.update(extra)
    return payload, status, {}


def _hashes(order_id: int, uid: str, reason: str) -> tuple[str, str]:
    scope = hashlib.sha256(f"{ITEM_CONSTRUCTION_DONE_UNDO_POLICY_ID}:{order_id}:{uid}".encode()).hexdigest()
    body = json.dumps({"uid": uid, "reason": reason}, sort_keys=True, ensure_ascii=False)
    return scope, hashlib.sha256(body.encode()).hexdigest()


def _add_audit(sess: Any, *, order: Order, user_id: Any, uid: str, name: str, reason: str,
               record: dict) -> None:
    """감사 줄을 함께 저장되게 싣는다. 되돌리기를 되감으면 감사 줄도 사라진다."""
    ctx = order_audit_context(order)
    detail = normalize_security_detail({
        "uid": uid, "name": name, "reason": reason, "done_date": record.get("date"),
        "attempt_id": record.get("attempt_id"), **ctx,
    })
    message = describe_order_action(
        order_id=order.id, action=ITEM_CONSTRUCTION_DONE_UNDONE, note=f"{name} · {reason}", **ctx)
    sess.add(SecurityLog(
        user_id=user_id, message=message, action=ITEM_CONSTRUCTION_DONE_UNDONE,
        target_type="order", target_id=int(order.id), detail=detail,
    ))


def _refuse_actor(user: Any) -> Optional[Reply]:
    """기능이 꺼졌거나 이 사람이 되돌릴 수 없으면 거절 답, 아니면 None."""
    # 스위치가 꺼지면 이 기능은 없는 것과 같다(지금과 같게) — 되돌리기 문도 열지 않는다.
    if not is_item_construction_done_enabled():
        return _fail(_ERR_FEATURE_OFF, 404, code="FEATURE_OFF")
    decision = evaluate_policy(POLICY_REGISTRY[ITEM_CONSTRUCTION_DONE_UNDO_POLICY_ID], user)
    if not decision.allowed:
        return _fail(decision.reason, decision.status, message=decision.reason, code=decision.code)
    return None


def _undo_mutation(uid: str, reason: str, user_id: Any) -> Callable[[Session, List[Order]], Mapping[int, List[str]]]:
    """잠근 주문에서 표시를 지우고 이력과 감사 줄을 싣는다."""

    def _mutate(sess: Session, orders: List[Order]) -> Mapping[int, List[str]]:
        o = orders[0]
        if read_main_stage(o) not in _UNDO_STAGES:
            raise _UndoRejected(_ERR_STAGE, 409, "INVALID_STAGE")
        sd = copy.deepcopy(o.structured_data) if isinstance(o.structured_data, dict) else {}
        name = (names_for_uids(sd, [uid]) or ["제품"])[0]
        record = remove_done_mark(sd, uid)
        if record is None:
            raise _UndoRejected(_ERR_NOT_DONE, 404, "NOT_DONE")
        o.structured_data = sd
        flag_modified(o, "structured_data")
        sess.add(OrderEvent(
            order_id=o.id, event_type=ITEM_CONSTRUCTION_DONE_UNDONE,
            payload={"uid": uid, "name": name, "reason": reason, "record": record},
            created_by_user_id=user_id,
        ))
        _add_audit(sess, order=o, user_id=user_id, uid=uid, name=name, reason=reason, record=record)
        return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}

    return _mutate


def _write_undo(db: Session, order_id: int, uid: str, reason: str, *, user_id: Any,
                expected_versions: Optional[Mapping[int, int]], idempotency_key: Optional[str]) -> Reply:
    """표시 · 이력 · 감사 줄을 한꺼번에 저장한다. 막히면 되감고 그 까닭을 답한다."""
    scope_hash, request_hash = _hashes(order_id, uid, reason)
    try:
        outcome = execute_order_mutation(
            db, actor_user_id=user_id, policy_id=ITEM_CONSTRUCTION_DONE_UNDO_POLICY_ID,
            order_ids=[order_id], expected_versions=expected_versions, idempotency_key=idempotency_key,
            scope_hash=scope_hash, request_hash=request_hash, mutation=_undo_mutation(uid, reason, user_id),
        )
        db.commit()
    except _UndoRejected as rejected:
        db.rollback()
        return _fail(rejected.error, rejected.status, code=rejected.code)
    except RevisionError as rev:
        db.rollback()
        return _fail(str(rev), rev.status_code, code=rev.error_code)
    except Exception:  # noqa: BLE001 — 무엇이 나든 되감고 정해 둔 글로 500 을 답한다
        db.rollback()
        logger.exception("[ORDERS] item construction-done undo 오류 order_id=%s", order_id)
        return _fail(_ERR_SERVER, 500)
    return {"success": True, "data": {"uid": uid}, "error": None}, 200, outcome.headers


def item_construction_done_undo_response(order_id: int, uid: str, *, user: Any, session_user_id: Any,
                                         body: Any, if_match: Optional[str],
                                         idempotency_key: Optional[str]) -> Reply:
    """제품 하나의 '시공 끝' 표시를 지운다. 실패하면 아무것도 바꾸지 않는다."""
    refused = _refuse_actor(user)
    if refused is not None:
        return refused

    if not isinstance(body, dict):
        body = {}
    reason = str(body.get("reason") or "").strip()[:_REASON_MAX]
    if not reason:
        return _fail(_ERR_REASON, 400, code="REASON_REQUIRED")
    uid = str(uid or "").strip()

    if_match_raw = (if_match or "").strip().strip('"')
    expected_versions: Optional[Mapping[int, int]] = None
    if if_match_raw:
        try:
            expected_versions = {order_id: int(if_match_raw)}
        except ValueError:
            return _fail(_ERR_IF_MATCH, 400)
    idempotency_key = (idempotency_key or "").strip() or None

    db: Session = get_db()
    if not order_exists(db, order_id):
        return _fail(_ERR_NOT_FOUND, 404)

    user_id = session_user_id or getattr(user, "id", None)
    return _write_undo(db, order_id, uid, reason, user_id=user_id,
                       expected_versions=expected_versions, idempotency_key=idempotency_key)
