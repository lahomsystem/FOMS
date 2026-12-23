"""태블릿 기존 앱(0.4.2)의 [이미지 저장] — 화면이 만든 PNG 를 맡기고 https 로 받는다(설계서 2026-12-23).

* ``POST /api/image-handoff?name=<파일 이름>`` — 몸은 PNG 바이트 그대로. 받을 주소를 돌려준다.
* ``GET /api/image-handoff/<열쇠>/<파일 이름>`` — 맡긴 본인에게만 내려받기로 보낸다.

앱은 ``Content-Disposition`` 의 한글 이름을 읽지 못해 주소 끝의 이름을 쓴다. 그래서 머리말에는 이름 없이 ``attachment`` 만 싣는다.
몸 크기 상한은 ``foms/platform/request_limits.py`` 의 ``_IMAGE_HANDOFF_CAP``. 쓰기 정책은 매니페스트 두 곳(``ACCOUNT_SELF``).
"""

from __future__ import annotations

import re

from flask import Blueprint, g, jsonify, make_response, request, url_for

from foms.services.image_handoff import MAX_BYTES, PNG_MAGIC, get_image, put_image

image_handoff_bp = Blueprint("image_handoff", __name__, url_prefix="/api/image-handoff")

_BAD_NAME_RE = re.compile(r'[\\/:*?"<>|%#\x00-\x1f]+')


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _safe_name(raw: str) -> str:
    """파일 이름에 못 쓰는 글자를 빼고 ``.png`` 로 끝나게 한다."""
    stem = _BAD_NAME_RE.sub("_", raw or "").strip(" .")
    stem = re.sub(r"\.png$", "", stem, flags=re.IGNORECASE)[:80].strip(" .")
    return (stem or "이미지") + ".png"


@image_handoff_bp.route("", methods=["POST"])
def api_image_handoff_put():
    """PNG 한 장을 10분 동안 맡는다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "LOGIN_REQUIRED", "다시 로그인해 주세요.")
    data = request.get_data(cache=False)
    if len(data) > MAX_BYTES:
        return _fail(413, "TOO_LARGE", "이미지가 너무 커서 저장하지 못했습니다.")
    if not data.startswith(PNG_MAGIC):
        return _fail(400, "NOT_PNG", "이미지 파일이 아니어서 저장하지 못했습니다.")
    token = put_image(user.id, data)
    if token is None:
        return _fail(503, "UNAVAILABLE", "지금은 이미지를 저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.")
    url = url_for("image_handoff.api_image_handoff_get", token=token, name=_safe_name(request.args.get("name", "")))
    response = jsonify({"success": True, "data": {"url": url}, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response


@image_handoff_bp.route("/<token>/<name>", methods=["GET"])
def api_image_handoff_get(token: str, name: str):
    """맡긴 본인에게 PNG 를 내려받기로 보낸다. ``name`` 은 앱이 파일 이름으로 쓴다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "LOGIN_REQUIRED", "다시 로그인해 주세요.")
    data = get_image(user.id, token)
    if data is None:
        return _fail(404, "NOT_FOUND", "시간이 지나 이미지가 지워졌습니다. [이미지 저장]을 다시 눌러 주세요.")
    response = make_response(data)
    response.mimetype = "image/png"
    response.headers["Content-Disposition"] = "attachment"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    return response


__all__ = ["image_handoff_bp"]
