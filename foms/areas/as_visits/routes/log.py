"""기록을 쓰고 고치고 지우는 주소, 해결 · 미해결을 적는 주소."""

import logging
from typing import Any, Dict

from flask import jsonify, request, session
from sqlalchemy.exc import DBAPIError

from foms.areas.as_visits.routes.answers import (
    _as_error_response,
    _load_active_order,
    _run_sd_mutation,
    ensure_as_upload_anchor_on_order,
)
from foms.areas.as_visits.routes.pieces import _render_as_log_entry, _render_as_timeline_cell
from foms.areas.as_visits.schemas.policies import (
    POLICY_AS_LOG_APPEND,
    POLICY_AS_LOG_DELETE,
    POLICY_AS_LOG_PATCH,
    POLICY_AS_VERDICT,
)
from foms.areas.as_visits.service.content import sanitize_as_content_html
from foms.areas.as_visits.service.log import (
    AS_LOG_TEXT_MAX,
    append_client_log,
    append_verdict_log,
    coerce_client_log_type,
    current_as_cycle_id,
    current_as_round,
    current_reception_entry,
    sync_as_pending_with_verdict,
)
from foms.areas.as_visits.service.log_edit import _clean_as_log_text, _guard_as_log_raw_size, _resolve_as_log_entry
from foms.areas.as_visits.service.save import _audit_as, _invalidate_shipment_asrec_caches
from foms.areas.as_visits.service.status import AS_COMPLETED, current_cycle, cycle_status
from foms.core.auth import get_user_by_id, login_required
from foms.core.db import get_db
from foms.platform.db_lock_timeout import SAVE_FAILED_MESSAGE, is_lock_wait_timeout, lock_wait_timeout_payload
from foms.services.attachment_sort import next_attachment_sort_order
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_permissions import erp_edit_required
from foms.services.orders.revision import RevisionError
from models import Order

