"""고른 날의 현장 일을 종류와 시간대로 묶는다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import false, or_

from foms.areas.board.queries.days import _construction_on, _measure_on
from foms.areas.board.queries.tower import _construction_dates_of, _tower_base_query
from foms.areas.board.service.tower_amounts import split_price_by_day
from foms.areas.board.service.tower_rules import (
    DOW_KR,
    _apply_mine_only,
    _as_visit_order_ids_for_date,
    _construction_readiness,
    _measure_readiness,
    _stage_code_of,
    _today_total,
)
from foms.services.erp_display import (
    _ensure_dict,
    erp_shipping_price_from_structured,
    get_today_kst,
)
from foms.services.measurement_time import measurement_glance_time_key
from foms.services.orders.glance_rules import items_label, man_label
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.partners.schedule_request import wish_day_request
from models import Order


_KIND_LABEL = {"as": "AS", "construction": "시공", "measure": "실측"}
_KIND_SCHEDULE = {"as": "as_visit", "construction": "construction", "measure": "measurement"}


def _orders_on(base: Any, date_iso: str, field_type: str, limit: int) -> tuple[list[Any], set[int]]:
    """그날 현장에 나가는 주문들과, 그 가운데 AS 방문이 잡힌 주문 번호."""
    as_ids: list[int] = []
    if field_type == "measure":
        date_filter = _measure_on([date_iso])
    elif field_type == "construction":
        date_filter = _construction_on([date_iso])
    elif field_type == "as":
        as_ids = _as_visit_order_ids_for_date(base, date_iso)
        date_filter = Order.id.in_(as_ids)
    else:
        as_ids = _as_visit_order_ids_for_date(base, date_iso)
        date_filter = or_(
            _measure_on([date_iso]),
            _construction_on([date_iso]),
            Order.id.in_(as_ids) if as_ids else false(),
        )
    rows = (
        base.filter(date_filter)
        .order_by(Order.erp_construction_date.desc().nullslast(), Order.created_at.desc())
        .limit(limit)
        .all()
    )
    return rows, set(as_ids)


def _construction_ids_on(base: Any, date_iso: str) -> set[int]:
    """그날 시공하는 주문 번호. 여러 날 시공은 첫 날짜 칸만 봐서는 알 수 없어 따로 묻는다."""
    return {int(r[0]) for r in base.filter(_construction_on([date_iso])).with_entities(Order.id).all()}


def _kind_of(order_id: int, field_type: str, cons_ids: set[int], as_ids: set[int]) -> str:
    """이 주문이 그날 하는 일. 시공과 AS 방문이 겹친 날은 시공이다."""
    if field_type in ("construction", "as"):
        return field_type
    if order_id in cons_ids:
        return "construction"
    return "as" if field_type == "all" and order_id in as_ids else "measure"


def _readiness(order: Any, sd: dict[str, Any], kind: str, request: Any, day_offset: int) -> tuple[str, str]:
    """준비가 됐는지 알리는 신호등의 색과 글."""
    if kind == "as":
        return "ok", ""
    if request:
        return "warn", "협력사 희망 · 확정 대기"
    if kind == "construction":
        return _construction_readiness(order, sd, day_offset=day_offset)
    return _measure_readiness(order, sd)


def _amount_fields(sd: dict[str, Any], kind: str, date_iso: str, cons_dates: list[str]) -> dict[str, Any]:
    """그날 몫의 출고가. 여러 날 시공하면 날수로 나누고 전체 금액은 글로 덧붙인다."""
    total = erp_shipping_price_from_structured(sd) if kind == "construction" else None
    amount, split_label = total, ""
    if total and len(cons_dates) > 1:
        amount = split_price_by_day(total, cons_dates, date_iso)
        split_label = f"{len(cons_dates)}일 나눔 · 전체 {man_label(total)}" if amount else ""
    return {"amount": amount, "amount_label": man_label(amount), "amount_split_label": split_label}


def _field_row(order: Any, kind: str, date_iso: str, day_offset: int, cons_dates: list[str]) -> dict[str, Any]:
    """현장 목록의 한 줄."""
    sd = _ensure_dict(getattr(order, "structured_data", None))
    sched = (sd.get("schedule") or {}).get(_KIND_SCHEDULE[kind]) or {}
    # 협력사가 바란 시공일이 아직 확정되지 않았으면 시간도 협력사가 바란 시간을 보인다.
    request = (wish_day_request(sd, _stage_code_of(order, sd))
               if kind == "construction" and getattr(order, "partner_org_id", None) else None)
    state, label = _readiness(order, sd, kind, request, day_offset)
    parties = sd.get("parties") or {}
    site = sd.get("site") or {}
    time_text = str((request or sched).get("time") or "").strip() or None
    return {
        "id": order.id,
        "name": (parties.get("customer") or {}).get("name") or "-",
        "type": _KIND_LABEL[kind],
        "type_code": kind,
        "time": time_text,
        "time_group": _time_group(time_text),
        "addr": site.get("address_full") or site.get("address_main") or "-",
        "manager": manager_label_from_parties(parties) or getattr(order, "manager_name", None) or "-",
        "phone": str((parties.get("customer") or {}).get("phone") or "").strip(),
        "items_label": "" if kind == "measure" else items_label(sd),
        **_amount_fields(sd, kind, date_iso, cons_dates),
        "readiness_state": state,
        "readiness_label": label,
    }


def _field_ops_for_date(
    base: Any,
    date_iso: str,
    *,
    field_type: str = "all",
    limit: int = 100,
    today: datetime.date | None = None,
) -> list[dict[str, Any]]:
    """그날의 실측 · 시공 · AS 방문과 준비 신호등. 시공부터, 그 안에서는 이른 시간부터.

    `field_type` 은 'measure' · 'construction' · 'as' · 'all'(전부) 가운데 하나다.
    `limit` 을 넘는 일은 싣지 않는다. 건수는 부르는 쪽이 따로 모두 센다.
    """
    rows, as_ids = _orders_on(base, date_iso, field_type, limit)
    cons_ids = _construction_ids_on(base, date_iso) if field_type == "all" else set()
    # 여러 날 시공하는 주문의 날수를 한 번에 묻는다.
    cons_dates_of = _construction_dates_of(base, [int(getattr(o, "id", 0) or 0) for o in rows])
    try:
        day_offset = (datetime.date.fromisoformat(date_iso) - (today or get_today_kst())).days
    except ValueError:
        day_offset = 0
    out = []
    for order in rows:
        order_id = int(getattr(order, "id", 0) or 0)
        kind = _kind_of(order_id, field_type, cons_ids, as_ids)
        out.append(_field_row(order, kind, date_iso, day_offset, cons_dates_of.get(order_id, [])))
    out.sort(key=_field_ops_sort_key)
    return out


_FIELD_TYPE_ORDER = {"construction": 0, "measure": 1, "as": 2}
_FIELD_TYPE_TITLE = {"construction": "시공", "measure": "실측", "as": "AS"}


def _field_ops_sort_key(row: dict[str, Any]) -> tuple[int, tuple[int, int, int]]:
    """현장 목록 정렬: 시공 → 실측 → AS, 그 안에서 방문 시각 이른 순(시각 미정은 맨 뒤).

    시각은 자유 텍스트("오전", "2~3시 이후", None)라 문자열 비교를 하면 "99:99"(미정)가
    "오전"·"오후"보다 앞서고 "3~4시"가 "18:00" 뒤로 간다. 실측 체크리스트와 같은 키를 쓴다.
    """
    return (_FIELD_TYPE_ORDER.get(row["type_code"], 3), measurement_glance_time_key(row["time"]))


def _time_group(time_text: str | None) -> str:
    """방문 시각 원문 → 묶음 머리('오전'|'오후'|'종일'|'시간 미정'). 정렬 키와 같은 판정."""
    bucket, minutes, _ = measurement_glance_time_key(time_text)
    if bucket == 0:
        return "오전" if minutes < 12 * 60 else "오후"
    return {1: "오후", 2: "종일"}.get(bucket, "시간 미정")


def _field_sections(rows: list[dict[str, Any]], day_offset: int) -> list[dict[str, Any]]:
    """정렬된 행 → 종류 묶음(시공·실측·AS) × 시간 묶음. 시공 묶음은 출고가 합·출고 전 띠를 싣는다."""
    sections: list[dict[str, Any]] = []
    for row in rows:
        if not sections or sections[-1]["type_code"] != row["type_code"]:
            sections.append({
                "type_code": row["type_code"],
                "title": _FIELD_TYPE_TITLE.get(row["type_code"], row["type"]),
                "count": 0,
                "amount": 0,
                "unshipped": 0,
                "groups": [],
            })
        section = sections[-1]
        section["count"] += 1
        section["amount"] += int(row.get("amount") or 0)
        if row["readiness_label"] == "출고 전":
            section["unshipped"] += 1
        if not section["groups"] or section["groups"][-1]["label"] != row["time_group"]:
            section["groups"].append({"label": row["time_group"], "rows": []})
        section["groups"][-1]["rows"].append(row)
    for section in sections:
        section["amount_label"] = man_label(section.pop("amount"))
        section["unshipped_when"] = "오늘" if day_offset == 0 else ("내일" if day_offset == 1 else "")
    return sections


def _type_counts_for_date(base: Any, date_iso: str) -> tuple[int, int, int]:
    """(실측 건수, 시공 건수, AS 방문 건수) — 표시 limit과 무관한 정확 카운트(복수 일정 포함)."""
    measure = int(base.filter(_measure_on([date_iso])).count() or 0)
    construction = int(base.filter(_construction_on([date_iso])).count() or 0)
    as_count = len(_as_visit_order_ids_for_date(base, date_iso))
    return measure, construction, as_count


def _day_label(date_iso: str, today: datetime.date) -> str:
    """그날 목록 시트 제목 'M월 D일 (요일)'. 오늘 여부는 호출부가 is_today 배지로 따로 싣는다."""
    try:
        d = datetime.date.fromisoformat(date_iso)
    except (TypeError, ValueError):
        return "현장 일정"
    return f"{d.month}월 {d.day}일 ({DOW_KR[d.weekday()]})"


def build_field_ops_for_day(
    db: Any,
    current_user: Any,
    date_iso: str,
    *,
    field_type: str = "all",
    mine_only: bool = False,
    today: datetime.date | None = None,
) -> dict[str, Any]:
    """특정 날짜 현장 일정 페이로드 (인라인 탭/주간 타일 클릭 ajax용)."""
    today = today or get_today_kst()
    base = _tower_base_query(db, current_user)
    if mine_only:
        base = _apply_mine_only(base, current_user)
    rows = _field_ops_for_date(base, date_iso, field_type=field_type, today=today)
    measure_count, construction_count, as_count = _type_counts_for_date(base, date_iso)
    try:
        day_offset = (datetime.date.fromisoformat(date_iso) - today).days
    except ValueError:
        day_offset = 0
    if field_type == "measure":
        count = measure_count
    elif field_type == "construction":
        count = construction_count
    elif field_type == "as":
        count = as_count
    else:
        count = _today_total(base, date_iso)
    construction_amount = sum(int(r.get("amount") or 0) for r in rows if r["type_code"] == "construction")
    return {
        "rows": rows,
        "sections": _field_sections(rows, day_offset),
        "count": count,
        "measure_count": measure_count,
        "construction_count": construction_count,
        "as_count": as_count,
        "amount_label": man_label(construction_amount) or "0원",
        "label": _day_label(date_iso, today),
        "iso": date_iso,
        "is_today": day_offset == 0,
    }
