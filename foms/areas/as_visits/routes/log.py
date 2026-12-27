"""기록을 쓰고 고치고 지우는 주소, 해결 · 미해결을 적는 주소."""

import logging
from typing import Any

from flask import jsonify, request, session
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import (
    _as_error_response,
    _load_active_order,
    ensure_as_upload_anchor_on_order,
)
from foms.areas.as_visits.routes.log_save import finish_entry, log_entries, refuse, save_document
from foms.areas.as_visits.routes.pieces import _render_as_timeline_cell
from foms.areas.as_visits.schemas.policies import (
    POLICY_AS_LOG_APPEND,
    POLICY_AS_LOG_DELETE,
    POLICY_AS_LOG_PATCH,
    POLICY_AS_VERDICT,
)
from foms.areas.as_visits.service.log import append_client_log, coerce_client_log_type
from foms.areas.as_visits.service.log_change import add_verdict, hide_log_entry, rewrite_log_entry
from foms.areas.as_visits.service.log_edit import _clean_as_log_text, _resolve_as_log_entry, read_verdict
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.platform.db_lock_timeout import SAVE_FAILED_MESSAGE, is_lock_wait_timeout, lock_wait_timeout_payload
from foms.services.attachment_sort import next_attachment_sort_order
from foms.services.erp_permissions import erp_edit_required
from foms.services.orders.revision import RevisionError
from models import Order

logger = logging.getLogger("foms.api.cs.as_orders")


def _writer() -> tuple[Any, Any]:
    """지금 로그인한 직원의 번호와 그 사람."""
    user_id = session.get("user_id")
    return user_id, get_user_by_id(user_id)


@login_required
@erp_edit_required
def api_as_upload_anchor(order_id: int):
    """AS 공통첨부 결합 위치. 접수 줄 또는 주차 메모 id + 다음 sort_order.

    배치 업로드가 파일마다 주차 메모를 만들지 않도록 한 번 호출한다. 접수가 있으면
    그 id 만 읽고 mutation 하지 않는다.

    Args:
        order_id: 대상 주문 PK.

    Returns:
        200 ``{success, as_log_id, next_sort_order}`` / 404 주문 없음 / 409 뮤테이션 실패.
    """

    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    try:
        as_log_id = ensure_as_upload_anchor_on_order(db, order, user)
    except (ValueError, RevisionError) as exc:
        return _as_error_response(db, exc)
    except DBAPIError as exc:
        db.rollback()
        if is_lock_wait_timeout(exc):
            logger.warning("AS upload anchor lock wait timeout (order_id=%s)", order_id, exc_info=True)
            return jsonify(lock_wait_timeout_payload()), 503
        logger.exception("AS upload anchor failed (order_id=%s)", order_id)
        return jsonify({"success": False, "message": SAVE_FAILED_MESSAGE}), 500
    _audit_as(order, "AS_UPLOAD_ANCHOR", user_id, extra={"as_log_id": as_log_id})
    db.commit()
    next_sort = next_attachment_sort_order(db, order_id, as_log_id)
    return jsonify({
        "success": True,
        "as_log_id": as_log_id,
        "next_sort_order": next_sort,
    })


@login_required
@erp_edit_required
def api_as_log_append(order_id: int):
    """AS 타임라인 항목 append. body {type, text}. ts·작성자는 서버가 정한다."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    try:
        log_type = coerce_client_log_type(data.get("type"))
        text = _clean_as_log_text(data.get("text"))
    except ValueError as ve:
        # 검증 실패는 400. 409는 낙관/무결성 전용(structured_data 로드 실패 등).
        return refuse(str(ve))

    user_id, user = _writer()
    saved: dict[str, Any] = {}
    # append_client_log 는 최초 append 시 legacy(as_content)를 as_log 로 영구화한다.
    failed = save_document(
        db, order_id, user_id=user_id, policy_id=POLICY_AS_LOG_APPEND, command_id="AS_LOG_APPEND", body=data,
        apply=lambda sd, _order: saved.update(entry=append_client_log(
            sd, log_type=log_type, text=text,
            by=(user.name if user else ""), by_id=(user.id if user else None))),
    )
    return failed or finish_entry(db, order, saved, action="AS_LOG_ADDED", user_id=user_id,
                                  reason="api_as_log_append", extra={"log_type": log_type})


@login_required
@erp_edit_required
def api_as_verdict(order_id: int):
    """회차 판정(완결/미결) append. body {verdict, text?}.

    판정은 quick-add 가 아니라 이 전용 경로만 만든다(coerce 가 verdict 유형을 400 으로
    거부). 미결 판정이 저장되는 순간 current_as_round 파생값이 1 올라 이후 기록이 자동으로
    다음 회차 스탬프를 받는다(round+1, 별도 상태 없음). 판정의 정정은 수정/삭제가 아니라
    새 판정 append 다(_resolve_as_log_entry 가드와 대칭).

    Args:
        order_id: 대상 주문 PK.

    Returns:
        200 ``{'success', 'entry', 'html', 'current_round'}`` /
        400 검증 실패(verdict 값·본문 캡) / 404 주문 없음 / 409 낙관·무결성.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    data = request.get_json(silent=True) or {}
    try:
        verdict, text = read_verdict(data)
    except ValueError as ve:
        return refuse(str(ve))

    user_id, user = _writer()
    saved: dict[str, Any] = {}
    failed = save_document(
        db, order_id, user_id=user_id, policy_id=POLICY_AS_VERDICT, command_id="AS_VERDICT", body=data,
        apply=lambda sd, _order: saved.update(add_verdict(sd, verdict, text, user)),
    )
    # 판정이 shipment.as_pending 투영을 바꾸므로 분류 토글처럼 출고 family 도 비운다.
    return failed or finish_entry(db, order, saved, action="AS_ROUND_VERDICT", user_id=user_id, note=verdict,
                                  reason="api_as_verdict", extra={"verdict": verdict}, shipment=True)


