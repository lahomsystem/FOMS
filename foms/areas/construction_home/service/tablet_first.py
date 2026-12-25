"""태블릿 첫 화면(날짜 띠와 그날 집 목록)을 만든다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from foms.areas.construction_home.queries.tablet_days import count_houses_by_date, fetch_day_orders, scope_conditions
from foms.areas.construction_home.schemas.days import (
    DAY_ROWS_CAP,
    STRIP_DAYS,
    UNDATED_KEY,
    _DayRow,
    _WEEKDAYS,
    parse_day,
    strip_dates,
)
from foms.areas.construction_home.schemas.stages import WAIT_LABELS
from foms.areas.construction_home.service.day_absent import drop_absent_days
from foms.areas.construction_home.service.tablet_cells import (
    _district_split,
    _drawing_fields,
    _ship_cell,
    _stage_label,
    _time_fields,
)
from foms.services.common.business_calendar import get_holidays_kr
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import load_erp_shipment_settings, normalize_erp_shipment_workers
from foms.services.erp_template_filters import strip_product_w_filter
from foms.services.orders.item_construction_view import done_item_uids
from foms.services.orders.schedule_row_kind import row_as_visit_too
from foms.services.orders.structured_item_uid import item_uid_of
from foms.services.shipment.load_line import load_split_by_item
from foms.services.shipment.tablet_day_sheet import build_tablet_day_sheet
from foms.services.shipment_dashboard_helpers import _normalize_worker_name, visible_spec_units


def _sd(order: Any) -> dict:
    sd = getattr(order, "structured_data", None)
    return sd if isinstance(sd, dict) else {}


def _product_text(row: _DayRow) -> str:
    items = [it for it in (row.shipment_visible_items or []) if isinstance(it, dict)]
    done = done_item_uids(_sd(row)) if items else set()
    if done and any(item_uid_of(it) in done for it in items):
        # 나눠 시공(2단계): 그날 제품을 다 적고 이미 끝난 제품엔 " · 끝"(설계서 6절 첫 화면 줄).
        names = [strip_product_w_filter(it.get("product_name") or "") or "제품" for it in items]
        return ", ".join(n + (" · 끝" if item_uid_of(it) in done else "") for n, it in zip(names, items))
    first = strip_product_w_filter((items[0].get("product_name") or "")) if items else ""
    if first:
        return first + (f" 외 {len(items) - 1}" if len(items) > 1 else "")
    return strip_product_w_filter(getattr(row, "product", None) or "") or "-"


def build_row_view(row: _DayRow) -> dict:
    """줄 칸 값(설계서 §13.3 줄 칸 표). 그날 품목 · 자수는 ``row.day`` 기준."""
    sd = _sd(row)
    parties = sd.get("parties") or {}
    site = sd.get("site") or {}
    address = str(site.get("address_full") or site.get("address_main") or getattr(row, "address", "") or "")
    wish = row_is_wish(row)
    time_text, time_plan, _ = _time_fields(sd, wish)
    district, address_rest = _district_split(address)
    drawing_text, drawing_missing, drawing_changed = _drawing_fields(sd)
    stage = _stage_label(row, sd)
    packing_text, packing_state = _ship_cell(stage, sd)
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
        # 상차 줄(설계서 2026-11-23 §4-15) — 2공장 장이 섞인 주문만 '출고' 칸 아래 작은 글, 그 밖 None. 쿼리 0.
        "load_text": (load_split_by_item(row, sd) or {}).get("text"),
    }


def row_is_wish(row: Any) -> bool:
    """그날 줄이 협력사 희망일로 든 줄인가(``_DayRow.is_wish``). 다른 객체(주문 · 시험용 줄)는 False."""
    return getattr(row, "is_wish", False) is True


def time_sort_key(order: Any, wish: bool = False) -> tuple[int, int]:
    """시간 순 정렬 열쇠(시각 글 → 오전 → 오후 → 종일 → 미정) — 첫 화면 묶음 · 상세 왼쪽 목록 공용.

    ``wish`` 줄은 협력사 희망 시간으로 정렬한다."""
    return _time_fields(_sd(order), wish)[2]


def build_day_section(day: str, day_rows: list[_DayRow], worker_settings: list, *, count: int, preview: bool) -> dict:
    """하루 묶음 — 시간 순으로 줄 세운 뒤 출고와 같은 ``build_tablet_day_sheet`` 로 묶고 색을 매긴다."""
    rows = sorted(day_rows, key=lambda r: (_time_fields(_sd(r), row_is_wish(r))[2], r.id))
    sheet = build_tablet_day_sheet(rows, worker_settings, day)
    groups = []
    for g in sheet["groups"]:
        names: list[str] = []
        for r in g["rows"]:
            for w in r["workers"]:
                if w["name"] not in names:
                    names.append(w["name"])
        groups.append({
            "key": g["key"], "unassigned": g["unassigned"], "color_index": g["color_index"],
            "names": names,
            "rows": [{**build_row_view(r["order"]), "workers": r["workers"]} for r in g["rows"]],
        })
    shown = sum(len(g["rows"]) for g in groups)
    return {"date": day, "count": count, "preview": preview, "groups": groups,
            "hidden": max(0, count - shown), "people": sheet["people"]}


def _day_meta(day: str, *, today: str, selected: str, holidays: set[str], count: int | None) -> dict:
    d = datetime.date.fromisoformat(day)
    return {"date": day, "count": count, "weekday": d.weekday(), "weekday_label": _WEEKDAYS[d.weekday()],
            "is_weekend": d.weekday() >= 5, "is_holiday": day in holidays,
            "is_today": day == today, "is_selected": day == selected}


def resolve_default_worker(worker: str | None, *, login_names: Iterable[str], option_names: Iterable[str]) -> str:
    """``worker`` 키가 없을 때(None) 로그인 이름이 칸 목록에 있으면 그 이름(D40), 있으면(빈 값 포함) 그대로."""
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


def build_tablet_first(db: Any, *, user: Any, mine_only: bool, partner_org: str = "",
                       selected: str | None = None, worker: str | None = None,
                       worker_settings: list | None = None, is_freelancer: bool = False,
                       today: datetime.date | None = None) -> dict:
    """첫 화면 자료 한 묶음(쿼리 A 1번 + 필요할 때 B 1번).

    Args:
        db: 세션. user: 로그인 사용자(이름은 여기서 한 번만 읽는다). mine_only: 라우트 판정.
        partner_org: 협력사 칸. selected: ``?date=``(틀리면 오늘). worker: ``?worker=``(None = 키 없음).
        worker_settings: 출고 설정 시공자(``normalize_erp_shipment_workers`` 결과). None 이면 읽는다(요청당 캐시).
        is_freelancer: 켜진 프리랜서면 회사 시공자 명단을 칸 목록 · 처음 칸에 쓰지 않는다.
        today: 시험용(기본 ``get_today_kst()``).
    """
    if worker_settings is None:
        worker_settings = normalize_erp_shipment_workers(load_erp_shipment_settings().get("construction_workers", []))
    login_names = [str(getattr(user, a, "") or "") for a in ("name", "username")] if user is not None else []
    base = today or get_today_kst()
    today_iso = base.isoformat()
    days = strip_dates(base)
    sel = parse_day(selected) or today_iso
    settings_names = [] if is_freelancer else [w.get("name") for w in worker_settings]
    chosen = resolve_default_worker(worker, login_names=login_names, option_names=settings_names)

    conds = scope_conditions(user=user, mine_only=mine_only, partner_org=partner_org, worker=chosen)
    counts = count_houses_by_date(db, conds, days + [sel], with_undated=True)
    drop = drop_absent_days(lambda d: fetch_day_orders(db, conds, d, cap=DAY_ROWS_CAP), DAY_ROWS_CAP, days + [sel], counts,
                            user=user, mine_only=mine_only, worker=chosen)  # 그날 안 가는 집(이틀 시공)
    preview = next((d for d in days if d > sel and counts.get(d, 0) > 0), None)
    want = [d for d in (sel, preview) if d and counts.get(d, 0) > 0]
    by_day: dict[str, list[_DayRow]] = {d: [] for d in want}
    for row in fetch_day_orders(db, conds, want):
        if (row.order.id, row.day) not in drop:  # 그날 안 가는 집(이틀 시공)
            by_day.setdefault(row.day, []).append(row)
    sections = [build_day_section(d, by_day.get(d, []), worker_settings, count=counts.get(d, 0),
                                  preview=(d != sel)) for d in want]

    holidays: set[str] = set()
    for year in {base.year, (base + datetime.timedelta(days=STRIP_DAYS)).year, int(sel[:4])}:
        holidays |= get_holidays_kr(year)
    strip = [_day_meta(d, today=today_iso, selected=sel, holidays=holidays, count=counts.get(d, 0)) for d in days]
    return {
        "today": today_iso, "selected": sel, "selected_in_strip": sel in days,
        "selected_meta": _day_meta(sel, today=today_iso, selected=sel, holidays=holidays, count=counts.get(sel, 0)),
        "days": strip, "selected_count": counts.get(sel, 0),
        "next_date": preview, "next_count": counts.get(preview, 0) if preview else 0,
        "worker": chosen,
        # 공장 둘로 나뉜 포장 글이 있으면 그 모양 파일을 싣는다(없으면 응답 바이트 그대로).
        "has_packing_split": any(r["packing_state"] == "split" for sec in sections for g in sec["groups"] for r in g["rows"]),
        "worker_options": _worker_options(worker_settings, sections, include_settings=not is_freelancer),
        "worker_colors": {p["name"]: p["color_index"] for sec in reversed(sections) for p in sec["people"]},  # 고른 날 색 우선
        "sections": sections, "cap": DAY_ROWS_CAP, "undated_count": counts.get(UNDATED_KEY, 0),
        # 상차 줄 모양(css)을 실을지 — 그날 · 미리 볼 날 줄에 상차 줄이 하나라도 있을 때만(없으면 응답 바이트 그대로).
        "has_load_split": any(r["load_text"] for sec in sections for g in sec["groups"] for r in g["rows"]),
    }
