"""프리셋을 내주고 저장하는 주소."""

from __future__ import annotations

from typing import Any

from flask import Response, request

from foms.areas.order_extras.service.presets import PresetError, Presets, can_edit, read_presets, save_presets
from foms.core.answers import done, refused
from foms.core.auth import current_user, log_access, login_required
from foms.core.db import get_db
from foms.core.settings import SettingConflictError

__all__ = ["presets_list", "presets_save"]

_CHANGED_BY_OTHER = "다른 분이 먼저 프리셋을 고쳤습니다. 목록을 다시 열어 주세요."


def _shape(presets: Presets) -> dict[str, Any]:
    return {"items": presets.items, "version": presets.version, "can_edit": can_edit(current_user())}


@login_required
def presets_list() -> Response:
    """골라 쓸 프리셋. 주문을 적는 사람은 누구나 본다."""
    return done(_shape(read_presets(get_db())))


@login_required
def presets_save() -> Response | tuple[Response, int]:
    """프리셋 목록을 바꾼다. 관리자만 된다."""
    user = current_user()
    if not can_edit(user):
        return refused("관리자만 프리셋을 고칠 수 있습니다.", 403)
    body = request.get_json(silent=True)
    version = body.get("version") if isinstance(body, dict) else None
    if not isinstance(version, int) or isinstance(version, bool):
        return refused("화면을 새로 고친 뒤 다시 해 주세요.", 400)
    db = get_db()
    try:
        saved = save_presets(db, body.get("items"), version)
        db.commit()
    except PresetError as error:
        db.rollback()
        return refused(str(error), 400)
    except SettingConflictError:
        db.rollback()
        return refused(_CHANGED_BY_OTHER, 409)
    log_access(f"추가 항목 프리셋 저장: {len(saved.items)}개", user.id)
    return done(_shape(saved))
