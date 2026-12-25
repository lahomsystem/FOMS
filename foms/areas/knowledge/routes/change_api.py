"""문장으로 고치기 주소."""

from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.knowledge.service.change.change_request import answer, discard, start
from foms.areas.knowledge.service.change.change_request_apply import apply, revert
from foms.areas.knowledge.service.change.change_request_store import (
    ChangeRequestError,
    STATUS,
    can_use,
    list_page,
    view,
)
from foms.core.db import get_db

logger = logging.getLogger(__name__)
NOT_FOUND = "찾을 수 없습니다."

#: 오류 코드 → 화면 말.
MESSAGES: dict[str, str] = {
    "forbidden": NOT_FOUND,
    "shape": "바뀐 내용은 1자에서 800자 사이로 적어 주세요.",
    "mask": "개인정보 검사에 걸려 보내지 않았습니다. 이름, 전화번호, 주소 같은 개인정보를 빼고 다시 적어 주세요.",
    "off": "하루 비용 한도가 비어 있어 문장으로 고치기가 꺼져 있습니다. 관리자에게 알려 주세요.",
    "state": "지금 상태에서는 할 수 없습니다. 화면을 다시 불러온 뒤 시도해 주세요.",
    "empty": "반영할 항목이 없습니다. 제외한 항목을 다시 포함해 주세요.",
    "db": "저장하지 못했습니다. 잠시 뒤 다시 시도해 주세요.",
}


def _reply(status: int, data: Any, error: Optional[str]) -> tuple[Any, int]:
    """응답 — 사람마다 다르니 캐시하지 않는다."""
    response = jsonify({"success": error is None, "data": data, "error": error})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def _body() -> dict[str, Any]:
    """JSON 본문(객체 아니면 빈 dict)."""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def _run(work: Callable[[Any, Any], Any], *, write: bool) -> tuple[Any, int]:
    """로그인 401 · 쓸 수 없는 사람 404 → 일 → (쓰기면) 커밋. 서비스 오류 · DB 오류면 되돌린다. 읽기 길(묶음 · 목록)도 10분 넘게
    멈춘 분석을 닫으며 커밋한다(그 밖 쓰기 없음)."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _reply(401, None, "로그인이 필요합니다.")
    if can_use(user) is None:
        return _reply(404, None, NOT_FOUND)
    db = get_db()
    try:
        data = work(db, user)
        if write:
            db.commit()
    except ChangeRequestError as exc:
        db.rollback()
        return _reply(STATUS.get(exc.code, 409), {"code": exc.code}, MESSAGES.get(exc.code, MESSAGES["state"]))
    except SQLAlchemyError:
        db.rollback()
        logger.warning("[문장으로 고치기] DB 오류 endpoint=%s", request.endpoint)
        return _reply(500, None, MESSAGES["db"])
    finally:
        if not write:
            db.rollback()
    return _reply(200, data, None)


def brain_change_start() -> tuple[Any, int]:
    """분석 시작(가림 → 묶음 줄 → 분석) — 끝난 묶음 화면 값."""
    text = _body().get("text")
    return _run(lambda db, user: start(db, user, text), write=True)


def brain_change_list() -> tuple[Any, int]:
    """목록(관리자 모두 · 그 밖 내가 넣은 것)."""
    page = request.args.get("page", type=int) or 1
    return _run(lambda db, user: list_page(db, user, page), write=True)  # 멈춘 분석 닫기를 저장한다


def brain_change_view(request_id: int) -> tuple[Any, int]:
    """묶음 화면 값."""
    return _run(lambda db, user: view(db, user, request_id), write=True)  # 멈춘 분석 닫기를 저장한다


def brain_change_answer(request_id: int) -> tuple[Any, int]:
    """되물음에 답 — 같은 묶음 다시 분석."""
    text = _body().get("text")
    return _run(lambda db, user: answer(db, user, request_id, text), write=True)


def brain_change_apply(request_id: int) -> tuple[Any, int]:
    """이대로 고치기(``skip`` = 뺄 줄 번호들)."""
    skip = _body().get("skip")
    return _run(lambda db, user: apply(db, user, request_id, skip=skip), write=True)


def brain_change_discard(request_id: int) -> tuple[Any, int]:
    """버리기(반영 전만)."""
    return _run(lambda db, user: discard(db, user, request_id), write=True)


def brain_change_revert(request_id: int) -> tuple[Any, int]:
    """이 묶음 되돌리기(이 묶음이 반영한 것만)."""
    return _run(lambda db, user: revert(db, user, request_id), write=True)


#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "brain_change_api.brain_change_start": brain_change_start,
    "brain_change_api.brain_change_list": brain_change_list,
    "brain_change_api.brain_change_view": brain_change_view,
    "brain_change_api.brain_change_answer": brain_change_answer,
    "brain_change_api.brain_change_apply": brain_change_apply,
    "brain_change_api.brain_change_discard": brain_change_discard,
    "brain_change_api.brain_change_revert": brain_change_revert,
}
