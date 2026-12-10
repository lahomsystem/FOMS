"""생산 태블릿 펜 진단 로그 받기 — ``POST /api/production/pen-log`` (2026-12-10).

주소에 ``?pendebug=1`` 을 붙인 태블릿이 펜 획마다 요약 숫자를 묶어 보내면, 서버는 값만 엄격히 검사하고 획마다 로그 한 줄을 남긴다.
DB 에는 쓰지 않는다. 총괄이 Railway 로그에서 ``foms_pen`` 줄을 읽는다.

* 몸 ``{"dev": {...}, "strokes": [{...}, ...]}`` — strokes 는 1~20 개 list, dev 는 없어도 된다.
* 값 검사는 모두 통과해야 한다. 하나라도 어긋나면 400 ``BAD_LOG`` 이고 아무것도 로그에 남기지 않는다. 로그에는 검사를 통과한 값만 쓰고
  받은 몸을 그대로 쓰지 않는다(``foms_rum`` 과 같은 방침).
* 문: 로그인했고 생산 첫 화면을 볼 수 있는 계정(:func:`can_view_production_home`). 한 계정이 1분에 120번을 넘기면 429.
* 몸 크기 상한은 ``foms/platform/request_limits.py`` 의 ``_PEN_LOG_CAP``. 쓰기 정책은 매니페스트 두 곳(``ACCOUNT_SELF``).
"""

from __future__ import annotations

import json
import logging
import math
import re
import time
from typing import Any

from flask import Blueprint, g, jsonify, request

from foms.services.production.home_access import can_view_production_home

production_pen_log_bp = Blueprint("production_pen_log", __name__, url_prefix="/api/production")
_logger = logging.getLogger("foms.pen")

_KEY_RE = re.compile(r"^[a-z]{1,8}$")
_STR_RE = re.compile(r"^[a-z0-9_.-]{1,24}$")
_MAX_KEYS = 40
_MAX_LIST = 64
_MAX_ABS = 1e6
_MAX_STROKES = 20

_RATE_LIMIT = 120
_RATE_WINDOW_SEC = 60.0
_MAX_TRACKED_USERS = 1000
_recent: dict[int, list[float]] = {}  # 계정 번호 → 최근 1분 안에 받은 시각들(프로세스 안)


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _num(value: Any) -> int | float | None:
    """bool 이 아닌 유한한 수(|v| ≤ 1e6)면 로그용으로 줄인 값, 아니면 None. float 는 소수 셋째 자리까지."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if abs(value) > _MAX_ABS:
        return None
    return round(value, 3) if isinstance(value, float) else value


def _clean_value(value: Any) -> tuple[bool, Any]:
    """값 하나 검사 — (통과 여부, 로그에 쓸 값). 수 · 수 list(≤64) · 짧은 영문 글만 통과한다."""
    if isinstance(value, str):
        return (True, value) if _STR_RE.match(value) else (False, None)
    if isinstance(value, list):
        if len(value) > _MAX_LIST:
            return False, None
        cleaned = [_num(item) for item in value]
        return (False, None) if any(item is None for item in cleaned) else (True, cleaned)
    number = _num(value)
    return (False, None) if number is None else (True, number)


def _clean_map(raw: Any) -> dict[str, Any] | None:
    """dev · stroke 한 칸 검사 — 통과하면 줄인 dict, 어긋나면 None."""
    if not isinstance(raw, dict) or len(raw) > _MAX_KEYS:
        return None
    out: dict[str, Any] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not _KEY_RE.match(key):
            return None
        ok, cleaned = _clean_value(value)
        if not ok:
            return None
        out[key] = cleaned
    return out


def _clean_body(payload: Any) -> tuple[dict[str, Any], list[dict[str, Any]]] | None:
    """몸 전체 검사 — 통과하면 (dev, strokes), 하나라도 어긋나면 None."""
    if not isinstance(payload, dict):
        return None
    strokes = payload.get("strokes")
    if not isinstance(strokes, list) or not 1 <= len(strokes) <= _MAX_STROKES:
        return None
    dev = _clean_map(payload.get("dev") if payload.get("dev") is not None else {})
    cleaned = [_clean_map(item) for item in strokes]
    if dev is None or any(item is None for item in cleaned):
        return None
    return dev, cleaned


def _too_many(user_id: int) -> bool:
    """한 계정이 1분에 120번을 넘게 보냈으면 True(이번 요청도 센다). 계정 1000 개를 넘으면 표를 비운다."""
    now = time.monotonic()
    if user_id not in _recent and len(_recent) >= _MAX_TRACKED_USERS:
        _recent.clear()
    hits = [t for t in _recent.get(user_id, ()) if now - t < _RATE_WINDOW_SEC]
    hits.append(now)
    _recent[user_id] = hits
    return len(hits) > _RATE_LIMIT


@production_pen_log_bp.route("/pen-log", methods=["POST"])
def api_production_pen_log():
    """펜 진단 묶음 받기 — 검사만 하고 획마다 ``foms_pen`` 로그 한 줄."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "LOGIN_REQUIRED", "다시 로그인해 주세요.")
    if not can_view_production_home(user):
        return _fail(403, "FORBIDDEN", "생산 화면을 볼 수 있는 직원만 보낼 수 있어요.")
    if _too_many(user.id):
        return _fail(429, "TOO_MANY", "너무 자주 보냈어요. 잠시 뒤 다시 보내 주세요.")
    body = _clean_body(request.get_json(silent=True))
    if body is None:
        return _fail(400, "BAD_LOG", "보낸 값이 올바르지 않아요.")
    dev, strokes = body
    for stroke in strokes:
        _logger.info(json.dumps({"event": "foms_pen", "user": user.id, "dev": dev, "s": stroke},
                                ensure_ascii=False, separators=(",", ":")))
    response = jsonify({"success": True, "data": {"n": len(strokes)}, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response


__all__ = ["api_production_pen_log", "production_pen_log_bp"]
