"""AI 상담팀원 관리 패널 JSON API."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import g, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.assistant.service.missing_products import DAYS, missing_products
from foms.areas.assistant.service.panel import change_draft_mode, change_loop, panel_state
from foms.areas.assistant.service.quote.check import CheckError, confirm
from foms.areas.assistant.service.settings import (
    SettingsConflictError,
    SettingsInvalidError,
    SettingsLockedError,
    SettingsNoChangeError,
    save_settings,
)
from foms.areas.assistant.service.turns import DRAFT_MODES
from foms.core.db import get_db
from foms.core.settings import SettingConflictError
from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.services.wdcalculator.catalog import read_catalog

logger = logging.getLogger("foms.api.admin.cs_agent")
#: 저장이 안 된 오류. 설정 줄을 처음 만드는 순간이 겹쳐도 같은 답을 준다.
_SAVE_ERRORS = (SQLAlchemyError, SettingConflictError)


def _fail(status: int, error: str, data: Optional[dict[str, Any]] = None) -> tuple[Any, int]:
    """실패 응답(정한 글만)."""
    return jsonify({"success": False, "data": data, "error": error}), status


def _ok(data: dict[str, Any]) -> tuple[Any, int]:
    """성공 응답 — 캐시하지 않는다(스위치 · 돈 값이 바로 바뀐다)."""
    response = jsonify({"success": True, "data": data, "error": None})
    response.headers["Cache-Control"] = "private, no-store"
    return response, 200


def _admin() -> tuple[Optional[int], Optional[tuple[Any, int]]]:
    """켜진 ADMIN 이면 (사용자 id, None), 아니면 (None, 401 · 403 응답). id 는 커밋 전에 꺼내 둔다."""
    user = getattr(g, "current_user", None)
    if user is None:
        return None, _fail(401, "로그인이 필요합니다.")
    if getattr(user, "role", None) != "ADMIN":
        return None, _fail(403, "관리자만 쓸 수 있습니다.")
    return int(user.id), None


def _body() -> dict[str, Any]:
    """JSON 본문(객체가 아니면 빈 dict)."""
    payload = request.get_json(silent=True)
    return payload if isinstance(payload, dict) else {}


def _state(session: Any) -> dict[str, Any]:
    """새로 읽은 화면 한 덩어리 — 읽기 트랜잭션은 닫는다."""
    state = panel_state(session, now=now_kst())
    session.rollback()
    return state


def cs_agent_state() -> tuple[Any, int]:
    """관리 화면 한 덩어리(읽기만)."""
    _actor, denied = _admin()
    if denied:
        return denied
    return _ok(_state(get_db()))


def cs_agent_switch_loop() -> tuple[Any, int]:
    """비상 정지 — ``{"on": false}`` 면 다음 바퀴부터 감시 루프 일 0, ``{"on": true}`` 면 다시 돈다."""
    actor_id, denied = _admin()
    if denied:
        return denied
    on = _body().get("on")
    if not isinstance(on, bool):
        return _fail(400, "on 은 true · false 가운데 하나입니다.")
    session = get_db()
    try:
        changed = change_loop(session, on=on, actor_user_id=actor_id, now=now_kst())
    except _SAVE_ERRORS:
        session.rollback()
        logger.warning("[CS 관리] 비상 정지 값을 쓰지 못했다 user=%s on=%s", actor_id, on)
        return _fail(500, "저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.")
    return _ok({"changed": changed, "state": _state(session)})


def cs_agent_switch_draft() -> tuple[Any, int]:
    """초안 스위치 — ``{"mode": "off" | "store" | "memo" | "learn"}``."""
    actor_id, denied = _admin()
    if denied:
        return denied
    mode = _body().get("mode")
    if not isinstance(mode, str) or mode not in DRAFT_MODES:
        return _fail(400, "mode 는 off · store · memo · learn 가운데 하나입니다.")
    session = get_db()
    try:
        changed = change_draft_mode(session, mode=mode, actor_user_id=actor_id, now=now_kst())
    except _SAVE_ERRORS:
        session.rollback()
        logger.warning("[CS 관리] 초안 스위치 값을 쓰지 못했다 user=%s mode=%s", actor_id, mode)
        return _fail(500, "저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.")
    return _ok({"changed": changed, "state": _state(session)})


def cs_agent_save_settings() -> tuple[Any, int]:
    """두뇌 · 돈 설정 저장 — 칸 하나라도 틀리면 통째로 거절(400 · 칸 이름), 다음 단계 칸(잠김)을 바꾸면 400, 버전이 다르면 409."""
    actor_id, denied = _admin()
    if denied:
        return denied
    body = _body()
    expected = body.get("expected_version")
    if isinstance(expected, bool) or not isinstance(expected, int):
        return _fail(400, "expected_version(읽은 버전, 정수)이 필요합니다.")
    session = get_db()
    try:
        result = save_settings(session, body.get("values"), expected_version=expected, actor_user_id=actor_id)
        session.commit()
    except SettingsLockedError as exc:
        session.rollback()
        return _fail(400, "다음 단계 칸은 아직 바꿀 수 없습니다: " + ", ".join(exc.fields),
                     {"fields": list(exc.fields), "locked": True})
    except SettingsInvalidError as exc:
        session.rollback()
        return _fail(400, "고를 수 없는 값이 있습니다: " + ", ".join(exc.fields), {"fields": list(exc.fields)})
    except SettingsConflictError as exc:
        session.rollback()
        return _fail(409, "다른 사람이 먼저 저장했습니다. 새로 불러온 뒤 다시 저장해 주세요.",
                     {"current_version": exc.current_version})
    except SettingsNoChangeError:
        session.rollback()
        return _fail(400, "바뀐 칸이 없습니다.", {"fields": []})
    except SQLAlchemyError:
        session.rollback()
        logger.warning("[CS 관리] 설정을 쓰지 못했다 user=%s expected_version=%s", actor_id, expected)
        return _fail(500, "저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.")
    return _ok({"version": result.version, "changed": list(result.changed), "state": _state(session)})


def cs_agent_calculator_check() -> tuple[Any, int]:
    """[계산기 값 확인했어요] — 지금 계산기 제품 · 옵션 값을 확인한 것으로 적는다(D74 — 확인 날 14일 규칙을 새로 센다)."""
    actor_id, denied = _admin()
    if denied:
        return denied
    try:
        catalog = read_catalog()
    except (SQLAlchemyError, OSError):
        logger.warning("[CS 관리] 계산기 설정을 읽지 못해 확인을 적지 않았다 user=%s", actor_id)
        return _fail(503, "계산기 설정을 읽지 못했습니다. 잠시 뒤 다시 눌러 주세요.")
    session = get_db()
    try:
        confirm(session, catalog, actor_user_id=actor_id, now=now_kst())
        session.commit()
    except CheckError:
        session.rollback()
        return _fail(400, "계산기 제품 설정이 아직 저장된 적이 없습니다. 계산기 제품 설정에서 먼저 저장해 주세요.")
    except _SAVE_ERRORS:
        session.rollback()
        logger.warning("[CS 관리] 계산기 값 확인을 쓰지 못했다 user=%s", actor_id)
        return _fail(500, "저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.")
    return _ok({"changed": True, "state": _state(session)})


def cs_agent_missing_products() -> tuple[Any, int]:
    """계산기에 없어 담당자에게 넘긴 가구(최근 30일 — :func:`.missing_products.missing_products`). 읽기만.

    계산기 제품 설정 화면(로그인한 직원 누구나 연다)이 부르므로, 관리자가 아니면 막힌 주소처럼 404 다.
    로그인하지 않으면 401."""
    _actor, denied = _admin()
    if denied:
        return denied if denied[1] == 401 else _fail(404, "찾을 수 없습니다.")
    try:
        catalog = read_catalog()
    except (SQLAlchemyError, OSError):
        logger.warning("[CS 관리] 계산기 설정을 읽지 못해 없는 가구 목록을 내지 못했다")
        return _fail(503, "계산기 설정을 읽지 못했습니다. 잠시 뒤 다시 열어 주세요.")
    session = get_db()
    try:
        items = missing_products(session, now_utc=now_utc_naive(), products=catalog.products)
    except SQLAlchemyError:
        session.rollback()
        logger.warning("[CS 관리] 없는 가구 목록을 읽지 못했다")
        return _fail(500, "목록을 읽지 못했습니다. 잠시 뒤 다시 열어 주세요.")
    session.rollback()  # 읽기만 — 트랜잭션을 닫는다
    return _ok({"days": DAYS, "items": items})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "cs_agent_admin_api.cs_agent_state": cs_agent_state,
    "cs_agent_admin_api.cs_agent_switch_loop": cs_agent_switch_loop,
    "cs_agent_admin_api.cs_agent_switch_draft": cs_agent_switch_draft,
    "cs_agent_admin_api.cs_agent_save_settings": cs_agent_save_settings,
    "cs_agent_admin_api.cs_agent_calculator_check": cs_agent_calculator_check,
    "cs_agent_admin_api.cs_agent_missing_products": cs_agent_missing_products,
}
