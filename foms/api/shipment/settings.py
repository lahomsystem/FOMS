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
from foms.services.installer_dayoff_removed import cancel_removed_days, tell_removed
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
from foms.services.shipment.item_workers import (
    BOTH_KEYS_MESSAGE,
    ITEM_WORKERS_KEY,
    MIXED_ITEM_MESSAGE,
    TOO_MANY_MESSAGE,
    is_split,
    item_workers_view,
    minted_refs,
    mixed_lists,
    order_names,
)
from foms.services.notifications.shipment_load_change import notify_load_change
from foms.services.notifications.installer_notices import added_names, notify_installer_assigned
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.api.notifications import invalidate_badge_cache_for_user_ids  # 받는 사람 종 배지(API 층 캐시)
from foms.services.shipment.item_load import UnknownItemError, apply_item_load_to_sd, load_places, resolve_item_load
from foms.services.shipment.separate_install import separate_map
from foms.services.shipment.as_recommendation_commit import _invalidate_after_commit as invalidate_after_as_recommendation_commit
from foms.services.shipment.as_recommendation_sync import sync_linked_as_workers
from foms.services.shipment.main_installers import edit_main, has_main, main_view
from foms.services.shipment.writer import (
    CONSTRUCTION_WORKERS_MAX,
    apply_shipment_settings,
    normalize_item_workers_payload,
)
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
        removed = []
        if not result.replayed and "construction_workers" in body:
            removed = cancel_removed_days(db, actor_user_id=getattr(user, "id", None))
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


def _sync_linked_as_workers(db: Any, order: Order, actor_id: Any, version: Optional[int]) -> Optional[int]:
    """시공자 저장이 커밋된 뒤 이 출고 주문에 묶인 AS 시공자도 같게 맞추고, 화면에 줄 판 번호를 준다. 실패는 로그만."""
    try:
        changed, version = sync_linked_as_workers(db, ship_order=order, actor_user_id=actor_id, saved_version=version)
        if changed:
            invalidate_after_as_recommendation_commit("shipment_workers_sync_linked_as")
    except Exception:  # noqa: BLE001 - 출고 저장은 이미 끝났다
        db.rollback()
        logger.warning("[ERP_SHIPMENT] 묶인 AS 시공자 맞추기 실패 order=%s", getattr(order, "id", None), exc_info=True)
    return version


#: 제품별 상차지 본문 열쇠(``{참조: 1|2}`` — 설계서 2026-12-07 상차지 정하기).
_ITEM_LOAD_KEY = "item_load"
_LOAD_SHAPE_MESSAGE = "상차지 값이 올바르지 않아요"
_LOAD_UNKNOWN_MESSAGE = "상차지는 1공장 · 2공장 · 두 곳 중 하나예요"
_LOAD_NO_ITEM_MESSAGE = "없는 제품이에요. 새로 고친 뒤 다시 골라 주세요"
_LOAD_FREELANCER_MESSAGE = "프리랜서는 상차지를 바꿀 수 없어요"
# 본 시공자 줄(시공 뒤 AS 가 난 주문의 원래 시공일 줄) — 시공자만 고친다(2026-12-17 사장님 결정, main_installers.edit_main).
_MAIN_ROW_KEY = "main_row"
_MAIN_ROW_ONLY_WORKERS_MESSAGE = "본 시공자 줄에서는 시공자만 바꿀 수 있어요"
_MAIN_ROW_MISSING_MESSAGE = "본 시공자 칸이 없는 주문이에요. 새로 고친 뒤 다시 골라 주세요"
_MAIN_ROW_OTHER_KEYS = frozenset({"site_extra", "construction_time", _ITEM_LOAD_KEY, "as_note", "as_seq"})


class _ItemWorkersRefused(Exception):
    """품목 칸 저장을 막는다(제품별 시공자 §5.2 — 합쳐서 10명 넘음 · 상차지 값 틀림). 엔진 안에서 던져 쓰기째 되감는다."""

    def __init__(self, message: str, code: str) -> None:
        super().__init__(message)
        self.message = message
        self.code = code


