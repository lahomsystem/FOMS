"""AS 기사가 AS 를 끝내고, 고치고, 취소하는 주소."""

from __future__ import annotations

import logging
from typing import Any

from flask import g, jsonify, request, session

from foms.api.cs.as_orders import _idempotency_key
from foms.areas.as_installer.routes.answers import fail, load_order, save_failed
from foms.areas.as_installer.service.board import AsCompleteDenied
from foms.areas.as_installer.service.done_changes import (
    DoneAsk,
    DoneDenied,
    confirm_cancel,
    confirm_done,
    confirm_patch,
    read_note,
    save_cancel,
    save_done,
    save_patch,
)
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_display import get_today_kst
from foms.services.erp_permissions import erp_construction_edit_required
from foms.services.orders.as_cycle_service import AS_RECEIVED

logger = logging.getLogger("foms.api.cs.as_installer_done")


def _today() -> str:
    return get_today_kst().strftime("%Y-%m-%d")


def _error(db: Any, exc: Exception) -> Any:
    """예외를 응답으로 — 권한 없음 403, 계약 위반 409, 그 밖 500."""
    if isinstance(exc, (DoneDenied, AsCompleteDenied)):
        db.rollback()
        return fail(str(exc), 403)
    return save_failed(db, exc)


def _read_ask(db: Any, order_id: int, *, with_note: bool) -> tuple[DoneAsk | None, Any]:
    """(요청, None). 주문이 없으면 (None, 404 응답), 처리 내용이 잘못됐으면 (None, 400 응답)."""
    order, err = load_order(db, order_id)
    if err:
        return None, err
    data = request.get_json(silent=True) or {}
    try:
        text = read_note(data) if with_note else ""
    except ValueError as exc:
        return None, fail(str(exc), 400)
    ask = DoneAsk(order_id=order_id, order=order, data=data, text=text, user=getattr(g, "current_user", None),
                  user_id=session.get("user_id"), today=_today())
    return ask, None


def _read_change(db: Any, order_id: int, *, with_note: bool) -> tuple[DoneAsk | None, Any]:
    """이미 쓴 완료 글을 고치거나 취소하는 요청. 고칠 수 없는 사람이나 날이면 (None, 403 응답)."""
    ask, err = _read_ask(db, order_id, with_note=with_note)
    if err:
        return None, err
    deny = ask.denial()
    return (None, fail(deny, 403)) if deny else (ask, None)


@login_required
@erp_construction_edit_required
def api_as_installer_done(order_id: int):
    """시공팀이 AS 처리 내용을 적고 그 건을 완료로 끝낸다.

    본문 ``{note}``(필수 · 500자 이하) → ``{'success', 'data': {log_id, completed_date, by}, 'error'}``.
    접수 · 진행 중인 건만 끝낼 수 있다. 이미 끝났거나 AS 가 아니면 409, 그 건 AS 기사도 사무실도
    아니면 403. AS방에는 알리지 않는다.
    """
    db = get_db()
    ask, err = _read_ask(db, order_id, with_note=True)
    if err:
        return err
    try:
        log_id = save_done(db, ask, _idempotency_key(ask.data))
    except Exception as exc:  # noqa: BLE001 — 저장이 어떻게 실패해도 되돌리고 JSON 으로 답한다
        logger.warning("api_as_installer_done 저장 실패 order=%s", order_id, exc_info=True)
        return _error(db, exc)
    log_id = confirm_done(db, ask, log_id)
    return jsonify({
        "success": True,
        "data": {"log_id": log_id, "completed_date": ask.today, "by": ask.by},
        "error": None,
    })


@login_required
@erp_construction_edit_required
def api_as_installer_done_patch(order_id: int):
    """방금 쓴 완료 글을 고친다. 쓴 날(KST) 안에 쓴 본인 또는 사무 권한만.

    본문 ``{note}`` → ``{'success', 'data': {log_id, text}, 'error'}``. 완료 글의 ``text`` 와 고친 표시만 바꾸고
    AS 내용(``as_content``)은 건드리지 않는다.
    """
    db = get_db()
    ask, err = _read_change(db, order_id, with_note=True)
    if err:
        return err
    try:
        log_id = save_patch(db, ask)
    except Exception as exc:  # noqa: BLE001 — 저장이 어떻게 실패해도 되돌리고 JSON 으로 답한다
        logger.warning("api_as_installer_done_patch 저장 실패 order=%s", order_id, exc_info=True)
        return _error(db, exc)
    confirm_patch(db, ask, log_id)
    return jsonify({"success": True, "data": {"log_id": log_id, "text": ask.text}, "error": None})


@login_required
@erp_construction_edit_required
def api_as_installer_done_cancel(order_id: int):
    """기사님이 끝낸 AS 의 완료를 취소해 접수 상태로 되돌린다. 쓴 날(KST) 안에 쓴 본인 또는 사무 권한만.

    → ``{'success', 'data': {as_status}, 'error'}``. 완료 글은 지우지 않고 감춘다(기록은 남긴다). 사무실이 끝낸 건
    (기사 완료 표시가 없는 건)은 403.
    """
    db = get_db()
    ask, err = _read_change(db, order_id, with_note=False)
    if err:
        return err
    try:
        save_cancel(db, ask, _idempotency_key(ask.data))
    except Exception as exc:  # noqa: BLE001 — 저장이 어떻게 실패해도 되돌리고 JSON 으로 답한다
        logger.warning("api_as_installer_done_cancel 저장 실패 order=%s", order_id, exc_info=True)
        return _error(db, exc)
    confirm_cancel(db, ask)
    return jsonify({"success": True, "data": {"as_status": AS_RECEIVED}, "error": None})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_orders_as.api_as_installer_done": api_as_installer_done,
    "erp_orders_as.api_as_installer_done_patch": api_as_installer_done_patch,
    "erp_orders_as.api_as_installer_done_cancel": api_as_installer_done_cancel,
}