logger = logging.getLogger("foms.api.cs.as_orders")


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
        return jsonify({"success": False, "message": str(ve)}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: dict[str, Any] = {}

    def _append(sd: Dict[str, Any], _order: Order) -> None:
        """append_client_log 는 최초 append 시 legacy(as_content)를 as_log 로 영구화한다."""
        captured["entry"] = append_client_log(
            sd, log_type=log_type, text=text,
            by=(user.name if user else ""), by_id=(user.id if user else None))

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_LOG_APPEND,
            command_id="AS_LOG_APPEND", apply=_append, body=data,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_LOG_ADDED", user_id, extra={"log_type": log_type})
    # 렌더는 commit 앞에서 — 템플릿 오류가 "저장은 됐는데 500"이 되면
    # 클라 재시도가 append-only 리스트에 중복 항목을 남긴다.
    entry = captured["entry"]
    html = _render_as_log_entry(entry)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_log_append", record_only=True)
    return jsonify({"success": True, "entry": entry, "html": html})


@login_required
@erp_edit_required
def api_as_verdict(order_id: int):
    """회차 판정(완결/미결) append. body {verdict, text?}.

    T15 회차 규약 — 판정은 quick-add 가 아니라 이 전용 경로만 만든다(coerce 가 verdict
    유형을 400 으로 거부). 미결 판정이 저장되는 순간 current_as_round 파생값이 1 올라
    이후 기록이 자동으로 다음 회차 스탬프를 받는다(round+1, 별도 상태 없음). 판정의
    정정은 수정/삭제가 아니라 새 판정 append 다(_resolve_as_log_entry 가드와 대칭).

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
    verdict = str(data.get("verdict") or "").strip().lower()
    try:
        # 사유는 선택 — 빈 값 허용이라 _clean_as_log_text(빈 값 400)를 그대로 못 쓴다.
        _guard_as_log_raw_size(data.get("text"))
        text = sanitize_as_content_html(data.get("text"))
        if text and len(text) > AS_LOG_TEXT_MAX:
            raise ValueError("내용이 너무 깁니다.")
        if verdict not in ("resolved", "unresolved"):
            raise ValueError("판정은 완결(resolved)/미결(unresolved)만 허용됩니다.")
    except ValueError as ve:
        return jsonify({"success": False, "message": str(ve)}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    captured: dict[str, Any] = {}

    def _append(sd: Dict[str, Any], _order: Order) -> None:
        """append_verdict_log 가 판정 대상 회차 스탬프·값 검증을 소유한다."""
        case_closed = cycle_status(current_cycle(sd)) == AS_COMPLETED
        captured["entry"] = append_verdict_log(
            sd, verdict=verdict, text=text,
            by=(user.name if user else ""), by_id=(user.id if user else None))
        # 목록 미결 배지도 같이 바꾼다(ASINST-01 §5 — 폰 판정 경로와 같은 도우미).
        # 단 이미 끝난 AS 에 미결을 붙일 때는 배지를 다시 켜지 않는다(끝난 건이 미결 목록에 되살아나지 않게).
        if verdict == "resolved" or not case_closed:
            sync_as_pending_with_verdict(sd, verdict)
        captured["current_round"] = current_as_round(sd)

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_VERDICT,
            command_id="AS_VERDICT", apply=_append, body=data,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_ROUND_VERDICT", user_id, note=verdict, extra={"verdict": verdict})
    entry = captured["entry"]
    html = _render_as_log_entry(entry)  # commit 앞 렌더(append 와 동일 이유)
    db.commit()
    # 판정이 shipment.as_pending 투영을 바꾸므로 분류 토글처럼 출고 family 도 비운다(ASINST-01 §5).
    _invalidate_shipment_asrec_caches("api_as_verdict", record_only=True, shipment=True)
    return jsonify({
        "success": True, "entry": entry, "html": html,
        "current_round": captured["current_round"],
    })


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
        return jsonify({"success": False, "message": "이전 기록은 수정할 수 없습니다."}), 400

    data = request.get_json(silent=True) or {}
    try:
        text = _clean_as_log_text(data.get("text"))
    except ValueError as ve:
        return jsonify({"success": False, "message": str(ve)}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    log = ((order.structured_data or {}).get("shipment") or {}).get("as_log") or []
    _target, perm_err = _resolve_as_log_entry(log, log_id, user, verb="수정")
    if perm_err:
        return jsonify({"success": False, "message": perm_err[0]}), perm_err[1]

    captured: dict[str, Any] = {}

    def _patch(sd: Dict[str, Any], _order: Order) -> None:
        """잠긴 사본에서 항목을 다시 찾아 본문·수정자를 갱신한다(위 검증과 같은 계약)."""
        entries = (sd.get("shipment") or {}).get("as_log") or []
        locked = next((e for e in entries if isinstance(e, dict) and e.get("id") == log_id), None)
        if locked is None:
            raise ValueError("항목을 찾을 수 없습니다.")
        locked["text"] = text
        locked["edited_at"] = now_utc_naive().isoformat()
        locked["edited_by"] = user.name if user else ""
        # 현재 건의 접수 원문을 고치면 화면 상단 "증상"(shipment.as_content)도 따라가야 한다 —
        # 안 그러면 기록은 고쳐졌는데 증상 줄은 처음 문구 그대로 남는다.
        if locked.get("type") == "reception" and locked.get("cycle_id") and (
                locked.get("cycle_id") == current_as_cycle_id(sd)):
            sd["shipment"]["as_content"] = text
        captured["entry"] = locked

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_LOG_PATCH,
            command_id=f"AS_LOG_PATCH:{log_id}", apply=_patch, body=data,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_LOG_UPDATED", user_id, extra={"log_id": str(log_id)})
    entry = captured["entry"]
    html = _render_as_log_entry(entry)  # commit 앞 렌더(append와 동일 이유)
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_log_patch", record_only=True)
    return jsonify({"success": True, "entry": entry, "html": html})


@login_required
@erp_edit_required
def api_as_log_delete(order_id: int, log_id: str):
    """AS 타임라인 항목 소프트 삭제. 작성자 본인 · 관리자 · CS팀 · 회계팀.

    DELETE 메서드·물리 삭제를 쓰지 않는 이유 — as_log 는 AS 분쟁 시 "언제 누가 뭘 했는지"의
    증거라 append-only 가 원칙이다(스펙 §8). 화면과 집계에서만 감추고 원문·작성자·시각은
    sd 에 그대로 남긴다. 감추기는 build_as_timeline_view 한 곳이 담당한다.

    상태축을 건드리지 않으므로 cycle 전이가 아니라 _run_sd_mutation(REV-00)으로 감싼다
    — append·patch 와 같은 계층이다. text 를 만지지 않으므로 sanitize 대상도 아니다.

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
        return jsonify({"success": False, "message": "이전 기록은 삭제할 수 없습니다."}), 400

    user_id = session.get("user_id")
    user = get_user_by_id(user_id)
    log = ((order.structured_data or {}).get("shipment") or {}).get("as_log") or []
    target, perm_err = _resolve_as_log_entry(log, log_id, user, verb="삭제")
    if perm_err:
        return jsonify({"success": False, "message": perm_err[0]}), perm_err[1]
    if target.get("deleted") is True:
        # 멱등: 이미 지운 항목 재요청(연타·뒤늦은 재시도)은 성공으로 흘리고 셀만 다시 준다.
        # mutation 을 돌리지 않으므로 무변경에 REV bump·receipt 를 남기지 않는다.
        return jsonify({
            "success": True,
            "cell_html": _render_as_timeline_cell(order_id, order.structured_data or {}),
        })

    body = request.get_json(silent=True) or {}
    captured: dict[str, Any] = {}

    def _delete(sd: Dict[str, Any], _order: Order) -> None:
        """잠긴 사본에서 항목을 다시 찾아 삭제 플래그만 세운다(위 검증과 같은 계약)."""
        entries = (sd.get("shipment") or {}).get("as_log") or []
        locked = next((e for e in entries if isinstance(e, dict) and e.get("id") == log_id), None)
        if locked is None:
            raise ValueError("항목을 찾을 수 없습니다.")
        locked["deleted"] = True
        locked["deleted_at"] = now_utc_naive().isoformat()
        locked["deleted_by"] = user.name if user else ""
        # 현재 건의 접수 글을 지우면 화면 위 "증상"(shipment.as_content)도 따라가야 한다 — 수정
        # (_patch)과 같은 규칙. 안 그러면 글은 지웠는데 증상 줄 · 출고 표 · 지도에는 옛 글이
        # 그대로 남는다(운영 5687, 2026-11-20). 남은 접수 글이 있으면 그 글, 없으면 빈 값.
        if locked.get("type") == "reception" and locked.get("cycle_id") and (
                locked.get("cycle_id") == current_as_cycle_id(sd)):
            remaining = current_reception_entry(sd)
            sd["shipment"]["as_content"] = str(remaining.get("text") or "") if remaining else ""
        captured["sd"] = sd

    try:
        _run_sd_mutation(
            db, order_id=order_id, actor_user_id=user_id, policy_id=POLICY_AS_LOG_DELETE,
            command_id=f"AS_LOG_DELETE:{log_id}", apply=_delete, body=body,
        )
    except Exception as exc:  # noqa: BLE001
        return _as_error_response(db, exc)

    _audit_as(order, "AS_LOG_DELETED", user_id, extra={"log_id": str(log_id)})
    cell_html = _render_as_timeline_cell(order_id, captured["sd"])  # commit 앞 렌더
    db.commit()
    _invalidate_shipment_asrec_caches("api_as_log_delete", record_only=True)
    return jsonify({"success": True, "cell_html": cell_html})
