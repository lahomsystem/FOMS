"""생산 태블릿 펜 점 단위 녹화 받기 — ``/api/production/pen-rec`` (2026-12-20).

정해 둔 계정이 태블릿에서 펜 점을 그대로 녹화해 조각(gzip + base64)으로 보내면, 서버는 값만 엄격히 검사하고 받은 gz 를 그대로 R2 비공개에 둔다.
DB 에는 쓰지 않는다. 설계서 ``docs/specs/2026-12-20-tablet-pen-raw-recording_SPEC.md`` 의 '약속'을 따른다.

* ``GET /pen-rec/state`` — ``{allowed, until}``. 이 계정이 녹화해도 되는지 화면이 묻는 길.
* ``POST /pen-rec`` — 몸 ``{sid, seq, total, rows, dev, gz}``. 검사가 하나라도 어긋나면 400 ``BAD_REC`` 이고 아무것도 쓰지 않는다.
* 허용: 로그인 · 생산 첫 화면을 볼 수 있음(:func:`can_view_production_home`) · 계정 번호가 환경변수 ``FOMS_PEN_REC_USER_IDS``
  (쉼표 목록, 비면 아무도 못 씀) 안 · 오늘(KST)이 끝 날짜 ``_END_DATE`` 이전. 한 계정이 1분에 60번을 넘기면 429.
* 풀린 크기는 1 MiB 를 넘을 수 없다(조금씩 풀며 끊는다). 줄은 ``줄 종류 글자 + 정수`` 만 통과한다.
* 저장 ``diag/pen-rec/<KST 날짜>/<계정>-<sid>/<seq 3자리>.csv.gz``. 첫 조각(seq 0)이면 30일 지난 날짜 폴더를 지운다(실패해도 받기는 성공).
* 몸 크기 상한은 ``foms/platform/request_limits.py`` 의 ``_PEN_REC_CAP``. 쓰기 정책은 매니페스트 두 곳(``ACCOUNT_SELF``).
"""

from __future__ import annotations

import base64
import binascii
import logging
import os
import re
import time
import zlib
from datetime import date, timedelta

from flask import Blueprint, g, jsonify, request

from foms.services.datetime_kst import get_today_kst
from foms.services.production.home_access import can_view_production_home
from foms.services.storage import get_storage

production_pen_rec_bp = Blueprint("production_pen_rec", __name__, url_prefix="/api/production")
_logger = logging.getLogger("foms.pen_rec")

_END_DATE = date(2027, 1, 31)  # 이 날까지만 녹화를 받는다
_ENV_USERS = "FOMS_PEN_REC_USER_IDS"
_KEEP_DAYS = 30
_CLEAN_SCAN_DAYS = 37  # 31~37일 전 7일만 본다 — 첫 조각 응답을 늦추지 않게(녹화는 드물게만 함)

_SID_RE = re.compile(r"^[a-z0-9]{12}$")
_DEV_RE = re.compile(r"^[a-z0-9_.-]{1,24}$")
_LINE_RE = re.compile(r"^[A-Z](,-?[0-9]{1,12}){0,40}$")
_MAX_SEQ = 39
_MAX_TOTAL = 40
_MAX_ROWS = 40000
_MAX_UNZIPPED = 1024 * 1024

_RATE_LIMIT = 60
_RATE_WINDOW_SEC = 60.0
_MAX_TRACKED_USERS = 1000
_recent: dict[int, list[float]] = {}  # 계정 번호 → 최근 1분 안에 받은 시각들(프로세스 안)


def _fail(status: int, code: str, message: str):
    return jsonify({"success": False, "data": {"code": code}, "error": message}), status


def _allowed_ids() -> set[int]:
    """환경변수 목록에서 허용 계정 번호를 읽는다. 비었거나 숫자가 아닌 칸은 건너뛴다."""
    ids: set[int] = set()
    for part in (os.environ.get(_ENV_USERS) or "").split(","):
        part = part.strip()
        if part.isdigit():
            ids.add(int(part))
    return ids


def _is_allowed(user) -> bool:
    """생산 첫 화면을 볼 수 있고 · 목록에 있고 · 끝 날짜 전이면 True."""
    if not can_view_production_home(user):
        return False
    return user.id in _allowed_ids() and get_today_kst() <= _END_DATE


def _too_many(user_id: int) -> bool:
    """한 계정이 1분에 60번을 넘게 보냈으면 True(이번 요청도 센다). 계정 1000 개를 넘으면 표를 비운다."""
    now = time.monotonic()
    if user_id not in _recent and len(_recent) >= _MAX_TRACKED_USERS:
        _recent.clear()
    hits = [t for t in _recent.get(user_id, ()) if now - t < _RATE_WINDOW_SEC]
    hits.append(now)
    _recent[user_id] = hits
    return len(hits) > _RATE_LIMIT


