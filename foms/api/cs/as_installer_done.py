"""시공팀 'AS 처리 완료' API — 기사님이 AS 방문 카드에서 직접 AS 를 끝내는 세 길.

- ``POST  /api/orders/<id>/as/installer-done``        : 처리 내용을 적고 그 건을 완료로 끝낸다.
- ``PATCH /api/orders/<id>/as/installer-done``        : 방금 쓴 완료 글을 고친다(쓴 날 안에만).
- ``POST  /api/orders/<id>/as/installer-done/cancel`` : 완료를 취소해 접수 상태로 되돌린다(쓴 날 안에만).

설계서 ``as-complete-mock/SPEC.md`` §3.2 · §3.3. 그 건 AS 기사와 사무실만 끝낼 수 있고(사장님 2026-12-23 — 2026-12-16 '시공팀 누구나'를 바꿈),
AS방에는 알리지 않으며,
완료 때 따로 'AS 완료' 시스템 줄을 남기지 않는다(완료 글 한 줄이 그 자리를 대신한다).
'쓴 날 안에만' 은 서버가 잠근 sd 로 다시 판정한다(``can_modify_installer_done``) — 화면 단추 유무와 무관하다.

``as_orders`` 가 너무 커서(래칫) 라우트만 이 모듈로 뗐다. 같은 블루프린트(``erp_orders_as``)에 붙고,
``as_orders`` 맨 아래에서 불러 와 등록된다.
"""
from __future__ import annotations

import logging
from typing import Any

from flask import g, jsonify, request, session

from db import get_db
from foms.api.cs.as_orders import (
    POLICY_AS_LOG_PATCH,
    _as_error_response,
    _audit_as,
    _clean_as_log_text,
    _idempotency_key,
    _invalidate_shipment_asrec_caches,
    _load_active_order,
    _request_hash,
    _run_sd_mutation,
    _scope_hash,
    erp_orders_as_bp,
    login_required,
)
from foms.services.construction.as_board import AsCompleteDenied, require_as_completer
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_display import get_today_kst
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.orders.as_cycle_service import (
    AS_IN_PROGRESS,
    AS_RECEIVED,
    complete_as_cycle,
    current_cycle,
    reopen_as_cycle,
)
from foms.services.orders.as_installer_done import (
    can_modify_installer_done,
    installer_done_entry,
    mark_installer_done,
)
from foms.services.orders.as_log import append_completion_log, append_system_log

logger = logging.getLogger(__name__)

#: 처리 내용 글자 수 상한(화면 입력칸과 같다).
NOTE_MAX = 500
_MSG_NEED_NOTE = "처리 내용을 적어 주세요."
_MSG_TOO_LONG = f"처리 내용은 {NOTE_MAX}자까지 적을 수 있습니다."
_MSG_NOT_INSTALLER = "기사님이 직접 끝낸 AS만 고치거나 취소할 수 있습니다."
_MSG_DAY_PASSED = "완료한 날이 지나 고칠 수 없습니다. 사무실에 알려 주세요."
_MSG_NOT_OWNER = "다른 분이 쓴 완료 글은 고칠 수 없습니다."
_CANCEL_REASON = "기사 완료 취소"
_CANCEL_LOG_TEXT = "AS 완료 취소"


class _Denied(Exception):
    """잠근 뒤 다시 본 결과 권한이 없다(ValueError 가 아니라 409 로 흘러가지 않는다) — 403 으로 바꾼다."""


def _fail(message: str, status: int):
    """실패 응답 — ``error`` 가 정본이고 옛 AS API 와 맞추려 ``message`` 에도 같은 글을 싣는다."""
    return jsonify({"success": False, "data": None, "error": message, "message": message}), status


def _today() -> str:
    return get_today_kst().strftime("%Y-%m-%d")


