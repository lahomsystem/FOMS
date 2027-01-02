"""태블릿 첫 화면(날짜 띠와 그날 집 목록)을 만든다."""

from __future__ import annotations

import datetime
from functools import partial
from typing import Any, Iterable

from foms.areas.construction_home.queries.tablet_days import count_houses_by_date, fetch_day_orders, scope_conditions
from foms.areas.construction_home.schemas.days import (
    DAY_ROWS_CAP,
    STRIP_DAYS,
    UNDATED_KEY,
    WEEKDAYS,
    DayRow,
    parse_day,
    strip_dates,
)
from foms.areas.construction_home.schemas.stages import WAIT_LABELS
from foms.areas.construction_home.service.day_absent import drop_absent_days
from foms.areas.construction_home.service.tablet_cells import (
    district_split,
    drawing_fields,
    ship_cell,
    stage_label,
    time_fields,
)
from foms.services.common.business_calendar import get_holidays_kr
from foms.services.construction.split_lists import attach_first_split
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import load_erp_shipment_settings, normalize_erp_shipment_workers
from foms.services.erp_template_filters import strip_product_w_filter
from foms.services.order_hold.work import work_hold
from foms.services.orders.item_construction_view import done_item_uids
from foms.services.orders.schedule_row_kind import row_as_visit_too
from foms.services.orders.structured_item_uid import item_uid_of
from foms.services.shipment.load_line import load_split_by_item
from foms.services.shipment.tablet_day_sheet import build_tablet_day_sheet
from foms.services.shipment_dashboard_helpers import _normalize_worker_name, visible_spec_units


def _sd(order: Any) -> dict:
    """주문의 구조 자료. 없거나 꼴이 다르면 빈 사전."""
    sd = getattr(order, "structured_data", None)
    return sd if isinstance(sd, dict) else {}


def _product_text(row: DayRow) -> str:
    """그날 제품 글 — 첫 제품 이름과 나머지 수. 일부가 끝난 나눠 시공 집은 모두 적는다."""
    items = [it for it in (row.shipment_visible_items or []) if isinstance(it, dict)]
    done = done_item_uids(_sd(row)) if items else set()
    if done and any(item_uid_of(it) in done for it in items):
        # 나눠 시공: 그날 제품을 다 적고 이미 끝난 제품엔 " · 끝"을 붙인다.
        names = [strip_product_w_filter(it.get("product_name") or "") or "제품" for it in items]
        return ", ".join(n + (" · 끝" if item_uid_of(it) in done else "") for n, it in zip(names, items))
    first = strip_product_w_filter((items[0].get("product_name") or "")) if items else ""
    if first:
        return first + (f" 외 {len(items) - 1}" if len(items) > 1 else "")
    return strip_product_w_filter(getattr(row, "product", None) or "") or "-"


def build_row_view(row: DayRow) -> dict:
    """줄 칸 값. 그날 품목 · 자수는 ``row.day`` 기준."""
    sd = _sd(row)
    parties = sd.get("parties") or {}
    site = sd.get("site") or {}
    address = str(site.get("address_full") or site.get("address_main") or getattr(row, "address", "") or "")
    wish = row_is_wish(row)
    time_text, time_plan, _ = time_fields(sd, wish)
    district, address_rest = district_split(address)
    drawing_text, drawing_missing, drawing_changed = drawing_fields(sd)
    stage = stage_label(row, sd)
    packing_text, packing_state = ship_cell(stage, sd)
    return {
        "id": row.id,
        "day": row.day,
        "time_text": time_text,
        "time_plan": time_plan,
        "is_wish": wish,  # 협력사 희망일로 든 줄(우리 시공일 아직 없음) — 시간 글 옆 '희망' 배지
        "stage": stage,
        "in_production": stage == "생산중",
        "now_working": stage == "시공중",
        "done": stage == "시공완료",
        "as_visit": stage == "AS 방문",
        "as_visit_too": row_as_visit_too(row),
        "customer": str(((parties.get("customer") or {}).get("name")) or getattr(row, "customer_name", "") or "-"),
        "agency": str(((parties.get("orderer") or {}).get("name")) or "").strip(),
        "product": _product_text(row),
        "hold": work_hold(sd, getattr(row, "status", None)),  # 막지 않고 알려만 주는 보류
        "units": 0.0 if stage == "AS 방문" else round(float(visible_spec_units(row) or 0.0), 1),
        "district": district,
        "address_rest": address_rest,
        "address": address,
        "packing_text": packing_text,
        "packing_state": packing_state,
        "drawing_text": drawing_text,
        "drawing_missing": drawing_missing,
        "drawing_changed": drawing_changed,
        # 고객컨펌에 머문 집(시공일 오늘 ~ 모레) — 도면이 아직 확정 전이라 시공을 시작하지 않는다.
        "drawing_wait": stage in WAIT_LABELS,
        # 상차 줄 — 2공장 장이 섞인 주문만 '출고' 칸 아래 작은 글, 그 밖 None. 쿼리 0.
        "load_text": (load_split_by_item(row, sd) or {}).get("text"),
    }


