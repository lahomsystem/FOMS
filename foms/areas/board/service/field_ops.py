"""고른 날의 현장 일을 종류와 시간대로 묶는다."""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import false, or_

from foms.areas.board.queries.tower import _construction_dates_of, _tower_base_query
from foms.areas.board.service.tower_amounts import split_price_by_day
from foms.areas.board.service.tower_rules import (
    DOW_KR,
    _apply_mine_only,
    _as_visit_order_ids_for_date,
    _construction_on,
    _construction_readiness,
    _measure_on,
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


def _field_ops_for_date(
    base: Any,
    date_iso: str,
    *,
    field_type: str = "all",
    limit: int = 100,
    today: datetime.date | None = None,
) -> list[dict[str, Any]]:
    """특정 날짜의 실측/시공/AS 약속 + 준비도 신호등 (시공 우선, 시간순).

    field_type: 'measure'(실측만) | 'construction'(시공만) | 'as'(AS만) | 'all'(전부).
    limit는 한 날짜에 실무상 도달 불가능한 상한(=그날 전체 로딩 보장).
    """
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
    # 'all' 행 분류용 시공 id 집합 — 복수 시공일도 당일 여부를 정확 판정(컬럼 첫 날짜 비교 금지).
    cons_id_set: set[int] = set()
    if field_type == "all":
        cons_id_set = {
            int(r[0])
            for r in base.filter(_construction_on([date_iso])).with_entities(Order.id).all()
        }
    as_id_set = set(as_ids)
    # 여러 날 시공 주문은 출고가를 시공일 수로 나눠 그날 몫만 보인다(한 번의 조회로 그날 주문들의 시공일 전부)
    cons_dates_of = _construction_dates_of(base, [int(getattr(o, "id", 0) or 0) for o in rows])
    try:
        day_offset = (datetime.date.fromisoformat(date_iso) - (today or get_today_kst())).days
    except ValueError:
        day_offset = 0
    out: list[dict[str, Any]] = []
    for order in rows:
        sd = _ensure_dict(getattr(order, "structured_data", None))
        order_id = int(getattr(order, "id", 0) or 0)
        is_as_visit = order_id in as_id_set
        is_as_only_visit = (
            field_type == "as"
            or (
                field_type == "all"
                and is_as_visit
                and order_id not in cons_id_set
            )
        )
        if field_type == "measure":
            is_cons = False
        elif field_type == "construction":
            is_cons = True
        elif field_type == "as":
            is_cons = True
        elif is_as_only_visit:
            is_cons = True
        else:
            is_cons = order_id in cons_id_set
        schedule_key = "as_visit" if is_as_only_visit else ("construction" if is_cons else "measurement")
        sched = (sd.get("schedule") or {}).get(schedule_key) or {}
        # 확정 대기 협력사 희망 시공일 — 시간은 희망 시간, 칩은 '확정 대기'(출고가는 달력 칸과 같이 싣는다)
        request = (wish_day_request(sd, _stage_code_of(order, sd))
                   if is_cons and not is_as_only_visit and getattr(order, "partner_org_id", None) else None)
        if request:
            sched = request
        if is_as_only_visit:
            state, label = ("ok", "")
        elif request:
            state, label = ("warn", "협력사 희망 · 확정 대기")
        elif is_cons:
            state, label = _construction_readiness(order, sd, day_offset=day_offset)
        else:
            state, label = _measure_readiness(order, sd)
        parties = sd.get("parties") or {}
        site = sd.get("site") or {}
        time_text = str(sched.get("time") or "").strip() or None
        amount = erp_shipping_price_from_structured(sd) if (is_cons and not is_as_only_visit) else None
        cons_dates = cons_dates_of.get(order_id, []) if amount else []
        amount_total = amount
        if amount and len(cons_dates) > 1:
            amount = split_price_by_day(amount, cons_dates, date_iso)  # 여러 날 시공 = 그날 몫만
        out.append({
            "id": order.id,
            "name": (parties.get("customer") or {}).get("name") or "-",
            "type": "AS" if is_as_only_visit else ("시공" if is_cons else "실측"),
            "type_code": "as" if is_as_only_visit else ("construction" if is_cons else "measure"),
            "time": time_text,
            "time_group": _time_group(time_text),
            "addr": site.get("address_full") or site.get("address_main") or "-",
            "manager": manager_label_from_parties(parties) or getattr(order, "manager_name", None) or "-",
            "phone": str((parties.get("customer") or {}).get("phone") or "").strip(),
            "items_label": "" if (not is_cons and not is_as_only_visit) else items_label(sd),
            "amount": amount,
            "amount_label": man_label(amount),
            # 여러 날 시공이면 '2일 나눔 · 전체 1,000만' (그날 몫만 합계에 들어간다)
            "amount_split_label": (f"{len(cons_dates)}일 나눔 · 전체 {man_label(amount_total)}"
                                   if amount and len(cons_dates) > 1 else ""),
            "readiness_state": state,
            "readiness_label": label,
        })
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
