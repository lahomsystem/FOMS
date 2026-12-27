"""AS 기사가 방문 결과(끝남 · 추가 AS 필요)를 적는 주소."""

from __future__ import annotations

import logging
from typing import Any

from flask import g, jsonify, request, session

from foms.api.cs.as_orders import _idempotency_key, _scope_hash
from foms.areas.as_installer.routes.answers import fail, load_order, save_failed
from foms.areas.as_installer.service.verdict import (
    VerdictAsk,
    VerdictConflict,
    VerdictDenied,
    check_verdict,
    closes_case,
    confirm_verdict,
    parse_body,
    save_verdict,
    seen_answer,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.construction.as_tab_access import account_sees_as_tab
from foms.services.erp_display import get_today_kst
from foms.services.erp_permissions import can_edit_erp

logger = logging.getLogger("foms.api.cs.as_installer_verdict")
_MSG_NO_RIGHT = "AS 담당 기사님만 완결 · 미결을 정할 수 있습니다."


def _success(data: dict) -> Any:
    return jsonify({"success": True, "data": data, "error": None})


def _refused(exc: VerdictDenied | VerdictConflict) -> Any:
    """권한 없음 403, 이미 정했거나 회차가 바뀜 409."""
    return fail(str(exc), 403 if isinstance(exc, VerdictDenied) else 409)


def _read_ask(order_id: int, user: Any, office: bool) -> VerdictAsk:
    """요청 본문과 로그인한 사람을 묶는다. 본문이 잘못되면 화면에 보일 글로 ValueError."""
    data = request.get_json(silent=True) or {}
    verdict, text, expect_round = parse_body(data)
    return VerdictAsk(
        order_id=order_id, data=data, verdict=verdict, text=text, expect_round=expect_round,
        user=user, user_id=session.get("user_id"), office=office, today=get_today_kst().strftime("%Y-%m-%d"),
        key=_idempotency_key(data), scope=_scope_hash("AS_INSTALLER_VERDICT", order_id),
    )


def _save(db: Any, order: Any, ask: VerdictAsk) -> Any:
    """저장하고 응답을 만든다."""
    close_cycle = closes_case(order.structured_data or {}, ask.verdict)
    try:
        captured = save_verdict(db, ask, close_cycle=close_cycle)
    except (VerdictDenied, VerdictConflict) as exc:
        db.rollback()
        return _refused(exc)
    except Exception as exc:  # noqa: BLE001 — 저장이 어떻게 실패해도 되돌리고 JSON 으로 답한다
        logger.warning("api_as_installer_verdict 저장 실패 order=%s", ask.order_id, exc_info=True)
        return save_failed(db, exc)
    return _success(confirm_verdict(db, order, ask, captured, close_cycle=close_cycle))


@login_required
def api_as_installer_verdict(order_id: int):
    """기사님 폰 [완결] / [미결] 저장.

    본문 ``{verdict: resolved|unresolved, text?, round?, idempotency_key?}`` →
    ``{'success', 'data': {log_id, verdict_id, verdict, round, current_round, as_pending, completed}, 'error'}``.
    403 권한 · 남의 건 · 방문 전, 409 이미 판정 · 회차 바뀜 · 끝낼 수 없는 상태.
    """
    user = getattr(g, "current_user", None)
    office = bool(can_edit_erp(user))
    if not office and not account_sees_as_tab(user):
        return fail(_MSG_NO_RIGHT, 403)
    db = get_db()
    order, err = load_order(db, order_id)
    if err:
        return err
    try:
        ask = _read_ask(order_id, user, office)
    except ValueError as exc:
        return fail(str(exc), 400)
    try:
        seen = seen_answer(db, ask)  # 같은 요청 재전송은 판정 검사보다 먼저 본다
        if seen is not None:
            return _success(seen)
        check_verdict(order.structured_data or {}, ask)  # 빠른 답(잠근 뒤 다시 본다)
    except (VerdictDenied, VerdictConflict) as exc:
        return _refused(exc)
    return _save(db, order, ask)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_as.api_as_installer_verdict": api_as_installer_verdict,
}