def _read_note(data: dict) -> str:
    """처리 내용을 읽어 정리한다. 비었거나 500자를 넘으면 ValueError(400)."""
    raw = str(data.get("note") or "").strip()
    if not raw:
        raise ValueError(_MSG_NEED_NOTE)
    if len(raw) > NOTE_MAX:
        raise ValueError(_MSG_TOO_LONG)
    try:
        return _clean_as_log_text(raw)
    except ValueError as exc:
        # 정리하고 나니 빈 글이면 같은 안내, 그 밖(너무 큼)은 원래 글.
        raise ValueError(_MSG_NEED_NOTE if "입력" in str(exc) else str(exc)) from exc


def _deny_message(sd: dict, user: Any, today: str) -> str:
    """고치기 · 취소가 안 되는 까닭을 직원 말로 돌려준다(되면 빈 글)."""
    if can_modify_installer_done(sd, user, today):
        return ""
    entry = installer_done_entry(sd)
    if entry is None:
        return _MSG_NOT_INSTALLER
    cycle = current_cycle(sd) or {}
    if cycle.get("completed_date") != today:
        return _MSG_DAY_PASSED
    return _MSG_NOT_OWNER


def _error(db, exc: Exception):
    """예외를 응답으로 — 권한 없음 403, 계약 위반 409, 그 밖 500(as_orders 와 같은 매핑)."""
    if isinstance(exc, (_Denied, AsCompleteDenied)):
        db.rollback()
        return _fail(str(exc), 403)
    resp, status = _as_error_response(db, exc)
    body = resp.get_json() or {}
    return _fail(str(body.get("message") or "저장하지 못했습니다."), status)


def _load(db, order_id: int):
    order, err = _load_active_order(db, order_id)
    if err:
        return None, _fail("주문을 찾을 수 없습니다.", 404)
    return order, None


