"""주문 카드의 단계 표시와 일정 한 줄을 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_rules.service.card_attachments import (
    _CONSTRUCTION_PRIORITY_STAGE_CODES,
    _MEASUREMENT_PRIORITY_STAGE_CODES,
)
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.drawing_confirm_cleanup import discount_superseded_drawing_rows
from foms.services.error_logging import log_handled_exception
from foms.services.estimate_service import (
    resolve_manager_phone_from_map,
    resolve_manager_phone_from_measurement_settings,
)


def stage_badge_modifier(stage: str | None) -> str:
    """Map ERP stage label/code to foms-stage-badge BEM modifier suffix."""
    if not stage:
        return "--received"
    code = STAGE_NAME_TO_CODE.get(stage, stage)
    mapping = {
        "RECEIVED": "--received",
        "HAPPYCALL": "--happycall",
        "MEASURE": "--measure",
        "DRAWING": "--drawing",
        "CONFIRM": "--confirm",
        "PRODUCTION": "--production",
        "SHIPMENT": "--shipment",
        "CONSTRUCTION": "--construction",
        "CS": "--cs",
        "COMPLETED": "--completed",
    }
    return mapping.get(code, "--received")


def stage_badge_label(stage: str | None) -> str:
    """큐 카드 머리에 붙는 짧은 단계 배지 글자.

    정본은 ``foms.services.orders.erp_policy_constants.STAGE_LABELS`` 이고, 여기 표는
    좁은 배지에 들어가도록 줄인 **표시 전용 축약**이다(주문접수→접수, 고객컨펌→컨펌,
    생산·시공은 정본과 같음). 축약이 아니라 **다른 단계를 가리키는 값**은 두지 않는다 —
    예전에는 ``CS`` 를 ``"AS"`` 로 적어 CS 단계와 AS 처리가 화면에서 구분되지 않았다
    (2026-09-20 C-D3 에서 ``"CS"`` 로 고쳤다). 표에 없는 코드는 정본 라벨로 떨어진다.
    """
    if not stage:
        return "-"
    code = STAGE_NAME_TO_CODE.get(stage, stage)
    short = {
        "RECEIVED": "접수",
        "HAPPYCALL": "해피콜",
        "MEASURE": "실측",
        "DRAWING": "도면",
        "CONFIRM": "컨펌",
        "PRODUCTION": "생산",
        "SHIPMENT": "출고",
        "CONSTRUCTION": "시공",
        "CS": "CS",
        "COMPLETED": "완료",
    }
    return short.get(code, STAGE_LABELS.get(code, stage))


def _normalize_queue_stage_code(stage: str | None, stage_code: str | None) -> str:
    """
    Resolve canonical workflow code for queue-card schedule priority.

    Supports ERP codes, Korean stage labels, and sub-stages (시공대기, 제작중).
    Display sub-stage prefixes win over canonical ``stage_code`` so production/
    construction queue cards and search summaries stay aligned.
    """
    raw_stage = str(stage or "").strip()
    if raw_stage.startswith("시공"):
        return "CONSTRUCTION"
    if raw_stage.startswith("제작"):
        return "PRODUCTION"
    if raw_stage.startswith("출고"):
        return "SHIPMENT"

    raw_code = str(stage_code or "").strip()
    if raw_code and raw_code.upper() not in {"", "ERPORDER", "ERPBETA"}:
        return raw_code.upper()

    if not raw_stage:
        return ""

    mapped = STAGE_NAME_TO_CODE.get(raw_stage)
    if mapped:
        return mapped

    upper_stage = raw_stage.upper()
    if upper_stage in STAGE_LABELS:
        return upper_stage

    return upper_stage


def _normalize_schedule_date(value: str | None) -> str | None:
    """Return trimmed schedule text or None when empty/placeholder."""
    text = str(value or "").strip()
    if not text or text in {"-", "상담"}:
        return None
    return text


def resolve_queue_card_schedule(
    *,
    stage: str | None = None,
    stage_code: str | None = None,
    measurement_date: str | None = None,
    construction_date: str | None = None,
) -> dict[str, str | None]:
    """
    Pick one schedule row for mobile v2 queue cards (SSOT).

    Drawing/confirm/production/construction stages prefer 시공일; receive/measure
    stages prefer 실측일.
    Falls back to whichever date exists. Matches legacy v1 card intent with
    Korean sub-stage labels (시공대기, 제작대기).
    """
    code = _normalize_queue_stage_code(stage, stage_code)
    meas = _normalize_schedule_date(measurement_date)
    cons = _normalize_schedule_date(construction_date)

    if code in _CONSTRUCTION_PRIORITY_STAGE_CODES:
        if cons:
            return {"label": "시공", "value": cons}
        if meas:
            return {"label": "실측", "value": meas}
    if code in _MEASUREMENT_PRIORITY_STAGE_CODES:
        if meas:
            return {"label": "실측", "value": meas}
        if cons:
            return {"label": "시공", "value": cons}

    if meas:
        return {"label": "실측", "value": meas}
    if cons:
        return {"label": "시공", "value": cons}
    return {"label": None, "value": None}


def format_queue_card_schedule_summary(schedule: dict[str, str | None]) -> str:
    """Compact ``실측 2026-06-16`` string for search overlay subtitles."""
    label = schedule.get("label")
    value = schedule.get("value")
    if label and value:
        return f"{label} {value}"
    return ""


def product_subtitle_from_sd(sd: dict) -> str | None:
    """First product line summary for queue card subtitle."""
    items = sd.get("items") or []
    if not items:
        return None
    first = items[0] if isinstance(items[0], dict) else {}
    name = first.get("product_name") or first.get("name") or ""
    if not name:
        return None
    if len(items) > 1:
        return f"{name} 외 {len(items) - 1}건"
    return str(name)


def _attachment_count(db, order_id: int) -> int:
    """Count attachments for a single order."""
    try:
        from models import OrderAttachment
        from sqlalchemy import func

        row = (
            db.query(func.count(OrderAttachment.id))
            .filter(OrderAttachment.order_id == order_id)
            .scalar()
        )
        return int(row or 0)
    except Exception:
        return 0


def _single_attachment_count(db, order_id: int, sd: dict[str, Any]) -> int:
    """단건 첨부 개수 — R3: 배치처럼 교체된 옛 도면 행을 빼고 센다(배치 == 단건).

    옛 도면 빼기 조회가 실패하면 원래 개수로 넘어간다(fail-open) — 개수 하나 때문에 행 전체가
    500 이 되지 않게 한다. ``_attachment_count`` 가 실패하면 0 을 돌려주는 것과 같은 결.
    """
    raw = _attachment_count(db, order_id)
    try:
        return discount_superseded_drawing_rows(db, {order_id: raw}, {order_id: sd}).get(order_id, 0)
    except Exception:
        log_handled_exception("mobile queue row: superseded drawing discount failed")
        return raw


def resolve_manager_phone_for_queue(
    parties: dict[str, Any] | None,
    *,
    manager_name: str = "",
    order=None,
    manager_phone_map: dict[str, str] | None = None,
) -> str:
    """Resolve manager tel: target — structured_data phone, then 출고 설정 실측담당자 목록.

    manager_phone_map(사전 구축된 이름→연락처)이 주어지면 설정 재조회 없이 사용한다(N+1 제거).
    """
    parties = parties if isinstance(parties, dict) else {}
    manager = parties.get("manager") or {}
    if not isinstance(manager, dict):
        # 옛 데이터: parties.manager 가 이름 문자열이나 숫자(스칼라)인 경우 — 큐 전체 500 을 막는다.
        manager = {"name": manager} if isinstance(manager, str) else {}
    name = (
        (manager_name if manager_name and manager_name != "-" else "")
        or manager.get("name")
        or getattr(order, "manager_name", None)
        or ""
    )
    phone = str(manager.get("phone") or "").strip()
    if manager_phone_map is not None:
        resolved = resolve_manager_phone_from_map(str(name).strip(), manager_phone_map)
    else:
        resolved = resolve_manager_phone_from_measurement_settings(str(name).strip())
    return resolved or phone
