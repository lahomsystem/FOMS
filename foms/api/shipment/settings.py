"""
ERP 출고 설정 페이지 및 API. (Phase 4-2)
erp.py에서 분리. 서비스는 foms/services/erp_shipment_settings 사용.
"""

import copy
import hashlib
import json
import logging
import uuid
from typing import Any, Optional

from flask import Blueprint, g, jsonify, make_response, render_template, request, session
from sqlalchemy.orm.attributes import flag_modified

from foms.web.auth import get_user_by_id, log_access, login_required, role_required
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from db import get_db
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_permissions import can_edit_erp, shipment_edit_required
from foms.services.erp_shipment_settings import (
    ERP_SHIPMENT_SETTINGS_KEY,
    load_erp_shipment_settings,
)
from foms.services.orders.order_field_change_writer import record_field_changes
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.orders.revision import RevisionError, execute_order_mutation
from foms.services.orders.structured_diff import diff_structured
from foms.services.shipment.writer import apply_shipment_settings
from foms.services.shipment_reference import (
    SHIPMENT_REFERENCE_POLICY_ID,
    ShipmentReferenceError,
    update_shipment_reference_lists,
)
from models import Order, OrderEvent, SystemSetting

from foms.services.common.erp_shell_http import apply_erp_shell_fragment_headers, wants_erp_shell_tab_body

logger = logging.getLogger(__name__)
erp_shipment_bp = Blueprint("erp_shipment", __name__)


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


@erp_shipment_bp.route("/erp/shipment-settings")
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


@erp_shipment_bp.route("/api/erp/shipment-settings", methods=["GET"])
@login_required
def api_erp_shipment_settings_get():
    """출고 설정 목록 조회(optimistic-lock version 동봉 — 저장 시 If-Match 로 되보냄)."""
    settings = load_erp_shipment_settings()
    return jsonify({"success": True, "settings": settings, "version": _current_settings_version()})


@erp_shipment_bp.route("/api/erp/shipment-settings", methods=["POST"])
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


def _invalidate_shipment_after_workers(order: Order) -> None:
    """시공자(· 품목 별도 표시) 저장 뒤 출고 캐시 묶음을 비운다 — 칸 저장 길(``foms/api/orders/field_update.py`` 의
    ``construction_workers`` → 출고 묶음)과 같은 도우미. 커밋 뒤에만 부른다(실패는 로그만 — 저장은 이미 끝났다).

    엔진(``execute_order_mutation``)의 커밋 뒤 무효화는 주문 단계 묶음만 비워서, 시공자에 별도 시공 이름을 넣어도 날짜 숫자
    ("11 · 별도 1") · 남은 자수 · 인원이 출고 캐시(최대 300초) 동안 옛 값이었다(설계서 2026-12-03-separate-install-count §6 끝).
    """
    try:
        from foms.services.common.dashboard_cache import DASHBOARD_FAMILY_SHIPMENT, invalidate_order_dashboard_families

        invalidate_order_dashboard_families(order, extra=(DASHBOARD_FAMILY_SHIPMENT,))
    except Exception:  # noqa: BLE001 - 캐시 무효화 실패가 이미 커밋된 저장을 되돌릴 수는 없다
        logger.warning("[ERP_SHIPMENT] shipment cache invalidate failed", exc_info=True)


def _shipment_edit_decision() -> tuple[Any, Any]:
    """SHIPMENT_ASSIGN(per-order 출고 배정 쓰기) 권한을 payload 파싱 전에 in-handler 강제한다.

    before_request 가드가 꺼진 컨텍스트(TESTING 등)에서도 ADMIN 또는 CS · SHIPMENT 팀
    STAFF · MANAGER 만 통과하도록(:func:`can_edit_shipment`, D31) :func:`evaluate_policy` 를 직접 적용한다.

    Returns:
        ``(user, Decision)`` 튜플.
    """
    user = get_user_by_id(session.get("user_id"))
    return user, evaluate_policy(POLICY_REGISTRY["SHIPMENT_ASSIGN"], user)


