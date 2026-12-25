"""AI 상담 초안 [보내기] · [수정하기] JSON API."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.assistant.routes.answers import fail, no_store, reply, staff_user
from foms.areas.assistant.service.send.flow import (
    SendRequest,
    discard_turn,
    reconcile_one,
    request_rewrite,
    send_turn,
    turn_status,
)
from foms.core.db import get_db
from foms.persistence.main.models import CsAgentTurn
from foms.services.datetime_kst import now_kst

logger = logging.getLogger("foms.api.cs_agent_send")


def _user() -> tuple[Optional[int], Optional[tuple[Any, int]]]:
    """권한 있는 사용자면 (id, None), 아니면 (None, 401 · 403 응답). id 는 커밋 전에 꺼내 둔다."""
    user, denied = staff_user()
    if denied:
        return None, denied
    return int(user.id), None


def _body() -> dict[str, Any]:
    """JSON 본문(객체가 아니면 빈 dict)."""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def _run(work: Any) -> tuple[Any, int]:
    """DB 오류는 정한 글로(입력 · 예외 글을 옮기지 않는다)."""
    session = get_db()
    try:
        return reply(work(session))
    except SQLAlchemyError:
        session.rollback()
        logger.warning("[CS 보내기 API] DB 오류 endpoint=%s", request.endpoint)
        return fail(500, "저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.")


def cs_agent_send(turn_id: int) -> tuple[Any, int]:
    """[보내기] — 그대로 · 고친 글."""
    user_id, denied = _user()
    if denied:
        return denied
    body = _body()
    req = SendRequest(turn_id=turn_id, user_id=user_id, token=body.get("token"), mode=body.get("mode") or "as_is",
                      text=body.get("text"), edit_reason=body.get("edit_reason"), confirm=body.get("confirm"),
                      shown_ms=body.get("shown_ms"))
    return _run(lambda session: send_turn(session, req, secret_key=current_app.secret_key, now=now_kst()))


def cs_agent_discard(turn_id: int) -> tuple[Any, int]:
    """[버리기] — 끝난 꼴 '버림'."""
    user_id, denied = _user()
    if denied:
        return denied
    token = _body().get("token")
    return _run(lambda session: discard_turn(session, turn_id=turn_id, user_id=user_id, token=token,
                                             secret_key=current_app.secret_key, now=now_kst()))


def cs_agent_rewrite(turn_id: int) -> tuple[Any, int]:
    """'고칠 말' — AI 다시 쓰기 요청(빠른 길이 받는다)."""
    user_id, denied = _user()
    if denied:
        return denied
    body = _body()
    return _run(lambda session: request_rewrite(session, turn_id=turn_id, user_id=user_id, token=body.get("token"),
                                                note=body.get("note"), secret_key=current_app.secret_key,
                                                now=now_kst()))


def cs_agent_reconcile(turn_id: int) -> tuple[Any, int]:
    """결과 모름 맞추기(보내기 화면 다시 열기)."""
    user_id, denied = _user()
    if denied:
        return denied
    token = _body().get("token")
    return _run(lambda session: reconcile_one(session, turn_id=turn_id, user_id=user_id, token=token,
                                              secret_key=current_app.secret_key, now=now_kst()))


def cs_agent_status(turn_id: int) -> tuple[Any, int]:
    """상태 코드만(읽기) — 다시 쓰기를 기다리는 화면이 메모가 바뀌었는지 본다."""
    _user_id, denied = _user()
    if denied:
        return denied
    session = get_db()
    row = session.get(CsAgentTurn, int(turn_id))
    data = turn_status(row) if row is not None else None
    session.rollback()
    if data is None:
        return fail(404, "초안을 찾지 못했어요.")
    return no_store(jsonify({"success": True, "data": data, "error": None})), 200


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "cs_agent_send_api.cs_agent_send": cs_agent_send,
    "cs_agent_send_api.cs_agent_discard": cs_agent_discard,
    "cs_agent_send_api.cs_agent_rewrite": cs_agent_rewrite,
    "cs_agent_send_api.cs_agent_reconcile": cs_agent_reconcile,
    "cs_agent_send_api.cs_agent_status": cs_agent_status,
}
