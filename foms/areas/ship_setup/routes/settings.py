"""출고 설정 화면과 읽기 · 저장 주소."""

import logging
from typing import Optional

from flask import g, jsonify, make_response, render_template, request, session

from foms.areas.dayoff.service.removed import cancel_removed_days, tell_removed
from foms.areas.ship_setup.schemas.reference import ShipmentReferenceError
from foms.areas.ship_setup.service.reference_save import (
    reference_decision,
    update_shipment_reference_lists,
)
from foms.core.auth import get_user_by_id, login_required, role_required
from foms.core.cache import (
    DASHBOARD_FAMILY_ORDERS,
    DASHBOARD_FAMILY_SHIPMENT,
    invalidate_dashboard_families,
)
from foms.core.db import get_db
from foms.core.settings import saved_setting
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    wants_erp_shell_tab_body,
)
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_shipment_settings import (
    DEFAULT_ORDERER_OPTIONS,
    ERP_SHIPMENT_SETTINGS_KEY,
    load_erp_shipment_settings,
)

logger = logging.getLogger("foms.api.shipment.settings")


def _current_settings_version() -> int:
    """설정의 지금 판 번호. 저장된 적이 없으면 0 이다."""
    return saved_setting(get_db(), ERP_SHIPMENT_SETTINGS_KEY).version


def reference_policy_decision():
    """명단을 고칠 수 있는 사람인지 요청 내용을 읽기 전에 본다. 주소의 권한 꾸밈이 꺼져 있어도 막힌다."""
    user = get_user_by_id(session.get("user_id"))
    return user, reference_decision(user)


def _if_match_from_request(payload: dict) -> Optional[int]:
    """화면이 읽어 간 판 번호를 ``If-Match`` 머리글이나 본문의 ``settings_version`` 에서 읽는다. 숫자가 아니면 None 이다."""
    raw = (request.headers.get("If-Match") or "").strip().strip('"')
    if not raw and isinstance(payload, dict) and payload.get("settings_version") is not None:
        raw = str(payload.get("settings_version")).strip()
    if not raw:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def erp_shipment_settings():
    """출고 설정 화면."""
    settings = load_erp_shipment_settings()
    current_user = getattr(g, "current_user", None)
    template_name = (
        "ship_setup/fragment.html"
        if wants_erp_shell_tab_body(request)
        else "ship_setup/page.html"
    )
    response = make_response(
        render_template(
            template_name,
            settings=settings,
            settings_version=_current_settings_version(),
            can_edit_erp=can_edit_erp(current_user),
            default_orderers=DEFAULT_ORDERER_OPTIONS,
        )
    )
    apply_erp_shell_fragment_headers(response, request)
    return response


@login_required
def api_erp_shipment_settings_get():
    """출고 설정을 읽는다. 저장할 때 되돌려 보낼 판 번호를 함께 준다."""
    settings = load_erp_shipment_settings()
    return jsonify({"success": True, "settings": settings, "version": _current_settings_version()})


def _refused(message: str, code: str, status: int):
    """들어주지 못한 답. 화면이 ``message`` 와 ``code`` 를 읽는다."""
    return jsonify({
        "success": False, "data": None, "error": message, "message": message, "code": code,
    }), status


@login_required
def api_erp_shipment_settings_save():
    """출고 설정 명단을 저장한다.

    보낸 목록만 바꾸고, 보내지 않은 시공자 · 별도 시공 목록은 저장된 값을 그대로 둔다. 판 번호는
    ``If-Match`` 머리글이나 본문의 ``settings_version`` 으로 보낸다. ``Idempotency-Key`` 머리글이 있으면
    같은 요청을 두 번 받아도 한 번만 저장한다.
    """
    user, decision = reference_policy_decision()
    if not decision.allowed:
        return _refused(decision.reason, decision.code, decision.status)

    payload = request.get_json(silent=True) or {}
    if_match = _if_match_from_request(payload)
    body = {k: v for k, v in payload.items() if k != "settings_version"}
    idempotency_key = (request.headers.get("Idempotency-Key") or "").strip() or None

    db = get_db()
    try:
        result = update_shipment_reference_lists(
            db,
            actor_user_id=getattr(user, "id", None),
            payload=body,
            if_match_version=if_match,
            idempotency_key=idempotency_key,
        )
        removed = []
        if not result.replayed and "construction_workers" in body:
            removed = cancel_removed_days(db, actor_user_id=getattr(user, "id", None))
        db.commit()
    except ShipmentReferenceError as err:
        db.rollback()
        return _refused(str(err), err.error_code, err.status_code)
    except Exception as exc:  # noqa: BLE001 — 되돌린 뒤 500 으로 알린다
        db.rollback()
        logger.exception("[SHIPMENT_REFERENCE] save error: %s", exc)
        return jsonify({"success": False, "data": None, "error": "출고 설정을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500

    if not result.replayed:
        _invalidate_reference_caches()
        tell_removed(db, removed, actor_user_id=getattr(user, "id", None))
    resp = jsonify({
        "success": True,
        "data": {"version": result.version, "mutation_receipt": result.receipt_id},
    })
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _invalidate_reference_caches() -> None:
    """저장한 뒤 이 명단으로 만든 캐시를 비운다. 실패해도 저장은 이미 끝났으니 기록만 남긴다."""
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_SHIPMENT, DASHBOARD_FAMILY_ORDERS)
    except Exception:
        logger.warning("[SHIPMENT_REFERENCE] cache invalidate failed", exc_info=True)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment.erp_shipment_settings": erp_shipment_settings,
    "erp_shipment.api_erp_shipment_settings_get": api_erp_shipment_settings_get,
    "erp_shipment.api_erp_shipment_settings_save": api_erp_shipment_settings_save,
}