def _int_in(value, low: int, high: int) -> int | None:
    """bool 이 아닌 정수가 low~high 안이면 그 값, 아니면 None."""
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        return None
    return value


def _unzip_limited(raw: bytes) -> bytes | None:
    """gzip 을 풀되 풀린 크기가 1 MiB 를 넘으면 None(폭탄 막기). 끝까지 다 안 풀리거나 뒤에 다른 바이트(두 번째 gzip 덩어리 등)가 붙어도 None."""
    decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        out = decoder.decompress(raw, _MAX_UNZIPPED + 1)
        if len(out) > _MAX_UNZIPPED or decoder.unconsumed_tail:
            return None
        out += decoder.flush()
    except zlib.error:
        return None
    if len(out) > _MAX_UNZIPPED or not decoder.eof or decoder.unused_data:
        return None
    return out


def _lines_ok(text: bytes) -> bool:
    """ASCII 글이고 비지 않은 줄이 모두 ``줄 종류 글자 + 정수`` 모양이면 True."""
    try:
        decoded = text.decode("ascii")
    except UnicodeDecodeError:
        return False
    return all(_LINE_RE.fullmatch(line) for line in decoded.split("\n") if line)


def _clean_body(payload) -> tuple[str, int, int, int, bytes] | None:
    """몸 전체 검사 — 통과하면 (sid, seq, total, rows, 받은 gz 바이트), 하나라도 어긋나면 None."""
    if not isinstance(payload, dict):
        return None
    sid, dev, gz = payload.get("sid"), payload.get("dev"), payload.get("gz")
    seq, total = _int_in(payload.get("seq"), 0, _MAX_SEQ), _int_in(payload.get("total"), 1, _MAX_TOTAL)
    rows = _int_in(payload.get("rows"), 0, _MAX_ROWS)
    if not (isinstance(sid, str) and _SID_RE.fullmatch(sid) and isinstance(dev, str) and _DEV_RE.fullmatch(dev)):
        return None
    if seq is None or total is None or rows is None or seq >= total or not isinstance(gz, str):
        return None
    try:
        raw = base64.b64decode(gz, validate=True)
    except (binascii.Error, ValueError):
        return None
    text = _unzip_limited(raw)
    if text is None or not _lines_ok(text):
        return None
    return sid, seq, total, rows, raw


def _clean_old_folders(today: date) -> None:
    """30일 지난 날짜 폴더를 지운다(31~37일 전). 실패는 삼키고 로그만 남긴다."""
    try:
        storage = get_storage()
        for age in range(_KEEP_DAYS + 1, _CLEAN_SCAN_DAYS + 1):
            storage.delete_prefix(f"diag/pen-rec/{today - timedelta(days=age)}/")
    except Exception:  # noqa: BLE001 — 지우기 실패가 받기를 막지 않는다
        _logger.warning("pen_rec 옛 폴더 지우기 실패", exc_info=True)


@production_pen_rec_bp.route("/pen-rec/state", methods=["GET"])
def api_production_pen_rec_state():
    """이 계정이 펜 녹화를 해도 되는지 알려 준다."""
    user = getattr(g, "current_user", None)
    allowed = user is not None and _is_allowed(user)
    response = jsonify({"success": True, "data": {"allowed": bool(allowed), "until": _END_DATE.isoformat()}, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response


@production_pen_rec_bp.route("/pen-rec", methods=["POST"])
def api_production_pen_rec():
    """녹화 조각 받기 — 검사하고, 통과하면 받은 gz 를 그대로 R2 비공개에 둔다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return _fail(401, "LOGIN_REQUIRED", "다시 로그인해 주세요.")
    if not _is_allowed(user):
        return _fail(403, "NOT_ALLOWED", "펜 녹화를 쓸 수 있는 계정이 아니에요.")
    if _too_many(user.id):
        return _fail(429, "TOO_MANY", "너무 자주 보냈어요. 잠시 뒤 다시 보내 주세요.")
    body = _clean_body(request.get_json(silent=True))
    if body is None:
        return _fail(400, "BAD_REC", "보낸 값이 올바르지 않아요.")
    sid, seq, _total, rows, raw = body
    today = get_today_kst()
    key = f"diag/pen-rec/{today.isoformat()}/{user.id}-{sid}/{seq:03d}.csv.gz"
    storage = get_storage()
    if not storage.put_private_bytes(key, raw, "application/gzip"):
        return _fail(503, "STORE_FAILED", "저장하지 못했어요. 잠시 뒤 다시 보내 주세요.")
    if seq == 0:
        _clean_old_folders(today)
    _logger.info("foms_pen_rec user=%s sid=%s seq=%s rows=%s bytes=%s", user.id, sid, seq, rows, len(raw))
    response = jsonify({"success": True, "data": {"seq": seq}, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response


__all__ = ["api_production_pen_rec", "api_production_pen_rec_state", "production_pen_rec_bp"]
