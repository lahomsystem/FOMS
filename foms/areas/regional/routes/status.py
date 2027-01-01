"""지방 주문 체크 칸과 메모를 저장하는 주소."""

from __future__ import annotations

import hashlib
import json
import logging
import uuid
from collections.abc import Callable
from typing import Any, List, Mapping, Optional, Tuple

from flask import jsonify, request, session
from sqlalchemy.orm import Session

from foms.areas.regional.service.checklist import mark_checklist_flag
from foms.areas.regional.service.memo import write_memo
from foms.core.auth import get_user_by_id, log_access, login_required, role_required
from foms.core.db import get_db
from foms.services.audit_message_display import describe_field_change
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.revision import MutationResult, RevisionError, execute_order_mutation
from models import Order

logger = logging.getLogger(__name__)

REGIONAL_ALLOWED_FIELDS = [
    "measurement_completed",
    "regional_sales_order_upload",
    "regional_blueprint_sent",
    "regional_order_upload",
    "regional_cargo_sent",
    "regional_construction_info_sent",
]
_REGIONAL_ALLOWED = frozenset(REGIONAL_ALLOWED_FIELDS)

#: 체크 칸과 메모를 고칠 수 있는 사람. 직원이면 어느 팀이든 고치고, 보기만 하는 계정은 고치지 못한다.
REGIONAL_POLICY_ID = "STAFF_MUTATION"
_MEMO_MAX = 2000

#: 바뀐 기록에 남길 메모 글자 수의 상한. 무엇이 바뀌었는지 알아볼 만큼만 남긴다.
#: 메모 전체는 주문 화면에서 본다.
_MEMO_AUDIT_MAX = 200


