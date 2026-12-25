"""고칠 수 있는 칸의 이름과 값을 다듬는 법."""

from __future__ import annotations

from typing import Any

from foms.services.erp_display import _normalize_date_to_yyyymmdd
from foms.services.orders.status_constants import STATUS
from foms.services.orders.structured_data_readers import (
    normalize_construction_workers as _normalize_construction_workers_value,
)
from models import Order

ORDER_UPDATE_ALLOWED_FIELDS = [
    "manager_name",
    "scheduled_date",
    "status",
    "shipping_scheduled_date",
    "completion_date",
    "measurement_completed",
    "regional_sales_order_upload",
    "regional_blueprint_sent",
    "regional_order_upload",
    "regional_cargo_sent",
    "regional_construction_info_sent",
    "as_received_date",
    # STATE-AS-01: as_completed_date 의 generic write(order.status/workflow.stage 를
    # AS_COMPLETED 로 덮던 AS main stage 복구 antipattern)는 제거됐다. 다만 AS 대시보드·
    # 태블릿 비교화면의 완료 버튼은 이 필드를 여기로 보내므로(전용 /as/complete 는 UI
    # 호출자 0), 허용은 유지하되 canonical AS cycle command 로 위임한다
    # (:func:`_bridge_as_completed_date`) — 직접 상태 쓰기는 이 파일에 없다.
    "as_completed_date",
    "as_visit_date",
    # AS 방문 가능시간(평일/주말·시간대) — schedule.as_visit.availability (SSOT:
    # foms/services/orders/as_availability.py)
    "as_visit_availability",
    "as_pending",
    "as_blueprint",
    "sales_delivery",
    "measurement_date",
    "regional_memo",
    "construction_type",
    "is_cabinet",
    # cabinet_status·shipping_fee → STORAGE-WRITER-01 typed adapter(storage.py:
    # update_storage_field)로 이관, generic coercion 경로 제거.
    "construction_workers",
]

# as_content/as_content_2 는 쓰기 퇴역(T12) — 신규 AS 기록은 as_log(POST /as/log)만
# 받는다. 두 필드는 legacy 읽기 전용으로 남아 최초 append 때 as_log 로 영구화된다.
STRUCTURED_SYNC_FIELDS = {
    "as_visit_date",
    "as_visit_availability",
    "as_pending",
    "as_blueprint",
    "sales_delivery",
    "construction_workers",
}

#: 평면 컬럼을 바꾸는 필드 → 원장 path. 평면 컬럼은 **점 없는 컬럼명**을 쓴다(ORDER-FLAG-01
#: 확정 규약). ``_LEDGER_SD_TWIN`` 에 있는 필드는 같은 저장에서 sd 쌍둥이가 함께 바뀌므로,
#: 그 sd 경로가 diff 에 실렸으면 평면 행을 만들지 않는다 — 한 번의 변경이 경로 2벌로
#: 쪼개지면 감사 화면의 ``path_template`` 필터가 반쪽만 잡는다.
_LEDGER_FLAT_PATHS: dict[str, str] = {
    "status": "status",
    "manager_name": "manager_name",
    "measurement_date": "measurement_date",
    "scheduled_date": "scheduled_date",
    "shipping_scheduled_date": "shipping_scheduled_date",
    "completion_date": "completion_date",
    "as_received_date": "as_received_date",
    "regional_memo": "regional_memo",
    "construction_type": "construction_type",
    "is_cabinet": "is_cabinet",
    "measurement_completed": "measurement_completed",
    "regional_sales_order_upload": "regional_sales_order_upload",
    "regional_blueprint_sent": "regional_blueprint_sent",
    "regional_order_upload": "regional_order_upload",
    "regional_cargo_sent": "regional_cargo_sent",
    "regional_construction_info_sent": "regional_construction_info_sent",
}