def row_is_wish(row: Any) -> bool:
    """그날 줄이 협력사 희망일로 든 줄인가(``DayRow.is_wish``). 다른 객체(주문 · 시험용 줄)는 False."""
    return getattr(row, "is_wish", False) is True


def time_sort_key(order: Any, wish: bool = False) -> tuple[int, int]:
    """시간 순 정렬 열쇠(시각 글 → 오전 → 오후 → 종일 → 미정) — 첫 화면 묶음 · 상세 왼쪽 목록 공용.

    ``wish`` 줄은 협력사 희망 시간으로 정렬한다."""
    return time_fields(_sd(order), wish)[2]


def _worker_names(rows: list[dict]) -> list[str]:
    """묶음의 시공자 이름 — 처음 나온 차례대로 한 번씩."""
    return list(dict.fromkeys(w["name"] for r in rows for w in r["workers"]))


def build_day_section(day: str, day_rows: list[DayRow], worker_settings: list, *, count: int, preview: bool) -> dict:
    """하루 묶음 — 시간 순으로 줄 세운 뒤 출고와 같은 ``build_tablet_day_sheet`` 로 묶고 색을 매긴다."""
    rows = sorted(day_rows, key=lambda r: (time_fields(_sd(r), row_is_wish(r))[2], r.id))
    sheet = build_tablet_day_sheet(rows, worker_settings, day)
    groups = [{
        "key": g["key"], "unassigned": g["unassigned"], "color_index": g["color_index"],
        "names": _worker_names(g["rows"]),
        "rows": [{**build_row_view(r["order"]), "workers": r["workers"]} for r in g["rows"]],
    } for g in sheet["groups"]]
    shown = sum(len(g["rows"]) for g in groups)
    return {"date": day, "count": count, "preview": preview, "groups": groups,
            "hidden": max(0, count - shown), "people": sheet["people"]}


def _day_meta(day: str, *, today: str, selected: str, holidays: set[str], count: int | None) -> dict:
    """날짜 띠 한 칸의 값(집 수 · 요일 · 쉬는 날 · 오늘 · 고른 날)."""
    d = datetime.date.fromisoformat(day)
    return {"date": day, "count": count, "weekday": d.weekday(), "weekday_label": WEEKDAYS[d.weekday()],
            "is_weekend": d.weekday() >= 5, "is_holiday": day in holidays,
            "is_today": day == today, "is_selected": day == selected}


def resolve_default_worker(worker: str | None, *, login_names: Iterable[str], option_names: Iterable[str]) -> str:
    """``worker`` 키가 없을 때(None) 로그인 이름이 칸 목록에 있으면 그 이름, 있으면(빈 값 포함) 그대로."""
    if worker is not None:
        return str(worker).strip()
    options = {_normalize_worker_name(n): str(n).strip() for n in option_names if _normalize_worker_name(n)}
    for name in login_names:
        hit = options.get(_normalize_worker_name(name))
        if hit:
            return hit
    return ""


def _worker_options(worker_settings: list, sections: list[dict], *, include_settings: bool) -> list[str]:
    """칸 이름 목록 = 설정 시공자(설정 순) + 그날 · 미리 보기 줄에만 있는 이름. 프리랜서는 설정을 빼고 줄 이름만."""
    out: list[str] = []
    seen: set[str] = set()
    pool = [w.get("name") for w in (worker_settings or [])] if include_settings else []
    for sec in sections:
        pool += [w["name"] for g in sec["groups"] for r in g["rows"] for w in r["workers"]]
    for name in pool:
        norm = _normalize_worker_name(name)
        if norm and norm not in seen:
            seen.add(norm)
            out.append(str(name).strip())
    return out


def holidays_in(years: Iterable[int]) -> set[str]:
    """그 해들의 공휴일(``YYYY-MM-DD``) 모음."""
    return set().union(*(get_holidays_kr(year) for year in years))


