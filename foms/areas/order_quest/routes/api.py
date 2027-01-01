"""단계 할 일을 읽고 만들고 승인하는 주소."""

from __future__ import annotations

from typing import Any

from flask import jsonify, request, session

from foms.areas.order_quest.service.approve import approve_quest_from_payload, undo_after_crash
from foms.areas.order_quest.service.stage_quest import change_quest_status, create_stage_quest, read_stage_quest
from foms.core.auth import login_required, role_required
from foms.services.error_logging import log_handled_exception

_FAILED = "처리하지 못했습니다. 잠시 뒤 다시 해 주세요."


@login_required
def api_order_quest_get(order_id: int) -> Any:
    """현재 단계의 Quest 조회"""
    try:
        body, status = read_stage_quest(order_id, session.get('username'))
    except Exception:  # noqa: BLE001 — 무엇이 깨지든 화면이 읽을 수 있는 500 으로 답한다
        log_handled_exception()
        body, status = {'success': False, 'message': '승인 상태를 불러오지 못했습니다. 잠시 뒤 다시 해 주세요.'}, 500
    return jsonify(body), status


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_create(order_id: int) -> Any:
    """Quest 생성 (현재 단계 기준)"""
    try:
        body, status = create_stage_quest(
            order_id, _read_payload, session.get('user_id'), session.get('username'))
    except Exception:  # noqa: BLE001 — 무엇이 깨지든 되돌리고 화면이 읽을 수 있는 500 으로 답한다
        body, status = undo_after_crash(_FAILED)
        log_handled_exception()
    return jsonify(body), status


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_approve(order_id):
    """팀별 · 담당자 quest 승인. 본문 · 로그인한 사람 · ``Idempotency-Key`` 머리글을 읽어 본체에 넘긴다.

    본체 :func:`approve_quest_from_payload` 는 승인 대기의 '단계 넘기기' 실행기도 함께 쓴다.
    """
    body, status = approve_quest_from_payload(
        order_id, request.get_json(silent=True) or {}, session.get('user_id'), session.get('username'),
        idempotency_header=request.headers.get("Idempotency-Key"),
    )
    return jsonify(body), status


@login_required
@role_required(['ADMIN', 'MANAGER', 'STAFF'])
def api_order_quest_update_status(order_id: int) -> Any:
    """Quest 상태 수동 업데이트 (OPEN, IN_PROGRESS, COMPLETED)"""
    try:
        body, status = change_quest_status(order_id, _read_payload, session.get('user_id'))
    except Exception:  # noqa: BLE001 — 무엇이 깨지든 되돌리고 화면이 읽을 수 있는 500 으로 답한다
        body, status = undo_after_crash(_FAILED)
        log_handled_exception()
    return jsonify(body), status


def _read_payload() -> Any:
    return request.get_json(silent=True) or {}
