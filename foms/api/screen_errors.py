"""새 코드의 화면 스크립트가 낸 오류를 브라우저에게서 받는다.

단추가 눌리지 않는 것 같은 탈은 서버에 기록이 남지 않는다. ``frontend/shell/screen-errors.ts`` 가 파일 이름과 오류 종류만
알려 오면 서버에서 난 오류와 같은 자리(:mod:`foms.platform.area_return`)에서 센다.
"""
from __future__ import annotations

import re

from flask import Blueprint, Response, jsonify, request

from foms.core.auth import current_user
from foms.platform import area_switch
from foms.platform.area_return import note_on_screen
from foms.platform.new_areas import area_of_script

__all__ = ["screen_errors_bp"]

screen_errors_bp = Blueprint("screen_errors", __name__)

_SCRIPT = re.compile(r"[a-z0-9][a-z0-9-]{0,79}")
#: 프로그램을 잘못 썼을 때 나는 오류.
_KINDS = ("TypeError", "ReferenceError", "RangeError", "SyntaxError")


@screen_errors_bp.route("/api/foms/screen-error", methods=["POST"])
def report() -> tuple[Response, int]:
    """오류 하나를 받는다. 세었는지는 알려 주지 않는다. 화면이 할 일이 없기 때문이다."""
    if current_user() is None:
        return _answer("로그인이 필요합니다.", 401)
    sent = request.get_json(silent=True)
    script, kind = (sent.get("script"), sent.get("kind")) if isinstance(sent, dict) else (None, None)
    if not isinstance(script, str) or not _SCRIPT.fullmatch(script) or kind not in _KINDS:
        return _answer("받을 수 없는 내용입니다.", 400)
    area = area_of_script(script)
    if area is not None and area_switch.uses_new(area):
        note_on_screen(area, kind)
    return _answer(None, 200)


def _answer(error: str | None, status: int) -> tuple[Response, int]:
    return jsonify({"success": error is None, "data": None, "error": error}), status
