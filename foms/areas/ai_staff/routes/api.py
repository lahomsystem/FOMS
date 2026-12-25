"""AI 직원 JSON API."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.ai_staff.service.ask_eval import ask_eval_view
from foms.areas.ai_staff.service.evals.base import FAILED, begin_run, enqueue_run, save_eval_settings, update_run
from foms.areas.ai_staff.service.evals.grow import grow_act, grow_view
from foms.areas.ai_staff.service.evals.marks import queue_view, save_mark
from foms.areas.ai_staff.service.evals.repeat import fix_set
from foms.areas.ai_staff.service.evals.settings import EvalError
from foms.areas.ai_staff.service.evals.view import eval_view
from foms.areas.ai_staff.service.instructions import instructions_view
from foms.areas.ai_staff.service.levels import LevelError, save_levels
from foms.areas.ai_staff.service.views import staff_detail, staff_list, staff_viewer
from foms.core.db import get_db
from foms.core.settings import SettingConflictError
from foms.services.datetime_kst import now_utc_naive
from foms.services.graft_flags import enabled

logger = logging.getLogger("foms.api.ai_staff")
#: 저장이 안 된 오류. 설정 줄을 처음 만드는 순간이 겹쳐도 같은 답을 준다.
_SAVE_ERRORS = (SQLAlchemyError, SettingConflictError)
_NOT_FOUND = "찾을 수 없습니다."
_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤에 다시 시도해 주세요."
_QUEUE_DOWN = "지금은 시험을 시작할 수 없습니다. 잠시 뒤에 다시 시도해 주세요."

#: 평가 거절 코드 → 답 상태(꼴 틀림 400 · 설정 0 · 도는 중 · 채점 없음 · 오늘 다 함 409). ADMIN 아님은 404 로 따로 간다.
_EVAL_STATUS = {"EVAL_SHAPE": 400, "EVAL_NO_CAP": 409, "EVAL_NO_SIZE": 409, "EVAL_BUSY": 409, "EVAL_MARK_SHAPE": 400,
                "EVAL_MARK_GONE": 409, "EVAL_MARK_LIMIT": 409, "EVAL_GROW_GONE": 409, "EVAL_ADDED_FULL": 409}


def _reply(status: int, data: Any, error: Optional[str]) -> tuple[Any, int]:
    """답 — 사람마다 보이는 것이 달라 캐시하지 않는다."""
    response = jsonify({"success": error is None, "data": data, "error": error})
    response.headers["Cache-Control"] = "private, no-store"
    return response, status


def _viewer() -> tuple[Any, Any, Optional[tuple[Any, int]]]:
    """로그인 안 함 401 · 열 수 없는 사람 404 · 열 수 있으면 (사용자, Viewer, None)."""
    user = getattr(g, "current_user", None)
    if user is None:
        return None, None, _reply(401, None, "로그인이 필요합니다.")
    viewer = staff_viewer(user)
    if viewer is None:
        return None, None, _reply(404, None, _NOT_FOUND)
    return user, viewer, None


def ai_staff_list() -> tuple[Any, int]:
    """왼쪽 목록 — 직원 다섯 · 수준 꼬리표."""
    _user, viewer, denied = _viewer()
    if denied:
        return denied
    db = get_db()
    try:
        data = staff_list(db, viewer)
    finally:
        db.rollback()  # 읽기만
    return _reply(200, data, None)


def ai_staff_detail(key: str) -> tuple[Any, int]:
    """직원 하나 자세히(모르는 열쇠는 404). 상담 AI · 물어보기 답에는 'AI 시험' 칸 값(``evals``)을 더한다."""
    user, viewer, denied = _viewer()
    if denied:
        return denied
    db = get_db()
    now = now_utc_naive()
    try:
        data = staff_detail(db, viewer, key, now)
        if data is not None and data["key"] == "cs":
            data["evals"] = eval_view(db, viewer, now=now, erp=enabled("erp_read", user))
        elif data is not None and data["key"] == "ask":
            data["evals"] = ask_eval_view(db)
    finally:
        db.rollback()  # 읽기만
    return _reply(200, data, None) if data is not None else _reply(404, None, _NOT_FOUND)


def ai_staff_instructions(key: str) -> tuple[Any, int]:
    """지시문 보기(ADMIN 만 · 읽기만 — D233). 화면을 못 여는 사람 · ADMIN 아님 · 모르는 열쇠는 404."""
    _user, denied = _admin_only()
    if denied:
        return denied
    db = get_db()
    try:
        data = instructions_view(db, key)
    finally:
        db.rollback()  # 읽기만
    return _reply(200, data, None) if data is not None else _reply(404, None, _NOT_FOUND)


def ai_staff_levels() -> tuple[Any, int]:
    """수준 표 고치기 — 본문 ``{"levels": {"<직원>": {"<할 일>": 0 ~ 2}}}``(ADMIN 만)."""
    user, viewer, denied = _viewer()
    if denied:
        return denied
    if not viewer.is_admin:
        return _reply(404, None, _NOT_FOUND)
    payload = request.get_json(silent=True)
    db = get_db()
    try:
        data = save_levels(db, user, payload if isinstance(payload, dict) else {})
        db.commit()
    except LevelError as exc:
        db.rollback()
        if exc.code == "LEVEL_FORBIDDEN":
            return _reply(404, None, _NOT_FOUND)
        return _reply(400, {"code": exc.code, "fields": list(exc.fields)}, exc.message)
    except _SAVE_ERRORS:
        db.rollback()
        logger.warning("[AI-STAFF] 수준 저장 DB 오류")
        return _reply(500, None, _SAVE_FAILED)
    return _reply(200, data, None)


def _admin_only() -> tuple[Any, Optional[tuple[Any, int]]]:
    """평가 쓰기 길 — 로그인 안 함 401 · 화면을 못 여는 사람 · ADMIN 아님 404 · 아니면 (사용자, None)."""
    user, viewer, denied = _viewer()
    if denied:
        return None, denied
    if not viewer.is_admin:
        return None, _reply(404, None, _NOT_FOUND)
    return user, None


def _eval_refused(exc: EvalError) -> tuple[Any, int]:
    """평가 거절 → 답(ADMIN 아님 404 · 꼴 틀림 400 · 설정 0 · 도는 중 409 — 글은 코드가 정한 말)."""
    if exc.code not in _EVAL_STATUS:
        return _reply(404, None, _NOT_FOUND)
    return _reply(_EVAL_STATUS[exc.code], {"code": exc.code, "fields": list(exc.fields)}, exc.message)


def ai_staff_evals_run() -> tuple[Any, int]:
    """[시험 다시 돌리기](ADMIN 만) — '줄 섬' 한 줄을 적고 WORKER 줄에 넣는다. 202 ``{"run": 번호}``."""
    user, denied = _admin_only()
    if denied:
        return denied
    db = get_db()
    try:
        run = begin_run(db, user, now_utc_naive())
        db.commit()
    except EvalError as exc:
        db.rollback()
        return _eval_refused(exc)
    except _SAVE_ERRORS:
        db.rollback()
        logger.warning("[AI-STAFF] 시험 돌리기 DB 오류")
        return _reply(500, None, _SAVE_FAILED)
    if enqueue_run(run["id"]):
        return _reply(202, {"run": run["id"]}, None)
    _release_queued(db, run["id"])
    return _reply(503, {"code": "EVAL_QUEUE"}, _QUEUE_DOWN)


def _release_queued(db: Any, run_id: int) -> None:
    """큐 넣기 실패 뒤 — 남은 '줄 섬'을 '실패'로 풀어 단추를 막지 않게 한다. DB 가 못 받으면 되돌리고 로그만 남긴다
    (그 줄은 :data:`foms.areas.ai_staff.service.evals.base.STALE_AFTER` 뒤 저절로 풀린다)."""
    try:
        update_run(db, run_id, now_utc_naive(), status=FAILED, code="queue_unavailable")
        db.commit()
    except _SAVE_ERRORS:
        db.rollback()
        logger.warning("[AI-STAFF] 시험 줄 풀기 DB 오류 run=%s", run_id)


def ai_staff_evals_settings() -> tuple[Any, int]:
    """평가 설정 저장(ADMIN 만) — 본문 ``{"cap_usd"?, "past_size"?, "risk_size"?, "past_target_pct"?, "repeats"?}``(적은 칸만)."""
    user, denied = _admin_only()
    if denied:
        return denied
    payload = request.get_json(silent=True)
    db = get_db()
    try:
        data = save_eval_settings(db, user, payload if isinstance(payload, dict) else {})
        db.commit()
    except EvalError as exc:
        db.rollback()
        return _eval_refused(exc)
    except _SAVE_ERRORS:
        db.rollback()
        logger.warning("[AI-STAFF] 시험 설정 저장 DB 오류")
        return _reply(500, None, _SAVE_FAILED)
    return _reply(200, data, None)


def ai_staff_evals_fix_set() -> tuple[Any, int]:
    """[지금 문제로 고정] · [고정 풀기](ADMIN 만) — 본문 없음(고정) · ``{"clear": true}``(풀기) · ``{"exclude": [번호]}`` · ``{"include": [번호]}``(뺄 문제). 저장 뒤 설정 값."""
    user, denied = _admin_only()
    if denied:
        return denied
    payload = request.get_json(silent=True)
    db = get_db()
    try:
        data = fix_set(db, user, payload if payload is not None else {}, now_utc_naive())
        db.commit()
    except EvalError as exc:
        db.rollback()
        return _eval_refused(exc)
    except _SAVE_ERRORS:
        db.rollback()
        logger.warning("[AI-STAFF] 시험 문제 고정 DB 오류")
        return _reply(500, None, _SAVE_FAILED)
    return _reply(200, data, None)


def ai_staff_evals_marks() -> tuple[Any, int]:
    """오늘 채점할 차례(ADMIN 만 · 읽기만) — ``{"items", "graded_today", "left", "limit", "fail_kinds"}``."""
    user, denied = _admin_only()
    if denied:
        return denied
    db = get_db()
    try:
        data = queue_view(db, user, now_utc_naive())
    except EvalError as exc:
        return _eval_refused(exc)
    finally:
        db.rollback()  # 읽기만
    return _reply(200, data, None)


def ai_staff_evals_mark_save() -> tuple[Any, int]:
    """채점 하나 저장(ADMIN 만) — 본문 ``{"mark", "answer", "fail_kind"?}``. ``{"graded_today", "left"}``."""
    user, denied = _admin_only()
    if denied:
        return denied
    payload = request.get_json(silent=True)
    db = get_db()
    try:
        data = save_mark(db, user, payload if isinstance(payload, dict) else {}, now_utc_naive())
        db.commit()
    except EvalError as exc:
        db.rollback()
        return _eval_refused(exc)
    except _SAVE_ERRORS:
        db.rollback()
        logger.warning("[AI-STAFF] 시험 채점 저장 DB 오류")
        return _reply(500, None, _SAVE_FAILED)
    return _reply(200, data, None)


def ai_staff_evals_grow() -> tuple[Any, int]:
    """시험에 넣을지 여쭐 고친 답 후보 · 덧붙인 문제(ADMIN 만 · 읽기만) — ``{"pending", "added", "added_cap"}``."""
    user, denied = _admin_only()
    if denied:
        return denied
    db = get_db()
    try:
        data = grow_view(db, user)
    except EvalError as exc:
        return _eval_refused(exc)
    finally:
        db.rollback()  # 읽기만
    return _reply(200, data, None)


def ai_staff_evals_grow_save() -> tuple[Any, int]:
    """후보 하나 정하기(ADMIN 만) — 본문 ``{"id", "action": "approve" | "reject" | "remove"}``. ``{"id", "state"}``."""
    user, denied = _admin_only()
    if denied:
        return denied
    payload = request.get_json(silent=True)
    db = get_db()
    try:
        data = grow_act(db, user, payload)
        db.commit()
    except EvalError as exc:
        db.rollback()
        return _eval_refused(exc)
    except _SAVE_ERRORS:
        db.rollback()
        logger.warning("[AI-STAFF] 시험 문제 후보 저장 DB 오류")
        return _reply(500, None, _SAVE_FAILED)
    return _reply(200, data, None)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "ai_staff_api.ai_staff_list": ai_staff_list,
    "ai_staff_api.ai_staff_detail": ai_staff_detail,
    "ai_staff_api.ai_staff_instructions": ai_staff_instructions,
    "ai_staff_api.ai_staff_levels": ai_staff_levels,
    "ai_staff_api.ai_staff_evals_run": ai_staff_evals_run,
    "ai_staff_api.ai_staff_evals_settings": ai_staff_evals_settings,
    "ai_staff_api.ai_staff_evals_fix_set": ai_staff_evals_fix_set,
    "ai_staff_api.ai_staff_evals_marks": ai_staff_evals_marks,
    "ai_staff_api.ai_staff_evals_mark_save": ai_staff_evals_mark_save,
    "ai_staff_api.ai_staff_evals_grow": ai_staff_evals_grow,
    "ai_staff_api.ai_staff_evals_grow_save": ai_staff_evals_grow_save,
}