def _coerce_checklist_bool(value: Any) -> bool:
    """체크리스트 값을 불리언으로 강제한다(임의 타입 거부).

    Args:
        value: 요청 값(bool/숫자/문자 토큰만 허용).

    Returns:
        정규화된 불리언.

    Raises:
        ValueError: dict/list/None 등 불리언으로 해석할 수 없는 타입.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    raise ValueError("체크리스트 값은 불리언이어야 합니다.")


def _authorize() -> Optional[Any]:
    """STAFF_MUTATION 정책을 enforce. 거부면 (json, status), 허용이면 None."""
    user = get_user_by_id(session.get("user_id"))
    decision = evaluate_policy(POLICY_REGISTRY[REGIONAL_POLICY_ID], user)
    if not decision.allowed:
        return (
            jsonify({
                "success": False,
                "data": None,
                "error": decision.reason,
                "message": decision.reason,
                "code": decision.code,
            }),
            decision.status,
        )
    return None


def _parse_if_match(order_id: int) -> Tuple[Optional[Mapping[int, int]], Optional[Any]]:
    """optional If-Match(mutation_version) → expected_versions. 형식 오류는 (None, err)."""
    raw = (request.headers.get("If-Match") or "").strip().strip('"')
    if not raw:
        return None, None
    try:
        return {order_id: int(raw)}, None
    except ValueError:
        return None, (jsonify({"success": False, "message": "If-Match 형식이 올바르지 않습니다."}), 400)


def _hashes(order_id: int, payload: dict) -> Tuple[str, str]:
    """(scope_hash, request_hash) — receipt·same-key 감지용 sha256."""
    scope = hashlib.sha256(f"{REGIONAL_POLICY_ID}:{order_id}".encode()).hexdigest()
    req = hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()
    return scope, req


def _order_or_404(db: Session, order_id: Any) -> Tuple[Optional[Order], Optional[Any]]:
    """지방/자가실측 주문만 허용. (order, None) 또는 (None, 404 응답)."""
    order = db.query(Order).filter_by(id=order_id).first()
    is_regional = getattr(order, "is_regional", False)
    is_self = getattr(order, "is_self_measurement", False)
    if not order or (not is_regional and not is_self):
        return None, (jsonify({"success": False, "message": "유효하지 않은 주문입니다."}), 404)
    return order, None


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def update_regional_status_response() -> Any:
    """체크 칸 하나를 저장한다."""
    err = _authorize()
    if err:
        return err
    db = get_db()
    data = request.get_json() or {}
    field = data.get("field")
    if field not in _REGIONAL_ALLOWED:
        return jsonify({"success": False, "message": "허용되지 않은 필드입니다."}), 400
    try:
        value = _coerce_checklist_bool(data.get("value"))
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    order, resp = _order_or_404(db, data.get("order_id"))
    if resp:
        return resp

    order_id, before, change_set_id = order.id, getattr(order, field, None), str(uuid.uuid4())

    def _change(sess: Session, locked: Order) -> None:
        mark_checklist_flag(
            sess, locked, field, value, actor_user_id=session.get("user_id"), change_set_id=change_set_id
        )

    outcome, failed = _save(
        db, order_id, {"field": field, "value": value}, _change,
        failed="저장하지 못했습니다. 잠시 뒤 다시 해 주세요.",
        trouble=("[REGIONAL] 체크리스트 업데이트 오류 order=%s field=%s", order_id, field),
    )
    if failed:
        return failed
    _log_change(
        order, "ORDER_CHECKLIST_UPDATED", field, before, value,
        {"before": before, "after": value, "change_set": change_set_id},
    )
    return _saved_reply("상태가 업데이트되었습니다.", outcome)


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def update_regional_memo_response() -> Any:
    """메모를 저장한다. 바뀐 것이 없으면 아무것도 쓰지 않는다."""
    err = _authorize()
    if err:
        return err
    db = get_db()
    data = request.get_json() or {}
    memo = data.get("memo", "")
    if not isinstance(memo, str):
        return jsonify({"success": False, "message": "메모는 문자열이어야 합니다."}), 400
    memo = memo[:_MEMO_MAX]
    order, resp = _order_or_404(db, data.get("order_id"))
    if resp:
        return resp

    order_id, before = order.id, getattr(order, "regional_memo", None) or ""
    if before == memo:
        # 화면이 입력을 멈출 때와 칸을 벗어날 때 두 번 저장을 보낸다. 같은 글이면 기록을 겹쳐 쌓지 않는다.
        return jsonify({"success": True, "message": "메모가 저장되었습니다.", "unchanged": True})
    change_set_id = str(uuid.uuid4())

    def _change(sess: Session, locked: Order) -> None:
        write_memo(sess, locked, memo, actor_user_id=session.get("user_id"), change_set_id=change_set_id)

    outcome, failed = _save(
        db, order_id, {"memo_len": len(memo)}, _change,
        failed="메모를 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.",
        trouble=("[REGIONAL] 메모 업데이트 오류 order=%s", order_id),
    )
    if failed:
        return failed
    # 감사 기록에는 메모 앞부분만 남긴다. 전체 글은 주문 화면에 있다.
    _log_change(order, "ORDER_MEMO_UPDATED", "regional_memo", before, memo, {
        "before": before[:_MEMO_AUDIT_MAX],
        "after": memo[:_MEMO_AUDIT_MAX],
        "before_len": len(before),
        "after_len": len(memo),
        "change_set": change_set_id,
    })
    return _saved_reply("메모가 저장되었습니다.", outcome)


def _save(
    db: Session, order_id: int, payload: dict, change: Callable[[Session, Order], None], *,
    failed: str, trouble: tuple,
) -> Tuple[Optional[MutationResult], Optional[Any]]:
    """주문을 잠그고 고친 뒤 커밋한다. (결과, None) 또는 (None, 오류 응답).

    고치는 일과 기록 쓰기를 ``change`` 안에서 함께 한다. 같은 요청이 다시 오거나 되돌릴 때 기록만 남지 않는다.
    뜻밖의 오류면 화면에는 ``failed`` 를 보이고 기록에는 ``trouble`` 을 남긴다.
    """
    expected_versions, if_match_err = _parse_if_match(order_id)
    if if_match_err:
        return None, if_match_err
    scope_hash, request_hash = _hashes(order_id, payload)

    def _mutate(sess: Session, orders: List[Order]) -> Mapping[int, List[str]]:
        change(sess, orders[0])
        return {orders[0].id: [f"ORDER_DETAIL:{orders[0].id}", "ORDERS_INDEX"]}

    try:
        outcome = execute_order_mutation(
            db,
            actor_user_id=session.get("user_id"),
            policy_id=REGIONAL_POLICY_ID,
            order_ids=[order_id],
            expected_versions=expected_versions,
            idempotency_key=(request.headers.get("Idempotency-Key") or "").strip() or None,
            scope_hash=scope_hash,
            request_hash=request_hash,
            mutation=_mutate,
        )
        db.commit()
    except RevisionError as rev:
        db.rollback()
        return None, (
            jsonify({"success": False, "message": str(rev), "code": rev.error_code}), rev.status_code
        )
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고, 화면이 읽을 수 있는 답으로 바꾼다.
        db.rollback()
        logger.exception(*trouble)
        return None, (jsonify({"success": False, "message": failed}), 500)
    return outcome, None


def _log_change(order: Order, action: str, field: str, before: Any, after: Any, detail: dict) -> None:
    """누가 무엇을 바꿨는지 감사 기록에 남긴다."""
    context = order_audit_context(order)
    log_access(
        describe_field_change(
            order_id=order.id, field=field, before=before, after=after, has_before=True, **context
        ),
        session["user_id"],
        action=action, target_type="order", target_id=order.id,
        detail={"field": field, **detail, **context},
    )


def _saved_reply(message: str, outcome: MutationResult) -> Any:
    resp = jsonify({"success": True, "message": message, "mutation_receipt": outcome.read_receipt_id})
    for header, hvalue in outcome.headers.items():
        resp.headers[header] = hvalue
    return resp


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "orders.update_regional_status": update_regional_status_response,
    "orders.update_regional_memo": update_regional_memo_response,
}
