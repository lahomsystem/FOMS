"""자재 주소가 함께 쓰는 답 꼴과 저장 순서. 거절이나 오류가 나면 저장하던 것을 모두 되돌린다."""

from __future__ import annotations

from typing import Any, Callable

from flask import abort, g, jsonify
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from foms.areas.production_base.service import materials
from foms.areas.production_base.service.materials import MaterialRefusal
from foms.areas.production_base.service.write_access import can_write_production
from foms.areas.production_materials.schemas.materials import SAVE_FAILED
from foms.core.db import get_db
from foms.services.error_logging import log_handled_exception


def ok_answer(data: Any):
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def fail_answer(refusal: MaterialRefusal):
    return jsonify({"success": False, "data": {"code": refusal.code}, "error": refusal.message}), refusal.status


def fail_answer_plain(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def signed_in_user() -> Any:
    """스위치(꺼짐 = 없는 길과 같은 404) → 로그인한 사람(없으면 None)."""
    if not materials.enabled():
        abort(404)
    return getattr(g, "current_user", None)


def write_answer(handler: Callable[[Any, Any], Any]):
    """쓰기 한 번 — 스위치 · 로그인 · 쓰기 문(몸 읽기보다 먼저) → 한 tx(거절 · 겹침 · DB 오류는 되감는다)."""
    user = signed_in_user()
    if user is None:
        return fail_answer_plain(401, "AUTH_REQUIRED", "로그인이 필요해요.")
    if not can_write_production(user):
        return fail_answer(MaterialRefusal("FORBIDDEN"))
    db = get_db()
    try:
        data = handler(db, user)
        db.commit()
    except MaterialRefusal as refusal:
        db.rollback()
        return fail_answer(refusal)
    except IntegrityError:  # 같은 이름이 동시에 두 번(잠금 없는 레인) — 나중 것이 졌다
        db.rollback()
        return fail_answer(MaterialRefusal("NAME_DUPLICATE"))
    except SQLAlchemyError:
        db.rollback()
        log_handled_exception("자재 저장")
        return fail_answer_plain(500, "SAVE_FAILED", SAVE_FAILED)
    return ok_answer(data)
