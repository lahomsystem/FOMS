"""알림톡 · 채널톡을 미리 보고 보내는 주소."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Any

from flask import jsonify, request, session

from foms.areas.order_new.queries.send import load_draft
from foms.areas.order_new.service.drafts import SEND_KIND_ALIMTALK, SEND_KIND_CHANNEL_MEASURE
from foms.areas.order_new.service.send import (
    SEND_ROLES,
    draft_partner_load_date,
    draft_structured,
    answer_envelope,
    last_entry,
    push_draft_to_measure_room,
    send_draft_alimtalk,
)
from foms.core.auth import login_required, role_required
from foms.services.channel_client import is_configured as channel_is_configured
from foms.services.channel_draft_push import collect_draft_measure_files
from foms.services.channel_measure_message import build_measure_push_text
from foms.services.feature_flags import wizard_new_order_enabled
from foms.services.kakao_alimtalk import (
    draft_ineligible_reason,
    is_configured as alimtalk_is_configured,
    render_preview,
)
from models import OrderDraft


def _user_id() -> int | None:
    """세션의 로그인 사용자 id(없으면 ``None``)."""
    raw = session.get("user_id")
    return int(raw) if raw is not None else None


def _require_wizard() -> tuple[Any, int] | None:
    """새 주문 마법사가 꺼져 있으면 거절한다(초안 주소와 같은 기준)."""
    if not wizard_new_order_enabled(_user_id()):
        return jsonify({"success": False, "data": None, "error": "WIZARD_DISABLED"}), 403
    return None


def _reply(answer: tuple[dict[str, Any], int]) -> tuple[Any, int]:
    body, status = answer
    return jsonify(body), status


def _json_body() -> Any:
    return request.get_json(silent=True) or {}


def _signed_in(view: Callable[[int], tuple[dict[str, Any], int]]) -> Callable[[], tuple[Any, int]]:
    """마법사가 켜졌는지 · 로그인했는지를 차례로 보고, 맞으면 사람 번호를 넘긴다."""
    @wraps(view)
    def checked() -> tuple[Any, int]:
        blocked = _require_wizard()
        if blocked is not None:
            return blocked
        uid = _user_id()
        if uid is None:
            return _reply(answer_envelope(None, "unauthorized", 401))
        return _reply(view(uid))
    return checked


def _preview(uid: int, describe: Callable[[OrderDraft], dict[str, Any]]) -> tuple[dict[str, Any], int]:
    """주소에 적힌 내 초안을 찾아 미리보기를 만든다."""
    row = load_draft(request.args.get("draft_key") or "", uid)
    if row is None:
        return answer_envelope(None, "draft_not_found", 404)
    return answer_envelope(describe(row), None)


def _alimtalk_preview(row: OrderDraft) -> dict[str, Any]:
    sd = draft_structured(row)
    reason = draft_ineligible_reason(sd)
    return {
        "text": render_preview(sd),
        "eligible": reason is None,
        "ineligible_reason": reason,
        "last": last_entry(row, SEND_KIND_ALIMTALK),
        "configured": alimtalk_is_configured(),
    }


def _push_preview(row: OrderDraft) -> dict[str, Any]:
    return {
        "text": build_measure_push_text(draft_structured(row), load_date=draft_partner_load_date(row)),
        "files_count": len(collect_draft_measure_files(row.payload)),
        "last": last_entry(row, SEND_KIND_CHANNEL_MEASURE),
        "configured": channel_is_configured(),
    }


@login_required
@role_required(SEND_ROLES)
@_signed_in
def api_draft_alimtalk_preview(uid: int) -> tuple[dict[str, Any], int]:
    """초안 알림톡 미리보기(서버가 만든 글 · 보낼 수 있는지 · 마지막 이력).

    Returns:
        ``data = {'text', 'eligible', 'ineligible_reason', 'last', 'configured'}``.
        보낼 수 없어도 까닭을 확인할 수 있게 ``text`` 를 함께 준다(주문에서 볼 때와 같다).
    """
    return _preview(uid, _alimtalk_preview)


@login_required
@role_required(SEND_ROLES)
@_signed_in
def api_draft_alimtalk_send(uid: int) -> tuple[dict[str, Any], int]:
    """초안 알림톡 보내기(요청 본문에서 ``draft_key`` 만 읽는다).

    Returns:
        ``data = {'sent', 'error', 'message_id', 'last'}``. 보내지 못하면
        200 + ``error`` 코드다. 서버 미설정 503, 초안 없음 404, 중복 요청 409.
    """
    return send_draft_alimtalk(uid, _json_body())


@login_required
@role_required(SEND_ROLES)
@_signed_in
def api_draft_channel_push_preview(uid: int) -> tuple[dict[str, Any], int]:
    """초안 실측방 채널톡 미리보기(서버가 만든 글 · 첨부 수 · 마지막 이력).

    Returns:
        ``data = {'text', 'files_count', 'last', 'configured'}``.
    """
    return _preview(uid, _push_preview)


@login_required
@role_required(SEND_ROLES)
@_signed_in
def api_draft_channel_push_send(uid: int) -> tuple[dict[str, Any], int]:
    """초안을 채널톡 실측방으로 보내기(글과 첨부 모두 서버가 저장된 초안으로 다시 만든다).

    Returns:
        보냈으면 ``data = {'sent', 'files_count', 'last'}``. 못 보내면 까닭에 맞는
        상태 번호 + ``error``. 초안 없음 404, 다시 보낼 때 메모 누락 400, 중복 요청 409.
    """
    return push_draft_to_measure_room(uid, _json_body())