@erp_orders_as_bp.route("/<int:order_id>/as/installer-done", methods=["POST"])
@login_required
@erp_construction_edit_required
def api_as_installer_done(order_id: int):
    """시공팀이 AS 처리 내용을 적고 그 건을 완료로 끝낸다.

    본문 ``{note}``(필수 · 500자 이하) → ``{'success', 'data': {log_id, completed_date, by}, 'error'}``.
    접수 · 진행 중인 건만 끝낼 수 있다. 이미 끝났거나 AS 가 아니면 409, 그 건 AS 기사도 사무실도
    아니면 403. AS방에는 알리지 않는다.
    """
    db = get_db()
    order, err = _load(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    try:
        text = _read_note(data)
    except ValueError as exc:
        return _fail(str(exc), 400)

    user_id = session.get("user_id")
    user = getattr(g, "current_user", None)
    today = _today()
    captured: dict[str, Any] = {}

    def _hook(sd: dict) -> None:
        require_as_completer(sd, user)
        entry = append_completion_log(sd, text=text, by=getattr(user, "name", "") or "", by_id=user_id)
        mark_installer_done(sd, entry["id"])
        captured["log_id"] = entry["id"]

    try:
        complete_as_cycle(
            db, order_id=order_id, actor_user_id=user_id, note=text,
            scope_hash=_scope_hash("AS_INSTALLER_DONE", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
            completed_date=today, allow_from=(AS_RECEIVED, AS_IN_PROGRESS),
            legacy_bridge=True, sd_hook=_hook,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("api_as_installer_done 저장 실패 order=%s", order_id, exc_info=True)
        return _error(db, exc)

    log_id = captured.get("log_id")
    replayed = not log_id
    if replayed:  # 같은 요청을 다시 받은 경우(멱등 재생) — 이미 남은 줄을 알려 주고 감사 기록은 다시 쓰지 않는다
        done = installer_done_entry(order.structured_data or {})
        log_id = (done or {}).get("id")
    if not replayed:
        _audit_as(order, "AS_INSTALLER_DONE", user_id, extra={"log_id": log_id})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_installer_done")
    return jsonify({
        "success": True,
        "data": {"log_id": log_id, "completed_date": today, "by": getattr(user, "name", "") or ""},
        "error": None,
    })


@erp_orders_as_bp.route("/<int:order_id>/as/installer-done", methods=["PATCH"])
@login_required
@erp_construction_edit_required
def api_as_installer_done_patch(order_id: int):
    """방금 쓴 완료 글을 고친다. 쓴 날(KST) 안에 쓴 본인 또는 사무 권한만.

    본문 ``{note}`` → ``{'success', 'data': {log_id, text}, 'error'}``. 완료 글의 ``text`` 와 고친 표시만 바꾸고
    AS 내용(``as_content``)은 건드리지 않는다.
    """
    db = get_db()
    order, err = _load(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    try:
        text = _read_note(data)
    except ValueError as exc:
        return _fail(str(exc), 400)

    user_id = session.get("user_id")
    user = getattr(g, "current_user", None)
    today = _today()
    deny = _deny_message(order.structured_data or {}, user, today)
    if deny:
        return _fail(deny, 403)

    captured: dict[str, Any] = {}

    def _patch(sd: dict, _order) -> None:
        # 잠근 뒤 다시 본다 — 위 판정은 잠그기 전 값이라 그 사이 날이 넘어갔거나 완료가 취소됐을 수 있다.
        reason = _deny_message(sd, user, today)
        if reason:
            raise _Denied(reason)
        entry = installer_done_entry(sd)
        entry["text"] = text
        entry["edited_at"] = now_utc_naive().isoformat()
        entry["edited_by"] = getattr(user, "name", "") or ""
        captured["log_id"] = entry.get("id")

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_LOG_PATCH,
            command_id="AS_INSTALLER_DONE_PATCH", apply=_patch, body=data,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("api_as_installer_done_patch 저장 실패 order=%s", order_id, exc_info=True)
        return _error(db, exc)

    _audit_as(order, "AS_INSTALLER_DONE_EDITED", user_id, extra={"log_id": captured.get("log_id")})
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_installer_done_patch", record_only=True)
    return jsonify({"success": True, "data": {"log_id": captured.get("log_id"), "text": text}, "error": None})


@erp_orders_as_bp.route("/<int:order_id>/as/installer-done/cancel", methods=["POST"])
@login_required
@erp_construction_edit_required
def api_as_installer_done_cancel(order_id: int):
    """기사님이 끝낸 AS 의 완료를 취소해 접수 상태로 되돌린다. 쓴 날(KST) 안에 쓴 본인 또는 사무 권한만.

    → ``{'success', 'data': {as_status}, 'error'}``. 완료 글은 지우지 않고 감춘다(기록은 남긴다). 사무실이 끝낸 건
    (기사 완료 표시가 없는 건)은 403.
    """
    db = get_db()
    order, err = _load(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    user_id = session.get("user_id")
    user = getattr(g, "current_user", None)
    today = _today()
    deny = _deny_message(order.structured_data or {}, user, today)
    if deny:
        return _fail(deny, 403)

    def _hook(sd: dict) -> None:
        # 잠근 사본에서 다시 판정한다. 아직 전이 전이라(reopen 이 표시를 걷기 전) 표시 · 완료일이 그대로 있다.
        reason = _deny_message(sd, user, today)
        if reason:
            raise _Denied(reason)
        entry = installer_done_entry(sd)
        entry["deleted"] = True
        entry["deleted_at"] = now_utc_naive().isoformat()
        entry["deleted_by"] = getattr(user, "name", "") or ""
        append_system_log(sd, text=_CANCEL_LOG_TEXT)

    try:
        reopen_as_cycle(
            db, order_id=order_id, actor_user_id=user_id, reason=_CANCEL_REASON,
            scope_hash=_scope_hash("AS_INSTALLER_DONE_CANCEL", order_id),
            request_hash=_request_hash(data), idempotency_key=_idempotency_key(data),
            sd_hook=_hook,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("api_as_installer_done_cancel 저장 실패 order=%s", order_id, exc_info=True)
        return _error(db, exc)

    _audit_as(order, "AS_INSTALLER_DONE_CANCELED", user_id, note=_CANCEL_REASON)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_installer_done_cancel")
    return jsonify({"success": True, "data": {"as_status": AS_RECEIVED}, "error": None})


__all__ = ["api_as_installer_done", "api_as_installer_done_patch", "api_as_installer_done_cancel", "NOTE_MAX"]