#: 같은 저장에서 함께 쓰이는 sd 쌍둥이 경로(중복 억제용). 비ERP 주문은 sd 를 아예 읽지
#: 않으므로 쌍둥이가 없고, 그때만 평면 경로가 유일한 기록이 된다.
_LEDGER_SD_TWIN: dict[str, str] = {
    # ``status`` 는 여기 **없다**(2026-08-26 CEO 판정). ``order.status`` 와 ``workflow.stage``
    # 는 일부러 분리된 두 축이다 — AS 접수 주문은 status 가 AS 로 바뀌어도 workflow.stage 는
    # MEASURE 로 남는다(``stage_override.as_overlay_status`` docstring 이 SSOT). 쌍둥이로
    # 묶어 평면 행을 억제하면 **한 저장에서 함께 바뀐 두 값 중 하나가 통째로 사라진다.**
    "manager_name": "parties.manager.name",
    "measurement_date": "schedule.measurement.date",
    "scheduled_date": "schedule.construction.date",
}

#: ``structured_data`` 에는 없지만 주문 화면이 저장할 때 함께 보내는 평면 컬럼. 여기서 바꾸면 먼저 열어 둔 주문 화면의
#: 값이 옛것이 되므로 주문 번호를 올린다.
_ORDER_FORM_COLUMNS: frozenset[str] = frozenset({"construction_type", "shipping_scheduled_date"})

#: 불리언 컬럼 — ``None`` 과 ``False`` 는 같은 뜻이라 op 는 항상 ``set`` 이다.
_LEDGER_BOOL_FIELDS: frozenset[str] = frozenset({
    "is_cabinet",
    "measurement_completed",
    "regional_sales_order_upload",
    "regional_blueprint_sent",
    "regional_order_upload",
    "regional_cargo_sent",
    "regional_construction_info_sent",
})


def _ledger_text_value(value: Any) -> str | None:
    """평면 컬럼의 원장 비교값(빈값은 ``None`` 으로 접는다).

    컬럼마다 빈값이 ``None`` 이기도 하고 ``''`` 이기도 하다. 둘을 같은 뜻으로 접어야
    빈값→빈값 저장이 가짜 변경으로 기록되지 않는다.

    Args:
        value: 컬럼에서 읽은 원시 값.

    Returns:
        문자열, 또는 빈값이면 ``None``.
    """
    if value is None:
        return None
    text_value = value if isinstance(value, str) else str(value)
    return text_value or None


def _ledger_flat_change(order: Order, field: str, before_raw: Any) -> dict[str, Any] | None:
    """평면 컬럼 1개의 원장 change dict 를 만든다(변경 없으면 ``None``).

    Args:
        order: setattr 이 끝난 주문(현재값 출처).
        field: 요청 필드명.
        before_raw: 쓰기 **전에** 떠 둔 컬럼 값.

    Returns:
        ``{'path','before','after','op'}`` 또는 값이 그대로면 ``None``.
    """
    path = _LEDGER_FLAT_PATHS.get(field)
    if not path:
        return None
    after_raw = getattr(order, field, None)
    if field in _LEDGER_BOOL_FIELDS:
        # 요청 값은 아직 flush 전이라 "true"/1 같은 원시 표현일 수 있다. 컬럼 타입에 기대지
        # 않고 요청 해석과 같은 규칙으로 접는다(bool("false") 가 True 인 함정 회피).
        before_bool = _coerce_bool_value(before_raw) if before_raw is not None else False
        after_bool = _coerce_bool_value(after_raw) if after_raw is not None else False
        if before_bool == after_bool:
            return None
        return {"path": path, "before": before_bool, "after": after_bool, "op": "set"}
    before_text = _ledger_text_value(before_raw)
    after_text = _ledger_text_value(after_raw)
    if before_text == after_text:
        return None
    op = "add" if before_text is None else ("clear" if after_text is None else "set")
    return {"path": path, "before": before_text, "after": after_text, "op": op}


