"""불량 표시 주소."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import g, jsonify, request, session
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import _as_error_response, _load_active_order, _run_sd_mutation
from foms.areas.as_visits.routes.pieces import _render_as_timeline_cell
from foms.areas.as_visits.service.cycle_view import _find_cycle, cycle_max_round
from foms.areas.as_visits.service.fault import FAULT_KEY, is_fault, set_fault
from foms.areas.as_visits.service.log import append_system_log, current_as_cycle_id
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_permissions import can_edit_erp
from foms.services.settlement_channel_access import is_accounting_or_admin

POLICY_AS_FAULT = "STATE_AS_FAULT"
logger = logging.getLogger("foms.api.cs.as_fault_routes")
_TEXT_ON = "시공 잘못으로 표시함"
_TEXT_OFF = "시공 잘못 표시를 풀었음"


def _fail(message: str, status: int):
    """실패 응답 — ``error`` 가 정본이고 옛 AS API 와 맞추려 ``message`` 에도 같은 글을 싣는다."""
    return jsonify({"success": False, "data": None, "error": message, "message": message}), status


def _parse_value(raw: Any) -> Optional[bool]:
    """``value`` 를 참/거짓으로 읽는다. 알아볼 수 없으면 None(400)."""
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, int) and raw in (0, 1):
        return bool(raw)
    if isinstance(raw, str) and raw.strip().lower() in ("true", "false", "1", "0"):
        return raw.strip().lower() in ("true", "1")
    return None


def _apply_fault(sd: dict, *, cycle_id: str, value: bool, user_id: Any, at: str) -> bool:
    """잠긴 sd 의 그 건에 표시를 적고, 바뀌었으면 AS 기록에 한 줄 남긴다. 건이 없으면 ValueError(409)."""
    cycle = _find_cycle(sd, cycle_id)
    if cycle is None:
        raise ValueError("AS 건을 찾을 수 없습니다.")
    if is_fault(cycle) == value:
        return False
    set_fault(cycle, value, by=user_id, at=at)
    entry = append_system_log(sd, text=_TEXT_ON if value else _TEXT_OFF)
    # 지난 건을 고쳤으면 그 줄은 그 건의 기록이다(append_system_log 는 지금 건으로 도장을 찍는다).
    if current_as_cycle_id(sd) != cycle_id:
        entry["cycle_id"] = cycle_id
        entry["round"] = max(1, cycle_max_round(sd, cycle_id))
    return True


def _may_mark_fault(user: Any) -> bool:
    """주문을 고칠 수 있거나 우리 회사 회계팀인가."""
    if user is None:
        return False
    accounting = is_accounting_or_admin(user) and getattr(user, "partner_org_id", None) is None
    return bool(can_edit_erp(user) or accounting)


def _save_error(db: Session, exc: Exception, order_id: int, cycle_id: str):
    """까닭을 로그에 남기고, 되돌린 뒤의 오류 답을 이 주소의 모양으로 바꾼다."""
    logger.warning("api_as_fault 저장 실패 order=%s cycle=%s", order_id, cycle_id, exc_info=True)
    resp, status = _as_error_response(db, exc)
    body = resp.get_json() or {}
    return _fail(str(body.get("message") or "저장하지 못했습니다."), status)


@login_required
def api_as_fault(order_id: int):
    """AS 건의 '시공 잘못' 표시를 켜거나 끈다.

    본문 ``{cycle_id, value(bool)}`` → ``{'success', 'data': {cycle_id, installer_fault, changed, cell_html}, 'error'}``.
    ``cell_html`` 은 AS 탭 표의 'AS 내용' 요약 칸을 새로 그린 것(방금 남긴 기록 한 줄이 바로 보이게).
    """
    if not _may_mark_fault(getattr(g, "current_user", None)):
        return _fail("시공 잘못 표시는 주문 수정 권한이 있거나 회계팀만 바꿀 수 있습니다.", 403)
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    cycle_id = str(data.get("cycle_id") or "").strip()
    value = _parse_value(data.get("value"))
    if not cycle_id:
        return _fail("AS 건 번호가 없습니다.", 400)
    if value is None:
        return _fail("시공 잘못 값은 켜기(true) 또는 끄기(false)여야 합니다.", 400)
    if _find_cycle(order.structured_data or {}, cycle_id) is None:
        return _fail("AS 건을 찾을 수 없습니다.", 404)

    user_id = session.get("user_id")
    at = now_utc_naive().isoformat()
    captured: dict[str, Any] = {}
    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_FAULT,
            command_id="AS_FAULT", body=data,
            apply=lambda sd, _order: captured.update(
                changed=_apply_fault(sd, cycle_id=cycle_id, value=value, user_id=user_id, at=at), sd=sd),
        )
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 되돌리고 409 · 500 답으로 바꾼다
        return _save_error(db, exc, order_id, cycle_id)

    if captured.get("changed"):
        _audit_as(order, "AS_FAULT_MARKED", user_id, note=("on" if value else "off"),
                  extra={"cycle_id": cycle_id, "installer_fault": value})
    # 표시를 바꾸면 AS 기록에 한 줄이 붙는다 — 옆 'AS 내용' 요약 칸도 그 줄로 바로 바꾸게 새로 그려 보낸다(commit 앞 렌더).
    cell_html = _render_as_timeline_cell(order_id, captured.get("sd") or order.structured_data or {})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_fault", record_only=True)
    return jsonify({
        "success": True,
        "data": {"cycle_id": cycle_id, FAULT_KEY: value, "changed": bool(captured.get("changed")),
                 "cell_html": cell_html},
        "error": None,
    })


__all__ = ["api_as_fault", "POLICY_AS_FAULT"]