@erp_shipment_bp.route("/api/erp/shipment/update/<int:order_id>", methods=["POST"])
@login_required
@shipment_edit_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def api_erp_shipment_update(order_id: int):
    """per-order 출고 설정 저장(UPDATE_SHIPMENT_SETTINGS canonical).

    exact schema ``{site_extra,construction_time,construction_workers,separate_items}`` 만
    저장하고 ``site_extra`` color 는 고정 enum 으로, ``construction_workers`` 는 이름
    문자열 배열(trim·dedup·최대 10개)로, ``separate_items``('별도 시공' 품목 표시)는 이 주문의
    취소 안 된 품목 uid 목록(최대 50개)으로 정규화한다. 도면/측정 담당자는 쓰지 않는다
    (auth via ASSIGNMENT command — auth/AS info direct write 제거).
    시공팀은 조회만 가능하다. If-Match(``settings_version``/헤더)로
    낙관적 concurrency 를 지키고 version/receipt/event 를 REV-00 로 한 tx 에 기록한다
    (blind overwrite 방지).

    Args:
        order_id: 대상 주문 id.

    Returns:
        성공 시 ``{success, data:{version, mutation_receipt}}``; 권한/충돌/부재는
        403/409/404 JSON.
    """
    current_user = getattr(g, "current_user", None)
    if current_user and getattr(current_user, "team", None) == "CONSTRUCTION":
        return jsonify({"success": False, "message": "시공팀은 출고 데이터를 수정할 수 없습니다."}), 403
    user, decision = _shipment_edit_decision()
    if not decision.allowed:
        return jsonify({
            "success": False, "data": None,
            "error": decision.reason, "message": decision.reason, "code": decision.code,
        }), decision.status

    payload = request.get_json(silent=True) or {}
    if_match = _if_match_from_request(payload)
    idempotency_key = (request.headers.get("Idempotency-Key") or "").strip() or None

    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not order:
        return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404

    actor_id = getattr(user, "id", None)

    # AUDIT-GAP-01: 이 저장은 ``shipment.construction_time``·``construction_workers`` 처럼
    # 이미 감사 대상인 sd 값을 바꾸는데도 원장에는 **필드 이름만** 남았다. 쓰기 전 sd 를 떠서
    # diff 를 태워야 ERP 폼 저장(PUT)과 같은 점 경로로 이력이 한 축에 모인다.
    #
    # 감사 헤더 ``security_logs.detail['change_set']`` 과 원장 행을 잇는 열쇠. 관리자 감사
    # 화면이 ``detail->>'change_set'`` 으로 조인한다(``foms/web/admin/audit.py``).
    settings_change_set = str(uuid.uuid4())
    captured: dict[str, Any] = {"rows": 0}

    def _mutate(session_, orders):
        target = orders[0]
        old_sd = copy.deepcopy(getattr(target, "structured_data", None) or {})
        target.structured_data = apply_shipment_settings(
            getattr(target, "structured_data", None), payload
        )
        changes = diff_structured(old_sd, target.structured_data, max_changes=-1).changes
        flag_modified(target, "structured_data")
        target.structured_updated_at = now_utc_naive()
        session_.add(OrderEvent(
            order_id=target.id, event_type="SHIPMENT_SETTINGS_UPDATED",
            payload={"domain": "SHIPMENT_DOMAIN", "action": "UPDATE_SHIPMENT_SETTINGS",
                     "change_method": "API", "source_screen": "erp_shipment_dashboard"},
            created_by_user_id=actor_id,
        ))
        # AUDIT-GAP-01: 원장 쓰기는 sd write 와 **운명을 같이해야** 하므로 ``_mutate`` 안에
        # 둔다. ``execute_order_mutation`` 이 반환한 뒤(바깥)에 쓰면 두 경로가 어긋난다:
        # ① 같은 Idempotency-Key replay 는 ``mutation`` 을 아예 실행하지 않고 저장된 응답을
        # 반환하고, ② receipt insert 의 IntegrityError backstop 은 ``mutation`` 을 **이미
        # 실행한 뒤** ``session.rollback()`` 하고 replay 를 반환한다(``revision.py`` 의
        # ``session.add(receipt)`` → ``flush()`` except 블록). ②에서는 sd 변경이 롤백됐는데
        # 바깥 쓰기만 살아남아 **컬럼은 안 바뀌었는데 원장 행만 남는** 유령 행이 된다.
        # 안에서 쓰면 FOR UPDATE 락 안·같은 tx 라 rollback 이 원장 행도 함께 지운다.
        # 무변경 저장이면 ``changes`` 가 비어 행이 생기지 않는다.
        captured["rows"] = record_field_changes(
            session_, changes,
            order_id=int(target.id), actor_user_id=actor_id,
            change_set_id=settings_change_set,
        )
        return {target.id: [f"ORDER_DETAIL:{target.id}", "ORDERS_INDEX"]}

    try:
        result = execute_order_mutation(
            db, actor_user_id=actor_id, policy_id="SHIPMENT_EDIT", order_ids=[order_id],
            expected_versions=({order_id: if_match} if if_match is not None else None),
            idempotency_key=idempotency_key,
            scope_hash=hashlib.sha256(f"shipment_update:{order_id}".encode()).hexdigest(),
            request_hash=hashlib.sha256(
                json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str).encode()
            ).hexdigest(),
            mutation=_mutate,
        )
        settings_context = order_audit_context(order)
        # AUDIT-GAP-01: 조인 키는 행 수와 **무관하게 항상** 넣는다 — 감사 화면에서 원장으로
        # 넘어가는 길을 늘 열어두기 위해서다. 헤더만 있고 행이 0인 상태는 결함이 아니라
        # "저장은 했는데 바뀐 값이 없다"는 정상 상태다(``edit.py``·``regional.py`` 와 같은 규약).
        settings_detail: dict[str, Any] = {
            "fields": sorted(payload.keys()),
            "change_set": settings_change_set,
            "change_count": captured["rows"],
            **settings_context,
        }
        log_access(
            describe_order_action(order_id=order_id, action="SHIPMENT_UPDATED", **settings_context),
            actor_id,
            auto_commit=False,
            action="SHIPMENT_UPDATED", target_type="order", target_id=int(order_id),
            detail=settings_detail,
        )
        db.commit()
    except RevisionError as err:
        db.rollback()
        return jsonify({"success": False, "data": None, "error": str(err),
                        "message": str(err), "code": err.error_code}), err.status_code
    except Exception as exc:
        db.rollback()
        logger.exception("[ERP_SHIPMENT] 업데이트 오류: %s", exc)
        return jsonify({"success": False, "message": str(exc)}), 500

    if not result.replayed and ({"construction_workers", "separate_items"} & set(payload)):
        _invalidate_shipment_after_workers(order)
    resource = (result.body.get("resources") or [{}])[0]
    resp = jsonify({"success": True, "data": {
        "version": resource.get("resulting_version"),
        "mutation_receipt": result.read_receipt_id,
    }})
    resp.headers["Cache-Control"] = "private, no-store"
    return resp