@login_required
@erp_edit_required
def api_as_log_patch(order_id: int, log_id: str):
    """AS 타임라인 항목 본문 수정. 작성자 본인 · 관리자 · CS팀 · 회계팀."""
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    # legacy는 읽기 전용. 영구화 전(lazy) 항목도 같은 id로 노출되므로 조회 전에 막는다.
    if log_id.startswith("al_legacy_"):
        return refuse("이전 기록은 수정할 수 없습니다.")

    data = request.get_json(silent=True) or {}
    try:
        text = _clean_as_log_text(data.get("text"))
    except ValueError as ve:
        return refuse(str(ve))

    user_id, user = _writer()
    log = log_entries(order)
    _target, perm_err = _resolve_as_log_entry(log, log_id, user, verb="수정")
    if perm_err:
        return refuse(*perm_err)

    saved: dict[str, Any] = {}
    failed = save_document(
        db, order_id, user_id=user_id, policy_id=POLICY_AS_LOG_PATCH, command_id=f"AS_LOG_PATCH:{log_id}", body=data,
        apply=lambda sd, _order: saved.update(entry=rewrite_log_entry(sd, log_id, text, user)),
    )
    return failed or finish_entry(db, order, saved, action="AS_LOG_UPDATED", user_id=user_id,
                                  reason="api_as_log_patch", extra={"log_id": str(log_id)})


@login_required
@erp_edit_required
def api_as_log_delete(order_id: int, log_id: str):
    """AS 타임라인 항목 소프트 삭제. 작성자 본인 · 관리자 · CS팀 · 회계팀.

    as_log 는 AS 분쟁 때 "언제 누가 뭘 했는지"의 증거라 물리 삭제하지 않는다. 화면과 집계에서만
    감추고(build_as_timeline_view 한 곳이 담당) 원문·작성자·시각은 sd 에 그대로 남긴다.

    Args:
        order_id: 대상 주문 PK.
        log_id: 삭제할 as_log 항목 id.

    Returns:
        {'success': True, 'cell_html': PC 요약 셀 재렌더 HTML}.
    """
    db = get_db()
    order, err = _load_active_order(db, order_id)
    if err:
        return err
    # legacy 는 영구화 전(lazy) 항목도 같은 id 로 노출되므로 조회 전에 막는다(PATCH 와 동일).
    if log_id.startswith("al_legacy_"):
        return refuse("이전 기록은 삭제할 수 없습니다.")

    user_id, user = _writer()
    log = log_entries(order)
    target, perm_err = _resolve_as_log_entry(log, log_id, user, verb="삭제")
    if perm_err:
        return refuse(*perm_err)
    if target.get("deleted") is True:
        # 이미 지운 항목을 다시 지우라는 요청(연타·뒤늦은 재시도)은 성공으로 흘리고 셀만 다시 준다.
        # 바뀐 것이 없으니 주문 버전을 올리거나 요청 기록을 남기지 않는다.
        cell_html = _render_as_timeline_cell(order_id, order.structured_data or {})
        return jsonify({"success": True, "cell_html": cell_html})
    return _hide_and_answer(db, order, log_id, user_id, user)


def _hide_and_answer(db: Session, order: Order, log_id: str, user_id: Any, user: Any):
    """기록 한 줄을 감춰 저장하고, 새로 그린 요약 칸을 답한다. 칸은 저장을 확정하기 전에 그린다."""
    order_id = order.id
    saved: dict[str, Any] = {}

    def _hide(sd: dict[str, Any], _order: Order) -> None:
        hide_log_entry(sd, log_id, user)
        saved["sd"] = sd

    failed = save_document(
        db, order_id, user_id=user_id, policy_id=POLICY_AS_LOG_DELETE, command_id=f"AS_LOG_DELETE:{log_id}",
        body=request.get_json(silent=True) or {}, apply=_hide,
    )
    if failed:
        return failed
    _audit_as(order, "AS_LOG_DELETED", user_id, extra={"log_id": str(log_id)})
    cell_html = _render_as_timeline_cell(order_id, saved["sd"])
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_log_delete", record_only=True)
    return jsonify({"success": True, "cell_html": cell_html})
