"""주문 카드의 단계 표시와 일정 한 줄을 만든다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_rules.queries.card_files import count_attachments
from foms.areas.order_rules.service.card_attachments import (
    CONSTRUCTION_PRIORITY_STAGE_CODES,
    MEASUREMENT_PRIORITY_STAGE_CODES,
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
    """카드 머리에 붙는 짧은 단계 배지 글.

    ``STAGE_LABELS`` 의 이름을 좁은 배지에 맞게 **줄인 것**이다(주문접수→접수, 고객컨펌→컨펌). 줄임말만 두고 다른
    단계로 읽힐 글은 두지 않는다. ``CS`` 를 ``"AS"`` 로 적으면 CS 단계와 AS 를 가를 수 없다. 여기 없는 단계는
    원래 이름을 쓴다.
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
    """카드에 어느 일정을 먼저 보일지 정하려고 단계 이름을 맞춘다.

    영문 이름 · 한글 이름 · 잘게 나눈 이름(시공대기, 제작중)을 모두 읽는다. 화면에 보이는 잘게 나눈 이름이
    ``stage_code`` 보다 먼저라, 생산 · 시공 카드와 검색 결과가 같은 일정을 보인다.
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
    """앞뒤 빈칸을 뺀 일정 글. 비었거나 자리만 채운 글이면 None."""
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
    """휴대폰 카드에 보일 일정 하나를 고른다.

    도면 · 고객컨펌 · 생산 · 시공 단계는 시공일을, 접수 · 실측 단계는 실측일을 먼저 본다. 그 날짜가 없으면 있는
    날짜를 보인다.
    """
    code = _normalize_queue_stage_code(stage, stage_code)
    meas = _normalize_schedule_date(measurement_date)
    cons = _normalize_schedule_date(construction_date)

    if code in CONSTRUCTION_PRIORITY_STAGE_CODES:
        if cons:
            return {"label": "시공", "value": cons}
        if meas:
            return {"label": "실측", "value": meas}
    if code in MEASUREMENT_PRIORITY_STAGE_CODES:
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
    """검색 창의 작은 글에 쓰는 ``실측 YYYY-MM-DD`` 꼴의 글."""
    label = schedule.get("label")
    value = schedule.get("value")
    if label and value:
        return f"{label} {value}"
    return ""


def product_subtitle_from_sd(sd: dict) -> str | None:
    """카드의 작은 글에 쓰는 첫 제품 한 줄."""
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
    """주문 하나의 첨부 개수."""
    try:
        return int(count_attachments(db, order_id) or 0)
    except Exception:  # noqa: BLE001 — 개수를 못 읽으면 0 으로 보인다
        log_handled_exception("주문 첨부 개수를 세다가 실패했다")
        return 0


def single_attachment_count(db, order_id: int, sd: dict[str, Any]) -> int:
    """주문 하나의 첨부 개수. 여러 주문을 한꺼번에 셀 때처럼, 새것으로 바뀐 옛 도면은 뺀다.

    옛 도면을 찾다가 실패하면 빼지 않은 개수를 쓴다. 개수 하나 때문에 화면이 멈추지 않게 한다.
    ``_attachment_count`` 가 실패하면 0 을 주는 것과 같다.
    """
    raw = _attachment_count(db, order_id)
    try:
        return discount_superseded_drawing_rows(db, {order_id: raw}, {order_id: sd}).get(order_id, 0)
    except Exception:  # noqa: BLE001 — 옛 도면 빼기가 실패해도 원래 개수로 넘어간다
        log_handled_exception("mobile queue row: superseded drawing discount failed")
        return raw


def resolve_manager_phone_for_queue(
    parties: dict[str, Any] | None,
    *,
    manager_name: str = "",
    order=None,
    manager_phone_map: dict[str, str] | None = None,
) -> str:
    """담당자에게 걸 전화번호. 주문 문서의 전화를 먼저 보고, 없으면 출고 설정의 실측 담당자 목록에서 찾는다.

    manager_phone_map(이름마다의 연락처)을 주면 설정을 다시 읽지 않는다.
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
