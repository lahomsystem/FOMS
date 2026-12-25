"""[수정하기]에서 고친 까닭과 사진을 저장하는 JSON API."""

from __future__ import annotations

import logging
from typing import Any

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.assistant.routes.answers import fail, reply, staff_user
from foms.areas.assistant.schemas.edit.photos import MAX_BYTES
from foms.areas.assistant.service.edit.detail import add_photo, delete_photo, save_detail
from foms.core.db import get_db
from foms.services.datetime_kst import now_kst

logger = logging.getLogger("foms.api.cs_agent_edit_detail")
_TRUE = frozenset({"1", "true", "on", "yes"})


def _run(work: Any) -> tuple[Any, int]:
    """DB 오류는 정한 글로(입력 · 예외 글을 옮기지 않는다)."""
    session = get_db()
    try:
        return reply(work(session))
    except SQLAlchemyError:
        session.rollback()
        logger.warning("[CS 고친 까닭 API] DB 오류 endpoint=%s", request.endpoint)
        return fail(500, "저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요(보낸 글은 그대로예요).")


def cs_agent_edit_detail(turn_id: int) -> tuple[Any, int]:
    """자세한 이유 저장(덮어씀)."""
    user, denied = staff_user()
    if denied:
        return denied
    payload = request.get_json(silent=True)
    detail = payload.get("detail") if isinstance(payload, dict) else None
    return _run(lambda session: save_detail(session, turn_id=turn_id, user=user, detail=detail, now=now_kst()))


def cs_agent_edit_photo_add(turn_id: int) -> tuple[Any, int]:
    """사진 한 장 올리기(multipart ``photo`` + ``no_personal``)."""
    user, denied = staff_user()
    if denied:
        return denied
    upload = request.files.get("photo")
    if upload is None:
        return fail(400, "사진을 골라 주세요.")
    data = upload.stream.read(MAX_BYTES + 1)  # 상한 + 1 바이트까지만 읽는다 — 넘으면 서비스가 크기로 거절
    no_personal = (request.form.get("no_personal") or "").strip().lower() in _TRUE
    return _run(lambda session: add_photo(session, turn_id=turn_id, user=user, data=data, no_personal=no_personal,
                                          now=now_kst()))


def cs_agent_edit_photo_delete(turn_id: int, seq: int) -> tuple[Any, int]:
    """사진 지우기(저장소에서 바로)."""
    user, denied = staff_user()
    if denied:
        return denied
    return _run(lambda session: delete_photo(session, turn_id=turn_id, seq=seq, user=user, now=now_kst()))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "cs_agent_edit_api.cs_agent_edit_detail": cs_agent_edit_detail,
    "cs_agent_edit_api.cs_agent_edit_photo_add": cs_agent_edit_photo_add,
    "cs_agent_edit_api.cs_agent_edit_photo_delete": cs_agent_edit_photo_delete,
}