def ensure_path(parent: dict[str, Any], key: str) -> dict[str, Any]:
    """Return a mutable child mapping, creating it when missing."""
    if key not in parent or not isinstance(parent.get(key), dict):
        parent[key] = {}
    child = parent[key]
    if not isinstance(child, dict):
        parent[key] = {}
        child = parent[key]
    return child


def _clear_as_pending_if_both_as_dates_empty(order: Order, structured_data: dict[str, Any]) -> bool:
    """접수일과 schedule.as_visit.date가 모두 비면 미결 플래그를 끈다.

    미결 버튼이 방문일 기준이지만, 접수·방문이 모두 소거되면 AS 접수 화면으로
    원상복구해야 하므로 JSONB 진실값(shipment.as_pending)을 직접 정리한다.
    """
    shipment = structured_data.get("shipment") or {}
    if not isinstance(shipment, dict) or shipment.get("as_pending") is not True:
        return False
    received = getattr(order, "as_received_date", None)
    if str(received or "").strip():
        return False
    schedule = structured_data.get("schedule")
    visit_raw = ""
    if isinstance(schedule, dict):
        visit_block = schedule.get("as_visit")
        if isinstance(visit_block, dict):
            visit_raw = visit_block.get("date")
    if str(visit_raw or "").strip():
        return False
    if str(getattr(order, "as_visit_date", None) or "").strip():
        return False
    ensure_path(structured_data, "shipment")["as_pending"] = False
    return True


def _as_date_changed(old_value: Any, new_value: Any) -> bool:
    """AS 날짜 두 값이 실제로 다른지 판정(표기 차이는 무시, 빈 값끼리는 같음).

    Args:
        old_value: 변경 전 값(컬럼 또는 structured_data 스냅샷).
        new_value: 요청이 보낸 값.

    Returns:
        정규화 후 다르면 True.
    """
    return (_normalize_date_to_yyyymmdd(old_value) or "") != (
        _normalize_date_to_yyyymmdd(new_value) or ""
    )


def _coerce_bool_value(value: Any) -> bool:
    """Interpret form and JSON boolean values consistently."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    return str(value).strip().lower() in ("1", "true", "yes", "y", "on")


def _build_order_update_response(
    order: Order,
    field: str,
    fallback_value: Any,
    structured_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build the legacy response payload for update_order_field."""
    shipment = (structured_data.get("shipment") or {}) if structured_data else {}
    schedule = (structured_data.get("schedule") or {}) if structured_data else {}
    as_visit = (schedule.get("as_visit") or {}) if isinstance(schedule, dict) else {}

    if field == "as_pending":
        normalized_value = shipment.get("as_pending") is True
    elif field == "as_blueprint":
        normalized_value = shipment.get("as_blueprint") is True
    elif field == "sales_delivery":
        normalized_value = shipment.get("sales_delivery") is True
    elif field == "construction_workers":
        normalized_value = _normalize_construction_workers_value(
            shipment.get("construction_workers")
        )
    elif field == "as_visit_date":
        normalized_value = as_visit.get("date") or ""
    else:
        normalized_value = getattr(order, field, fallback_value)

    status = getattr(order, "status", None)
    status_label = STATUS.get(status, status) if isinstance(status, str) else status
    return {
        "success": True,
        "message": "정보가 업데이트되었습니다.",
        "normalized_value": normalized_value if normalized_value is not None else "",
        "status": status,
        "status_label": status_label,
        "as_completed_date": getattr(order, "as_completed_date", None) or "",
        "as_visit_date": getattr(order, "as_visit_date", None) or "",
        "as_pending": shipment.get("as_pending") is True,
        "as_blueprint": shipment.get("as_blueprint") is True,
        "sales_delivery": shipment.get("sales_delivery") is True,
        "construction_workers": _normalize_construction_workers_value(
            shipment.get("construction_workers")
        ),
    }
