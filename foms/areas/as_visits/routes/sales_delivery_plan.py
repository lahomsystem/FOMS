"""영업 택배로 보낼 주문을 찾고 어떻게 적을지 정한다."""

import datetime
import re
from typing import Any, Dict, Optional

from flask import g, jsonify
from sqlalchemy.orm import Session

from foms.areas.as_visits.routes.answers import _load_active_order
from foms.services.erp_display import normalize_manager_name
from foms.services.orders import sales_delivery_link as sdl
from foms.services.orders.sales_delivery_staff import is_freelancer_name, resolve_assignable_manager
from foms.services.orders.structured_put_guards import can_read_ref_order
from models import Order

# --------------------------------------------------------------------------- #
# AS 영업 전달 배정(sales_delivery) — 배정 / 재배정 / 확인 / 해제 / 전달 / 택배
# --------------------------------------------------------------------------- #
# 스펙: docs/specs/2026-09-09-as-sales-delivery-measurement-assignment-design.md §2·§5.
# 스키마·상태 판정은 순수 서비스(foms/services/orders/sales_delivery_link.py)가 SSOT 고,
# 여기서는 검증·기준 실측 주문 재조회·mutation 배선만 한다.
# `schedule.as_visit.schedule_link`(위 섹션)과 **다른 축**이다 — 서로 건드리지 않는다.
_SALES_DELIVERY_ACTIONS = (
    "assign", "reassign", "ack", "unassign", "deliver", "undeliver", "parcel", "parcel_cancel",
    "set_manager",
)

_SALES_DELIVERY_ACTION_LABELS = {
    "assign": "배정", "reassign": "재배정", "ack": "일정변경 확인", "unassign": "배정 해제",
    "deliver": "전달 완료", "undeliver": "전달 완료 취소",
    "parcel": "택배 전환", "parcel_cancel": "택배 전환 취소",
    "set_manager": "전달 담당 변경",
}

# 링크가 있어야만 성립하는 액션(없으면 409).
_SALES_DELIVERY_LINK_REQUIRED = ("reassign", "ack", "deliver", "undeliver", "set_manager")
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _iso_date_text(value: Any) -> Optional[str]:
    """날짜 값에서 'YYYY-MM-DD' 모양만 통과시킨다(varchar 오염값 '미정' 차단).

    Args:
        value: 날짜 원본(str/date/datetime/None).

    Returns:
        ISO 날짜 문자열 또는 None.
    """
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        return value.date().isoformat()
    if isinstance(value, datetime.date):
        return value.isoformat()
    text = str(value).strip()[:10]
    return text if _ISO_DATE_RE.match(text) else None


def _ref_measurement_date(ref: Order) -> Optional[str]:
    """기준 주문의 **현재** 실측일(Ds). ``order_schedule_dates`` 최솟값 우선.

    싱크 컬럼(``erp_measurement_date``)은 복수 실측 일정 중 첫 날짜만 담으므로 SSOT 가
    아니다. 행이 하나도 없을 때만 ``structured_data.schedule.measurement.date`` 를 읽고,
    거기 값이 리스트면 첫 날짜를 쓴다.

    Args:
        ref: 기준 실측 주문(활성 확인 완료).

    Returns:
        'YYYY-MM-DD' 문자열, 실측일이 하나도 없으면 None.
    """
    dates = sorted(
        value
        for value in (
            _iso_date_text(getattr(row, "date", None))
            for row in (getattr(ref, "schedule_dates", None) or [])
            if getattr(row, "kind", None) == "measurement"
        )
        if value
    )
    if dates:
        return dates[0]
    sd = ref.structured_data if isinstance(ref.structured_data, dict) else {}
    raw = ((sd.get("schedule") or {}).get("measurement") or {}).get("date")
    if isinstance(raw, (list, tuple)):
        raw = next((v for v in raw if _iso_date_text(v)), None)
    return _iso_date_text(raw)


def _ref_measurement_manager(ref: Order) -> Optional[str]:
    """기준 실측 주문의 담당자 표시명 스냅샷.

    ``structured_data.parties.manager`` 가 정본이고, 없으면 플랫 컬럼
    ``Order.manager_name`` 으로 폴백한다(둘 다 id 문자열일 수 있어 정규화한다).

    Args:
        ref: 기준 실측 주문.

    Returns:
        담당자 표시명, 없으면 None.
    """
    sd = ref.structured_data if isinstance(ref.structured_data, dict) else {}
    manager = (sd.get("parties") or {}).get("manager")
    raw = manager.get("name") if isinstance(manager, dict) else manager
    name = normalize_manager_name(raw, fallback=getattr(ref, "manager_name", "") or "")
    return name or None


