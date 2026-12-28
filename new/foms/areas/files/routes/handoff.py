"""화면이 만든 그림을 잠깐 맡았다가 내려받게 해 주는 주소."""

from __future__ import annotations

import re

from flask import g, jsonify, make_response, request, url_for

from foms.areas.files.service.handoff import MAX_BYTES, PNG_MAGIC, get_image, put_image

_BAD_NAME_RE = re.compile(r'[\\/:*?"<>|%#\x00-\x1f]+')


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _safe_name(raw: str) -> str:
    """파일 이름에 못 쓰는 글자를 빼고 ``.png`` 로 끝나게 한다."""
    stem = _BAD_NAME_RE.sub("_", raw or "").strip(" .")
    stem = re.sub(r"\.png$", "", stem, flags=re.IGNORECASE)[:80].strip(" .")
    return (stem or "이미지") + ".png"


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
    url = url_for("files.api_image_handoff_get", token=token, name=_safe_name(request.args.get("name", "")))
    response = jsonify({"success": True, "data": {"url": url}, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response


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


NEW_VIEWS = {
    "files.api_image_handoff_put": api_image_handoff_put,
    "files.api_image_handoff_get": api_image_handoff_get,
}
