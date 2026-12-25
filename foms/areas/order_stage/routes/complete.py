"""완료 단계로 넘기는 주소와 제품 시공 끝 되돌리기 주소."""

from typing import Any, Optional

from flask import g, jsonify, request, session

from foms.areas.order_rules.service.complete_path import uses_regional_completion
from foms.areas.order_rules.service.cs_complete import CS_STAGES, POLICY_CS_COMPLETE, complete_order_as_cs
from foms.areas.order_rules.service.state_axes import read_main_stage
from foms.areas.order_stage.service.admin_override import (
    admin_override_error,
    log_admin_override_denied,
    record_admin_override_event,
    resolve_admin_override,
)
from foms.areas.order_stage.service.item_done_undo import item_construction_done_undo_response
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.services.erp_permissions import erp_edit_required
from models import Order

_POLICY_CS_COMPLETE = POLICY_CS_COMPLETE
_CS_STAGES = CS_STAGES


def _idempotency_key(body: dict[str, Any]) -> Optional[str]:
    """요청 idempotency key(헤더 우선, body fallback, ≤64자). 없으면 None."""
    key = request.headers.get("Idempotency-Key") or body.get("idempotency_key")
    key = str(key).strip() if key is not None else ""
    return key[:64] if key else None


def _expected_version() -> tuple[Optional[int], bool]:
    """``If-Match`` 헤더의 판 번호와, 읽을 수 있는 모양이었는지."""
    raw_version = (request.headers.get("If-Match") or "").strip().strip('"')
    try:
        return (int(raw_version) if raw_version else None), True
    except ValueError:
        return None, False


def _override_or_denial(db: Any, order_id: int, user: Any, body: dict[str, Any]) -> tuple[Any, Any]:
    """``(거절 응답, 뚫기 결정)``. 거절이면 거절 기록을 남긴다.

    권한 축 판정은 업무 게이트보다 먼저 — 비관리자가 게이트 코드 대신 정확한 오답을 받는다.
    """
    err = admin_override_error(user, body)
    if err is not None:
        log_admin_override_denied(
            db, order_id=order_id, gate=err[0].get("code"),
            route="erp_orders_cs.api_cs_complete", user=user)
        body, status = err
        return (jsonify(body), status), None
    return None, resolve_admin_override(user, body)


def _commit_completion(db: Any, order: Order, override: Any, punched: list, from_stage: Any) -> Any:
    """뚫은 문이 있으면 기록을 싣고 커밋한 뒤 성공 답을 만든다."""
    if override is not None and punched:
        record_admin_override_event(
            db, order, override=override, gates=punched,
            route="erp_orders_cs.api_cs_complete", axis="MAIN",
            from_value=from_stage, to_value="COMPLETED",
        )
    db.commit()
    message = ("지방 주문이 완료 처리되었습니다." if uses_regional_completion(order)
               else "CS가 완료되어 최종 완료 처리되었습니다.")
    return jsonify({"success": True, "message": message,
                    "new_status": "COMPLETED"})


@login_required
@erp_edit_required
def api_cs_complete(order_id):
    """CS 완료 또는 지방 직접 완료 → COMPLETED. 공통 보류·AS 검사를 유지한다.

    5단계 하드 게이트: 존재(404) → 팀 권한(데코레이터 403) → CS stage(INVALID_STAGE 409) →
    CS quest 완료 + 보류 해제 + AS cycle NONE/COMPLETED(각 409). 관리자가 `admin_override` 를
    켜면 이 업무 게이트들만 건너뛴다. same-key 재요청은 전이/side-effect 없이 replay 한다.
    지방 주문은 서버 주문 표식에 따라 CS 단계·승인만 생략한다.
    """
    db = get_db()
    try:
        order = db.get(Order, order_id)
        if not order or order.status == "DELETED" or order.deleted_at is not None:
            return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404

        body = request.get_json(silent=True) or {}
        expected_version, readable = _expected_version()
        if not readable:
            return jsonify({"success": False, "message": "If-Match 형식이 올바르지 않습니다."}), 400
        user_id = session.get("user_id")
        user = get_user_by_id(user_id)

        denial, override = _override_or_denial(db, order_id, user, body)
        if denial is not None:
            return denial

        punched: list = []
        from_stage = read_main_stage(order)
        failed = complete_order_as_cs(
            db, order, actor_user=user, actor_user_id=user_id, body=body,
            idempotency_key=_idempotency_key(body), override=override, punched=punched,
            expected_version=expected_version,
        )
        if failed is not None:
            payload, status = failed
            return jsonify(payload), status

        return _commit_completion(db, order, override, punched, from_stage)
    except Exception as e:  # noqa: BLE001 — 무엇이 나든 되감고 그 글을 500 으로 답한다
        db.rollback()
        return jsonify({"success": False, "message": str(e)}), 500


@login_required
def api_order_item_construction_done_undo(order_id, uid):
    """잘못 찍은 제품 '시공 끝' 되돌리기(사유 필수). 권한 ITEM_CONSTRUCTION_DONE_UNDO 는 handler 가 enforce."""
    payload, status, headers = item_construction_done_undo_response(
        order_id, uid, user=getattr(g, "current_user", None), session_user_id=session.get("user_id"),
        body=request.get_json(silent=True), if_match=request.headers.get("If-Match"),
        idempotency_key=request.headers.get("Idempotency-Key"),
    )
    resp = jsonify(payload)
    for header, value in headers.items():
        resp.headers[header] = value
    return resp, status
