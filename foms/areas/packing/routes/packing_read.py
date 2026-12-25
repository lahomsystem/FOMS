"""packing.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable

from flask import jsonify, request, session

from foms.areas.packing.queries import packing_factory as pf
from foms.areas.packing.queries.packing_access import (
    can_view_packing,
    packing_factories,
    single_factory_can_check,
)
from foms.areas.packing.queries.packing_items import day_rows
from foms.areas.packing.queries.packing_items import (
    derive_packing_items as _derive_packing_items,
)
from foms.areas.packing.schemas import packing_factory
from foms.areas.packing.schemas.packing import _DAY
from foms.areas.packing.schemas.packing_access import PACKING_DENIED_MESSAGE
from foms.core.auth import get_request_user, get_user_by_id
from foms.core.db import get_db
from foms.services.shipment_dashboard_helpers import visible_items_for_dates
from models import Order


def _can_edit_packing(user: Any) -> bool:
    """출고 패킹 체크리스트를 열(GET) 수 있는 사용자인지 — ``packing_access.can_view_packing`` 한 곳.

    쓰기 정책(``PACKING_WRITE`` 문지기 ``can_write_packing``)이 받는 사람은 모두 읽는다(생산팀 파트 계정 · 반장 포함). 거기에
    예전 읽기 문이 열어 주던 출고 · CS(회계) · 영업 · 시공 팀 직원 · 매니저 · 조회 전용(VIEWER)은 보기만 그대로 두고, 팀과 상관없이 켜진
    MANAGER 도 보기만 연다(2026-11-25).
    """
    return can_view_packing(user)


def _packing_edit_required(f: Callable[..., Any]) -> Callable[..., Any]:
    """출고 패킹 read/write 권한 데코레이터(모듈 로컬 — 통합 후보).

    로그인 세션이 없으면 401, 권한 팀이 아니면 403 JSON을 반환한다.
    """

    @wraps(f)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        user = get_user_by_id(session.get("user_id"))
        if not user:
            return jsonify({"success": False, "error": "로그인이 필요합니다."}), 401
        if not _can_edit_packing(user):
            return jsonify({"success": False, "error": PACKING_DENIED_MESSAGE}), 403
        return f(*args, **kwargs)

    return wrapped


def _load_packing_items(sd: dict[str, Any]) -> tuple[list[dict[str, Any]], bool]:
    """저장된 패킹 items를 반환한다. 없으면 파생(저장 안 함).

    Returns:
        ``(items, persisted)`` — persisted가 ``False``면 파생 결과.
    """
    shipment = sd.get("shipment")
    if isinstance(shipment, dict):
        packing = shipment.get("packing")
        if isinstance(packing, dict) and isinstance(packing.get("items"), list):
            return packing["items"], True
    return _derive_packing_items(sd), False


def _packing_payload(
    items: list[dict[str, Any]],
    persisted: bool,
    departed_at: str | None = None,
    departed_by_name: str | None = None,
    can_check: list[int] | None = None,
) -> dict[str, Any]:
    """API 응답 data 블록을 구성한다(출발 보고 상태 departed_* 포함).

    ``can_check`` = 이 사람이 체크할 수 있는 공장들(``packing_access.single_factory_can_check`` — 공장 꼴 응답과 같은 뜻). 빈 목록이면
    화면(``foms-packing.js``)이 보기만 꼴(체크칸 꺼짐 · 누락 신고 · 줄 더하기 없음 · 출발 보고 꺼짐)으로 그린다.
    """
    checked = sum(1 for it in items if isinstance(it, dict) and it.get("checked"))
    issues = sum(1 for it in items if isinstance(it, dict) and it.get("issue"))
    return {
        "items": items,
        "checked_count": checked,
        "issues_count": issues,
        "total": len(items),
        "persisted": persisted,
        "departed_at": departed_at,
        "departed_by_name": departed_by_name,
        "can_check": list(can_check or []),
    }


def _for_day(order: Any, data: dict[str, Any]) -> dict[str, Any]:
    """``?date=`` 가 있으면 그날 시공 품목 줄만 보낸다(사장님 2026-12-11 '패킹 목록 창도 그날 것만').

    저장은 늘 전체 목록에 하고(체크는 줄 열쇠로 찾는다) 응답 목록과 숫자만 그날 것으로 줄인다. 공장 꼴은 도면 장 단위라 그대로.
    """
    day = str(request.args.get("date") or "")
    rows = data.get("items")
    if not _DAY.match(day) or not isinstance(rows, list) or data.get("layout") == packing_factory.LAYOUT_FACTORY:
        return data
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    kept = day_rows(sd, rows, visible_items_for_dates(order, target_date=day))
    if len(kept) == len(rows):
        return data
    return {**data, **_packing_payload(kept, data.get("persisted", False), data.get("departed_at"),
                                       data.get("departed_by_name"), data.get("can_check"))}


@_packing_edit_required
def api_shipment_packing_get(order_id: int):
    """출고 패킹 체크리스트 조회(없으면 items[]에서 파생, 저장하지 않음)."""
    db = get_db()
    order = db.query(Order).filter(Order.id == order_id, Order.active_filter()).first()
    if not order:
        return jsonify({"success": False, "error": "주문을 찾을 수 없습니다."}), 404
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    return jsonify({"success": True, "data": _for_day(order, _read_payload(sd))})


def _read_payload(sd: dict[str, Any]) -> dict[str, Any]:
    """응답 data — 공장 꼴이면 공장 묶음(packing_factory, 이 요청이 이미 읽은 사용자로 공장 몫), 아니면 지금 꼴 그대로(칸 · 쿼리 그대로)."""
    user = get_request_user(session.get("user_id"))
    if pf.is_factory_layout(sd):
        return pf.factory_payload(sd, packing_factories(user))
    items, persisted = _load_packing_items(sd)
    shipment = sd.get("shipment") if isinstance(sd, dict) else None
    packing = shipment.get("packing") if isinstance(shipment, dict) else None
    departed_at = packing.get("departed_at") if isinstance(packing, dict) else None
    departed_by_name = packing.get("departed_by_name") if isinstance(packing, dict) else None
    return _packing_payload(items, persisted, departed_at, departed_by_name, single_factory_can_check(user))
