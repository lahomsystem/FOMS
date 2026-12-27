"""시트마다 공장 고르기의 주소."""

from __future__ import annotations

import logging
from typing import Any, Optional

from flask import g, jsonify, request

from foms.areas.drawing_base.service.factory import (
    FORBIDDEN_MESSAGE,
    SheetFactoryRefusal,
    factory_by_key,
    factory_by_sheet,
)
from foms.areas.drawing_fix.queries.orders import read_order
from foms.areas.drawing_fix.service.sheet_factory import (
    CONFIRM_REQUIRED,
    SHEET_FACTORY_MUTATION_ID,
    NothingChanged,
    asked_items,
    factory_mutation,
    refusal_audit,
    request_hashes,
)
from foms.core.db import get_db
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_PRODUCTION,
    invalidate_order_dashboard_families,
)
from foms.services.orders.erp_policy_permissions import can_set_sheet_factory
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.revision import RevisionError, execute_order_mutation
from foms.services.production import floor_alarm

logger = logging.getLogger(__name__)

#: 앞문 정책(매니페스트) — 팀 DRAWING + 관리자.
SHEET_FACTORY_POLICY_ID = "DRAWING_TEAM"
_SAVE_FAILED = "저장하지 못했어요. 잠시 뒤 다시 해 주세요."


def _fail(refusal: SheetFactoryRefusal):
    return jsonify({"success": False, "data": {"code": refusal.code, **refusal.extra}, "error": refusal.message}), refusal.status


def _asked(order_id: int, items: list[dict[str, Any]], payload: dict[str, Any]) -> dict[str, Any]:
    """요청이 정한 저장 조건 — 화면이 본 버전 글 · 중복 방지 열쇠 · 영수증 해시 · 확인 창을 거쳤는지."""
    ask_confirm = payload.get("confirmed") is False
    if_match = (request.headers.get("If-Match") or "").strip().strip('"')
    idem = (str(payload.get("idempotency_key") or "").strip() or (request.headers.get("Idempotency-Key") or "").strip())[:64]
    scope_hash, request_hash = request_hashes(order_id, items)
    return {"ask_confirm": ask_confirm, "if_match": if_match, "idem": idem, "scope_hash": scope_hash, "request_hash": request_hash}


def _write(db: Any, user: Any, order_id: int, items: list[dict[str, Any]], asked: dict[str, Any], captured: dict[str, Any]) -> None:
    """한 번에 쓰고 커밋한 뒤 생산 현장 알람을 보낸다."""
    if_match = asked["if_match"]
    execute_order_mutation(
        db, actor_user_id=user.id, policy_id=SHEET_FACTORY_MUTATION_ID, order_ids=[order_id],
        expected_versions={order_id: int(if_match)} if if_match.isdigit() else None, idempotency_key=asked["idem"] or None,
        scope_hash=asked["scope_hash"], request_hash=asked["request_hash"],
        mutation=factory_mutation(user, items, captured, ask_confirm=asked["ask_confirm"]),
    )
    db.commit()
    floor_alarm.flush(db)


def _save(db: Any, user: Any, order_id: int, items: list[dict[str, Any]], asked: dict[str, Any], captured: dict[str, Any]):
    """저장하고, 쓰지 못했거나 쓸 것이 없으면 되감고 그 답을 돌려준다. 저장했으면 None."""
    try:
        _write(db, user, order_id, items, asked, captured)
    except NothingChanged as same:
        db.rollback()
        return jsonify({"success": True, "data": same.data, "error": None})
    except SheetFactoryRefusal as refusal:
        db.rollback()
        if refusal.status == 409 and refusal.code != CONFIRM_REQUIRED:  # 확인 물음은 거절이 아니다
            refusal_audit(db, user, order_id, refusal)
        return _fail(refusal)
    except RevisionError as rev:  # 주문 없음 404 · If-Match 어긋남 409 · 중복 방지 열쇠 어긋남
        db.rollback()
        message = "주문을 찾을 수 없어요." if rev.status_code == 404 else _SAVE_FAILED
        return _fail(SheetFactoryRefusal(rev.status_code, rev.error_code or "SAVE_FAILED", message))
    except Exception as exc:  # noqa: BLE001 — 되감고 500(해요체 한 문장)
        db.rollback()
        logger.exception("[SHEET_FACTORY] order %s: %s", order_id, exc)
        return _fail(SheetFactoryRefusal(500, "SAVE_FAILED", _SAVE_FAILED))
    return None


def _saved_data(order: Any, data: Optional[dict[str, Any]]) -> dict[str, Any]:
    """저장한 뒤 화면에 줄 값. 같은 중복 방지 열쇠를 다시 보내 쓴 것이 없으면 저장된 모습을 읽어 준다."""
    if order is None:
        return data or {}
    if data is None:
        sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        data = {"factory_by_sheet": factory_by_sheet(sd), "factory_by_key": factory_by_key(sd), "changed": []}
    data["mutation_version"] = int(order.mutation_version or 0)  # 같은 화면의 If-Match 값을 맞춘다
    return data


def api_order_sheet_factory(order_id: int):
    """도면 장의 공장을 지정 · 바꾼다. 하나라도 막히면 아무것도 바꾸지 않는다."""
    user = getattr(g, "current_user", None)  # before_request(_set_current_user) — 비활성 · 끊긴 세션은 이미 비웠다
    if user is None:
        return jsonify({"success": False, "data": {"code": "AUTH_REQUIRED"}, "error": "다시 로그인해 주세요."}), 401
    db = get_db()
    if not can_set_sheet_factory(user) or not evaluate_policy(POLICY_REGISTRY[SHEET_FACTORY_POLICY_ID], user).allowed:
        refusal = SheetFactoryRefusal(403, "FACTORY_DRAWING_ONLY", FORBIDDEN_MESSAGE)
        refusal_audit(db, user, order_id, refusal)
        return _fail(refusal)
    payload = request.get_json(silent=True) or {}
    try:
        items = asked_items(payload)  # 몸이 dict 가 아니면 여기서 400
    except SheetFactoryRefusal as refusal:
        return _fail(refusal)
    captured: dict[str, Any] = {}
    stopped = _save(db, user, order_id, items, _asked(order_id, items, payload), captured)
    if stopped is not None:
        return stopped
    order = read_order(db, order_id)
    if order is not None:
        invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_PRODUCTION))
    return jsonify({"success": True, "data": _saved_data(order, captured.get("data")), "error": None})