def _choose_worker(user: Any, worker: str | None, worker_settings: list, *, is_freelancer: bool) -> str:
    """처음 고를 시공자 칸. 켜진 프리랜서에게는 회사 시공자 명단을 쓰지 않는다."""
    login_names = [str(getattr(user, a, "") or "") for a in ("name", "username")] if user is not None else []
    option_names = [] if is_freelancer else [w.get("name") for w in worker_settings]
    return resolve_default_worker(worker, login_names=login_names, option_names=option_names)


def _rows_by_day(db: Any, conds: list[Any], want: list[str], drop: set[tuple[int, str]]) -> dict[str, list[DayRow]]:
    """날짜마다 그날 줄. ``drop`` 에 든 그날 안 가는 집(이틀 시공)은 뺀다."""
    by_day: dict[str, list[DayRow]] = {d: [] for d in want}
    for row in fetch_day_orders(db, conds, want):
        if (row.order.id, row.day) not in drop:
            by_day.setdefault(row.day, []).append(row)
    return by_day


def build_tablet_first(db: Any, *, user: Any, mine_only: bool, partner_org: str = "",
                       selected: str | None = None, worker: str | None = None,
                       worker_settings: list | None = None, is_freelancer: bool = False,
                       today: datetime.date | None = None) -> dict:
    """첫 화면 자료 한 묶음(집 수 쿼리 1번 + 필요할 때 그날 줄 쿼리).

    Args:
        db: 세션. user: 로그인 사용자. mine_only: 라우트 판정.
        partner_org: 협력사 칸. selected: ``?date=``(틀리면 오늘). worker: ``?worker=``(None = 키 없음).
        worker_settings: 출고 설정 시공자(``normalize_erp_shipment_workers`` 결과). None 이면 읽는다(요청당 캐시).
        is_freelancer: 켜진 프리랜서면 회사 시공자 명단을 칸 목록 · 처음 칸에 쓰지 않는다.
        today: 시험용(기본 ``get_today_kst()``).
    """
    if worker_settings is None:
        worker_settings = normalize_erp_shipment_workers(load_erp_shipment_settings().get("construction_workers", []))
    base = today or get_today_kst()
    days = strip_dates(base)
    sel = parse_day(selected) or base.isoformat()
    chosen = _choose_worker(user, worker, worker_settings, is_freelancer=is_freelancer)

    conds = scope_conditions(user=user, mine_only=mine_only, partner_org=partner_org, worker=chosen)
    counts = count_houses_by_date(db, conds, days + [sel], with_undated=True)
    drop = drop_absent_days(lambda d: fetch_day_orders(db, conds, d, cap=DAY_ROWS_CAP), DAY_ROWS_CAP, days + [sel], counts,
                            user=user, mine_only=mine_only, worker=chosen)
    preview = next((d for d in days if d > sel and counts.get(d, 0) > 0), None)
    want = [d for d in (sel, preview) if d and counts.get(d, 0) > 0]
    by_day = _rows_by_day(db, conds, want, drop)
    sections = [build_day_section(d, by_day.get(d, []), worker_settings, count=counts.get(d, 0),
                                  preview=(d != sel)) for d in want]
    has_split = attach_first_split(sections, {row.order.id: row.order for day_rows in by_day.values() for row in day_rows})
    rows = [r for sec in sections for g in sec["groups"] for r in g["rows"]]

    holidays = holidays_in({base.year, (base + datetime.timedelta(days=STRIP_DAYS)).year, int(sel[:4])})
    meta = partial(_day_meta, today=base.isoformat(), selected=sel, holidays=holidays)
    return {
        "today": base.isoformat(), "selected": sel, "selected_in_strip": sel in days,
        "selected_meta": meta(sel, count=counts.get(sel, 0)),
        "days": [meta(d, count=counts.get(d, 0)) for d in days], "selected_count": counts.get(sel, 0),
        "next_date": preview, "next_count": counts.get(preview, 0) if preview else 0,
        "worker": chosen,
        # 아래 두 has_ 값은 그 모양 파일을 실을지 정한다(해당하는 줄이 없으면 싣지 않는다).
        "has_packing_split": any(r["packing_state"] == "split" for r in rows),
        "worker_options": _worker_options(worker_settings, sections, include_settings=not is_freelancer),
        "worker_colors": {p["name"]: p["color_index"] for sec in reversed(sections) for p in sec["people"]},  # 고른 날 색 우선
        "sections": sections, "cap": DAY_ROWS_CAP, "undated_count": counts.get(UNDATED_KEY, 0), "has_split": has_split,
        "has_load_split": any(r["load_text"] for r in rows),
    }
