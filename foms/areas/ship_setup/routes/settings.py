"""출고 설정 화면과 읽기 · 저장 주소."""

import logging
from typing import Optional

from flask import g, jsonify, make_response, render_template, request, session

from foms.areas.ship_setup.schemas.reference import (
    SHIPMENT_REFERENCE_POLICY_ID,
    ShipmentReferenceError,
)
from foms.areas.ship_setup.service.reference_save import update_shipment_reference_lists
from foms.core.auth import get_user_by_id, login_required, role_required
from foms.core.db import get_db
from foms.services.common.erp_shell_http import (
    apply_erp_shell_fragment_headers,
    wants_erp_shell_tab_body,
)
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_shipment_settings import (
    ERP_SHIPMENT_SETTINGS_KEY,
    load_erp_shipment_settings,
)
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from models import SystemSetting

logger = logging.getLogger(__name__)


def _current_settings_version() -> int:
    """현재 reference collection 의 optimistic-lock version(없으면 0)."""
    setting = (
        get_db()
        .query(SystemSetting)
        .filter(SystemSetting.setting_key == ERP_SHIPMENT_SETTINGS_KEY)
        .first()
    )
    return int(getattr(setting, "version", 0) or 0) if setting is not None else 0


def _reference_policy_decision():
    """SHIPMENT_REFERENCE(§2.1) 권한을 payload 파싱 전에 강제(가드 off 컨텍스트 우회 차단)."""
    user = get_user_by_id(session.get("user_id"))
    return user, evaluate_policy(POLICY_REGISTRY[SHIPMENT_REFERENCE_POLICY_ID], user)


def _if_match_from_request(payload: dict) -> Optional[int]:
    """If-Match 헤더 또는 body ``settings_version`` 에서 정수 version 을 읽는다(형식 오류=None)."""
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
    """ERP 출고 설정 페이지."""
    settings = load_erp_shipment_settings()
    current_user = getattr(g, "current_user", None)
    template_name = (
        "shipment/settings_fragment.html"
        if wants_erp_shell_tab_body(request)
        else "shipment/settings.html"
    )
    response = make_response(
        render_template(
            template_name,
            settings=settings,
            settings_version=_current_settings_version(),
            can_edit_erp=can_edit_erp(current_user),
        )
    )
    apply_erp_shell_fragment_headers(response, request)
    return response


@login_required
def api_erp_shipment_settings_get():
    """출고 설정 목록 조회(optimistic-lock version 동봉 — 저장 시 If-Match 로 되보냄)."""
    settings = load_erp_shipment_settings()
    return jsonify({"success": True, "settings": settings, "version": _current_settings_version()})


@login_required
def api_erp_shipment_settings_save():
    """출고 reference 리스트 저장(UPDATE_SHIPMENT_REFERENCE_LISTS command).

    exact list schema(construction_time/drawing_managers/measurement_managers/site_extra/
    construction_workers)를 SHIPMENT_REFERENCE 정책(STAFF+SHIPMENT 또는 ADMIN/MANAGER) 하에서
    If-Match(version)+receipt/idempotency+audit 로 한 transaction 에 저장한다. 시공자 마스터
    (``construction_workers``: 이름·자수·휴무일)도 이 command 소관이며, key 를 보내지 않으면
    기존 값이 보존된다(부분 저장 클라이언트가 마스터를 지우지 못하게).

    Body: reference 리스트(+ ``settings_version``). optional 헤더 ``If-Match``·``Idempotency-Key``.
    """
    user, decision = _reference_policy_decision()
    if not decision.allowed:
        return jsonify({
            "success": False, "data": None,
            "error": decision.reason, "message": decision.reason, "code": decision.code,
        }), decision.status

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
        db.commit()
    except ShipmentReferenceError as err:
        db.rollback()
        return jsonify({
            "success": False, "data": None, "error": str(err),
            "message": str(err), "code": err.error_code,
        }), err.status_code
    except Exception as exc:  # noqa: BLE001 - 상위에서 롤백 후 500 반환
        db.rollback()
        logger.exception("[SHIPMENT_REFERENCE] save error: %s", exc)
        return jsonify({"success": False, "data": None, "error": str(exc)}), 500

    if not result.replayed:
        _invalidate_reference_caches()
    resp = jsonify({
        "success": True,
        "data": {"version": result.version, "mutation_receipt": result.receipt_id},
    })
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


def _invalidate_reference_caches() -> None:
    """reference 저장 후 파생 캐시 무효화(실패는 로그만; 저장 자체는 이미 커밋)."""
    try:
        from foms.services.common.dashboard_cache import (
            DASHBOARD_FAMILY_ORDERS,
            DASHBOARD_FAMILY_SHIPMENT,
            invalidate_dashboard_families,
        )

        invalidate_dashboard_families(DASHBOARD_FAMILY_SHIPMENT, DASHBOARD_FAMILY_ORDERS)
    except Exception:
        logger.warning("[SHIPMENT_REFERENCE] cache invalidate failed", exc_info=True)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_shipment.erp_shipment_settings": erp_shipment_settings,
    "erp_shipment.api_erp_shipment_settings_get": api_erp_shipment_settings_get,
    "erp_shipment.api_erp_shipment_settings_save": api_erp_shipment_settings_save,
}