def _refuse(status: int, message: str, code: str):
    """저장 API 거절 응답(``{success, data, error}`` + 화면 글 ``message`` · ``code``)."""
    return jsonify({"success": False, "data": None, "error": message, "message": message, "code": code}), status


def _workers_sep_map(payload: dict, structured_data: Any) -> Optional[dict[str, str]]:
    """품목 칸을 쓰는 저장이면 별도 시공 상자 지도(설정은 요청 캐시), 아니면 None(설정을 안 읽는다)."""
    if ITEM_WORKERS_KEY in payload or ("construction_workers" in payload and is_split(structured_data)):
        return separate_map(load_erp_shipment_settings())
    return None


def _notify_load_change(db: Any, order: Order, changes: dict, actor_id: Any, actor_name: str) -> list[str]:
    """상차지가 실제로 바뀐 저장의 커밋 **뒤** 시공 담당 알림. 실패는 로그만(저장은 이미 끝났다) — 받은 이름 목록을 돌려준다."""
    try:
        return notify_load_change(
            db, order, changes, actor_user_id=actor_id, actor_name=actor_name,
            forget_badges=invalidate_badge_cache_for_user_ids,
        )
    except Exception:  # noqa: BLE001 - 알림 실패가 이미 커밋된 저장을 되돌릴 수는 없다
        db.rollback()
        logger.warning("[ERP_SHIPMENT] 상차지 변경 알림 실패 order=%s", getattr(order, "id", None), exc_info=True)
        return []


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

    exact schema ``{site_extra,construction_time,construction_workers,item_workers}`` 만
    저장하고 ``site_extra`` color 는 고정 enum 으로, ``construction_workers`` 는 이름
    문자열 배열(trim·dedup·최대 10개)로 정규화한다. 어제의 ``separate_items``('별도 시공' 품목 표시)는
    제품별 시공자 ② 단계부터 받지 않는다(옛 화면이 보내도 버린다). 도면/측정 담당자는 쓰지 않는다
    (auth via ASSIGNMENT command — auth/AS info direct write 제거).
    시공팀은 조회만 가능하다. If-Match(``settings_version``/헤더)로
    낙관적 concurrency 를 지키고 version/receipt/event 를 REV-00 로 한 tx 에 기록한다
    (blind overwrite 방지).

    ``item_workers``(제품별 시공자 — 설계서 2026-12-04-per-item-installer §5.3)는 ``{참조: [이름]}`` 로 고치는 품목만 받는다
    (참조 = 품목 uid 또는 ``idx:<자리>``, 받은 품목만 바뀐다 — 이름판에서 품목 여럿을 체크해도 요청 · 판 번호 · 감사 묶음 하나).
    ``construction_workers`` 와 같이 오면 400, 한 품목에 우리 시공자와 외주 · 협력사가 같이 오면 422, 합친 목록이 10명을 넘으면 422.

    ``item_load``(제품별 상차지 — 설계서 2026-12-07 상차지 정하기)는 ``{참조: 1|2|12}`` 로 고치는 제품만 받는다(12 = 두 곳, 참조 규칙은 ``item_workers`` 와 같다).
    모르는 참조나 1 · 2 · 12 가 아닌 값은 422, 사전이 아니면 400. 커밋 **뒤** 풀어낸 상차지가 실제로 바뀐 저장이면 그 주문 시공 담당에게 알린다
    (``shipment_load_change`` — 오늘 · 내일 시공이면 폰까지, 60초 안 연속 변경은 한 줄로 합침). 같은 ``Idempotency-Key`` 다시 보냄은 알림이 없다.

    Args:
        order_id: 대상 주문 id.

    Returns:
        성공 시 ``{success, data:{version, base_version, mutation_receipt}}``(``base_version`` = 이 저장 바로 앞의 판 번호) — ``item_load`` 를 보낸 저장이면 ``item_load``(살아 있는 제품 전부
        ``{참조: 1|2|12}``) · ``load_places``(``[1]`` · ``[2]`` · ``[1, 2]``) · ``load_notified``(알림 받은 이름)도 싣고, 시공자를 보낸 저장이면 ``construction_workers``(합친 목록)와,
        품목 칸을 쓰는 주문이면 ``item_workers``(살아 있는 품목 전부 ``{참조: [이름]}``)를 더 싣는다. 저장하며 uid 를 새로 단
        옛 품목이 있으면 ``item_refs``(``{'idx:<자리>': uid}`` — 화면이 같은 주문 칸의 참조를 고친다)도 싣는다. 권한/충돌/부재는
        403/409/404 JSON, 품목 칸 거절은 400/422.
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
    # 프리랜서는 시공자 고르기 창과 같은 기준(is_list_freelancer)으로 상차지도 못 바꾼다 — 화면이 단추를 숨겨도 서버가 막는다.
    if isinstance(payload, dict) and _ITEM_LOAD_KEY in payload and is_list_freelancer(user):
        return _refuse(403, _LOAD_FREELANCER_MESSAGE, "ITEM_LOAD_FREELANCER")
    if_match = _if_match_from_request(payload)
    idempotency_key = (request.headers.get("Idempotency-Key") or "").strip() or None
    # 제품별 시공자(설계서 2026-12-04-per-item-installer §5.3) — 품목 칸과 주문 칸을 같이 보내면 400, 한 품목에 우리 시공자와
    # 외주 · 협력사가 같이 오면 422(§2.3-8 — 이름판이 고를 때 이미 빼서 보내므로 안전장치다).
    if isinstance(payload, dict) and ITEM_WORKERS_KEY in payload:
        if "construction_workers" in payload:
            return _refuse(400, BOTH_KEYS_MESSAGE, "ITEM_WORKERS_WITH_ORDER_WORKERS")
        requested = normalize_item_workers_payload(payload.get(ITEM_WORKERS_KEY))
        if mixed_lists(requested, separate_map(load_erp_shipment_settings())):
            return _refuse(422, MIXED_ITEM_MESSAGE, "ITEM_WORKERS_MIXED")

    main_row = bool(isinstance(payload, dict) and payload.pop(_MAIN_ROW_KEY, False))
    if main_row and _MAIN_ROW_OTHER_KEYS & set(payload):
        return _refuse(400, _MAIN_ROW_ONLY_WORKERS_MESSAGE, "MAIN_ROW_ONLY_WORKERS")

    if _ITEM_LOAD_KEY in payload and not isinstance(payload.get(_ITEM_LOAD_KEY), dict):
        return _refuse(400, _LOAD_SHAPE_MESSAGE, "ITEM_LOAD_INVALID")

    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not order:
        return jsonify({"success": False, "message": "주문을 찾을 수 없습니다."}), 404

    actor_id = getattr(user, "id", None)
    actor_name = str(getattr(user, "name", "") or "").strip()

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
        def _apply(sd_in):
            return apply_shipment_settings(
                sd_in, payload, sep_map=_workers_sep_map(payload, sd_in),
                actor=None if main_row else {"id": actor_id, "name": actor_name})
        if main_row:  # 본 시공자 칸만 고친다 — 지금 시공자 칸(AS 담당)은 그대로
            if not has_main(old_sd):
                raise _ItemWorkersRefused(_MAIN_ROW_MISSING_MESSAGE, "MAIN_ROW_MISSING")
            try:
                new_sd = edit_main(old_sd, _apply)
            except ValueError as exc:
                raise _ItemWorkersRefused(str(exc), "MAIN_ROW_EMPTY") from exc
        else:
            new_sd = _apply(getattr(target, "structured_data", None))
        # 합친 목록이 10명을 넘으면 막는다(§5.2 — 지금 상한 · AS 추천 이름 복사가 10명에서 자른다). 잠금 안에서 던져 되감는다.
        if is_split(new_sd) and len(order_names(new_sd)) > CONSTRUCTION_WORKERS_MAX:
            raise _ItemWorkersRefused(TOO_MANY_MESSAGE.format(limit=CONSTRUCTION_WORKERS_MAX), "ITEM_WORKERS_TOO_MANY")
        if _ITEM_LOAD_KEY in payload:
            try:  # 제품별 상차지 — 검사 · 반영 · 도장은 서비스가 새 sd 에 한다. 바뀐 품목만 돌려받아 커밋 뒤 알림에 쓴다.
                captured["load"] = apply_item_load_to_sd(new_sd, payload[_ITEM_LOAD_KEY], actor_name)
            except UnknownItemError as exc:
                raise _ItemWorkersRefused(_LOAD_NO_ITEM_MESSAGE, "ITEM_LOAD_UNKNOWN_ITEM") from exc
            except ValueError as exc:
                raise _ItemWorkersRefused(_LOAD_UNKNOWN_MESSAGE, "ITEM_LOAD_INVALID") from exc
        target.structured_data = new_sd
        captured["names"] = (order_names(old_sd), order_names(new_sd))  # 커밋 뒤 새로 넣은 기사님에게만 배정 알림
        captured["refs"] = minted_refs(old_sd, target.structured_data)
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
    except _ItemWorkersRefused as err:
        db.rollback()
        return _refuse(422, err.message, err.code)
    except Exception as exc:
        db.rollback()
        logger.exception("[ERP_SHIPMENT] 업데이트 오류: %s", exc)
        return jsonify({"success": False, "message": "출고 내용을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500

    worker_keys = {"construction_workers", ITEM_WORKERS_KEY} & set(payload)
    load_changes = captured.get("load") or {}
    # AS 내용 · AS 순서(2026-12-08)도 출고 표에 바로 보여야 한다 — 출고 캐시(최대 300초)를 같이 비운다.
    as_keys = {"as_note", "as_seq"} & set(payload)
    version = (result.body.get("resources") or [{}])[0].get("resulting_version")
    base_version = version - 1 if version is not None else None  # 엔진은 꼭 1 올린다. 묶인 AS 를 맞추며 더 오르기 전에 적어 둔다
    if not result.replayed and worker_keys and not main_row:
        version = _sync_linked_as_workers(db, order, actor_id, version)
    if not result.replayed and (worker_keys or load_changes or as_keys):
        _invalidate_shipment_after_workers(order)
    if not result.replayed and worker_keys and not main_row and captured.get("names"):  # 같은 요청 다시 보냄 = 알림 없음
        notify_installer_assigned(db, order, added_names(*captured["names"]), actor_user_id=actor_id)
    data: dict[str, Any] = {"version": version, "base_version": base_version, "mutation_receipt": result.read_receipt_id}
    saved_sd = getattr(order, "structured_data", None) if worker_keys else None
    if main_row and saved_sd is not None:
        saved_sd = main_view(saved_sd)  # 화면 칸이 본 시공자를 다시 그리게
    if worker_keys:
        data["construction_workers"] = order_names(saved_sd)
    if ITEM_WORKERS_KEY in worker_keys or (worker_keys and is_split(saved_sd)):
        # 같은 주문의 다른 칸을 다시 그리게 — 살아 있는 품목 전부 {참조: [이름]}(§5.3). 설정은 요청 캐시.
        data[ITEM_WORKERS_KEY] = item_workers_view(saved_sd, separate_map(load_erp_shipment_settings()))
    if captured.get("refs"):
        data["item_refs"] = captured["refs"]
    if _ITEM_LOAD_KEY in payload:
        # 같은 주문의 상차지 단추 · 칩을 다시 칠하게 — 살아 있는 제품 전부 {참조: 1|2} · 들르는 공장 · 알림 받은 이름(같은 요청 다시 보냄 = 알림 없음).
        notified = [] if result.replayed or not load_changes else _notify_load_change(db, order, load_changes, actor_id, actor_name)
        data.update(item_load=resolve_item_load(order), load_places=load_places(order), load_notified=notified)
    resp = jsonify({"success": True, "data": data})
    resp.headers["Cache-Control"] = "private, no-store"
    return resp