def _current_measurement_date(db: Session, ref_order_id: Any) -> Optional[str]:
    """기준 주문 id 로 현재 실측일만 느슨하게 읽는다(없으면 None — 드리프트 판정용).

    ``ack``/``deliver`` 처럼 이미 걸린 링크를 다루는 액션은 기준 주문이 사라졌어도
    막지 않는다(그 상황의 정답은 해제이지 오류가 아니다). 그래서 여기서는 404 를
    만들지 않고 None 을 돌려 ``ref_gone`` 으로 흐르게 한다.

    Args:
        db: 요청 세션. ref_order_id: 링크에 적힌 기준 주문 id.

    Returns:
        'YYYY-MM-DD' 또는 None.
    """
    try:
        ref_id = int(ref_order_id)
    except (TypeError, ValueError):
        return None
    ref = db.get(Order, ref_id)
    if not ref or ref.status == "DELETED" or ref.deleted_at is not None:
        return None
    return _ref_measurement_date(ref)


def _resolve_sales_delivery_ref(db: Session, raw_ref_id: object, *, as_order_id: int):
    """기준 실측 주문을 검증·로드하고 실측일·담당자를 서버 기준으로 확정한다.

    클라이언트가 보낸 ``ref_date``/``ref_manager`` 는 채택하지 않는다 — 모달을 열어둔
    사이 실측일이 바뀌었을 수 있어 링크의 D0 가 처음부터 틀어진다(스펙 §5).

    Args:
        db: 요청 세션. raw_ref_id: 기준 주문 id 원본. as_order_id: 요청 대상 주문 id.

    Returns:
        ``((ref_order_id, ref_date, ref_manager), None)`` 또는 ``(None, (응답, 상태코드))``.
    """
    try:
        ref_id = int(raw_ref_id)
    except (TypeError, ValueError):
        return None, (jsonify({"success": False, "message": "기준 실측 주문 id가 필요합니다."}), 400)
    if ref_id == as_order_id:
        return None, (
            jsonify({"success": False, "message": "자기 자신에게 전달을 배정할 수 없습니다."}), 400)
    ref, err = _load_active_order(db, ref_id)
    # 읽을 수 없는 주문은 없는 주문과 같은 답 — 실측일 · 담당자 · 존재가 새지 않는다(D27 검토 2).
    if err or not can_read_ref_order(db, getattr(g, "current_user", None), ref_id):
        return None, (
            jsonify({"success": False, "message": "기준 실측 주문을 찾을 수 없습니다."}), 404)
    ref_date = _ref_measurement_date(ref)
    if not ref_date:
        return None, (
            jsonify({"success": False, "message": "기준 주문에 실측일이 없어 배정할 수 없습니다."}),
            400)
    ref_manager = _ref_measurement_manager(ref)
    if is_freelancer_name(db, ref_manager):
        return None, (
            jsonify({"success": False, "message": "프리랜서 실측 일정에는 태울 수 없습니다."}), 400)
    return (ref_id, ref_date, ref_manager), None


def _plan_sales_delivery(db: Session, order: Order, data: Dict[str, Any]):
    """요청을 검증해 실행 계획을 확정한다(쓰기 전 단계 — 잠금 없이 판단 가능한 것만).

    Args:
        db: 요청 세션. order: 대상 전달 건 주문. data: 요청 body.

    Returns:
        ``((action, ref_order_id, ref_date, ref_manager, ref_current_date, 기존 링크), None)``
        또는 ``(None, (응답, 상태코드))``.
    """
    action = str(data.get("action") or "").strip()
    if action not in _SALES_DELIVERY_ACTIONS:
        return None, (jsonify({"success": False, "message": "지원하지 않는 action 입니다."}), 400)
    existing = sdl.read_link(order.structured_data or {})
    if action in _SALES_DELIVERY_LINK_REQUIRED and existing is None:
        return None, (jsonify({"success": False, "message": "배정된 실측 일정이 없습니다."}), 409)
    if action in ("assign", "reassign"):
        raw_ref = data.get("ref_order_id")
        if raw_ref is None and existing is not None:
            raw_ref = existing.get("ref_order_id")
        resolved, err = _resolve_sales_delivery_ref(db, raw_ref, as_order_id=order.id)
        if err:
            return None, err
        ref_id, ref_date, ref_manager = resolved
        return (action, ref_id, ref_date, ref_manager, ref_date, existing), None
    ref_current = (
        _current_measurement_date(db, existing.get("ref_order_id")) if existing else None)
    if action == "set_manager":
        if existing.get("status") == sdl.STATUS_DELIVERED:
            return None, (
                jsonify({"success": False, "message": "이미 전달을 마친 건은 담당을 바꿀 수 없습니다."}), 409)
        picked = resolve_assignable_manager(db, data.get("manager_name"))
        if picked is None:
            return None, (jsonify({"success": False, "message": "고를 수 없는 담당입니다."}), 400)
        return (action, None, None, picked, ref_current, existing), None
    return (action, None, None, None, ref_current, existing), None
