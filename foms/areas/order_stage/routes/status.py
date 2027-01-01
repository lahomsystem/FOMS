"""주문 단계를 바꾸는 주소(한 건 · 여러 건)."""

from collections.abc import Callable
from typing import Any

from flask import current_app, jsonify, request, session

from foms.areas.order_stage.service.status import update_order_status_response
from foms.areas.order_stage.service.status_bulk import bulk_update_order_status_response
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.erp_display import get_today_kst
from foms.services.order_hold.gate import HoldStop


def _read_payload() -> Any:
    """요청 본문. JSON 이 아니면 예외가 난다."""
    return request.get_json()


def _answer(change: Callable[..., tuple[dict[str, Any], int]], *, failed: str, log_as: str) -> Any:
    """요청에서 읽은 것을 넘겨 단계를 바꾸고 답한다. 예외가 나면 ``failed`` 를 화면에, ``log_as`` 를 기록에 남긴다."""
    db = get_db()
    try:
        body, status = change(
            db, user_id=session.get("user_id"), read_payload=_read_payload,
            idempotency_header=request.headers.get("Idempotency-Key"), get_today_kst_func=get_today_kst,
        )
        return jsonify(body), status
    except HoldStop:  # 되묻는 답은 보류 주소가 만든다(되돌리기까지)
        raise
    except Exception as exc:  # noqa: BLE001 — 무엇이 나든 되감고 500 으로 답한다
        db.rollback()
        current_app.logger.error(f"{log_as}: {str(exc)}", exc_info=True)
        return jsonify({"success": False, "message": failed}), 500


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def update_order_status() -> Any:
    """수도권 대시보드에서 주문 상태 직접 변경."""
    return _answer(update_order_status_response, failed="상태를 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요.",
                   log_as="주문 상태 업데이트 실패")


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def bulk_update_order_status() -> Any:
    """다중 선택 주문 상태 변경."""
    return _answer(bulk_update_order_status_response,
                   failed="주문 상태를 한꺼번에 바꾸지 못했습니다. 잠시 뒤 다시 해 주세요.",
                   log_as="bulk_update_order_status 실패")
