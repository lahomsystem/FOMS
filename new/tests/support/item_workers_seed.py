"""제품별 시공자 시험 견본(설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md) — 순수 견본, DB 를 쓰지 않는다.

주문은 ``SimpleNamespace`` 로 만든다(출고 판정 · 집계 · 하루치 출고표 · 생산 판정이 읽는 칸만). :func:`day_numbers` 는 출고 화면이
쓰는 순서 그대로(그날 품목 → 줄 종류 → 별도 판정 → 하루치 출고표) 숫자를 뽑는다 — 고치기 전 함수 결과와 견주는 바탕이다.
날짜는 고정 날짜(오늘에 기대지 않는다 — CI 는 UTC).
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace
from typing import Any

from foms.services.erp_shipment_settings import normalize_erp_shipment_workers, normalize_separate_installers
from foms.services.production.separate_rows import day_views, is_outsource_sd
from foms.services.shipment.separate_install import known_names, separate_map
from foms.services.shipment.tablet_day_sheet import build_tablet_day_sheet
from foms.services.shipment_dashboard_display import attach_shipment_row_kinds, attach_shipment_separate
from foms.services.shipment_dashboard_helpers import extract_dashboard_target_dates, visible_items_for_dates
from foms.services.shipment_read_model import (
    compute_shipment_derived_template_payloads,
    compute_shipment_panel_aggregates,
)

D, D2 = "2026-12-10", "2026-12-11"
START, END = datetime.date(2026, 12, 8), datetime.date(2026, 12, 22)
TODAY = datetime.date(2026, 12, 8)
SETTINGS: dict[str, Any] = {
    "construction_workers": [{"name": "가짜우리A", "capacity": 30, "off_dates": []},
                             {"name": "가짜우리B", "capacity": 25, "off_dates": []},
                             {"name": "가짜우리C", "capacity": 20, "off_dates": [D2]}],
    "as_technicians": ["가짜AS기사"],
    "separate_installers": [{"name": "가짜부산지사", "kind": "partner"}, {"name": "가짜행거외주", "kind": "outsource"}],
}


def uid(n: int) -> str:
    """고정 품목 uid(36자)."""
    return f"00000000-0000-4000-8000-{n:012d}"


def item(width: str, n: int | None = None, date: str | None = None, cancel: bool = False) -> dict:
    """품목 하나 — 자수 = 가로 ÷ 300."""
    it: dict = {"product_name": f"가짜품목{width}", "spec_width": width, "quantity": 1}
    if n is not None:
        it["uid"] = uid(n)
    if date:
        it["construction_date"] = date
    if cancel:
        it["cancel"] = {"reason": "other", "note": "가짜"}
    return it


def order(oid: int, workers: list, items: list, *, date: str | None = D, marks: list | None = None,
          split: dict | None = None, status: str = "CONSTRUCTION", stage: str = "CONSTRUCTION", regional: bool = False,
          loading: str | None = None, as_visit: str | None = None, erp: bool = True) -> SimpleNamespace:
    """주문 하나(판정 · 집계가 읽는 칸만). ``split`` = 저장된 품목 칸(``shipment.item_workers``)."""
    shipment: dict = {"construction_workers": workers}
    if marks is not None:
        shipment["separate_items"] = marks
    if split is not None:
        shipment["item_workers"] = split
    schedule: dict = {}
    if date:
        schedule["construction"] = {"date": date}
    if as_visit:
        schedule["as_visit"] = {"date": as_visit}
    sd = {"workflow": {"stage": stage}, "items": items, "schedule": schedule, "shipment": shipment}
    return SimpleNamespace(id=oid, structured_data=sd, is_erp_order=erp, scheduled_date=None if erp else date,
                           status=status, erp_stage_code=stage, is_regional=regional, shipping_scheduled_date=loading,
                           schedule_dates=None)


def day_sheet(orders: list, day: str, settings: dict | None = None) -> dict:
    """그날 하루치 출고표(출고 화면과 같은 차례로 줄에 칸을 붙인 뒤)."""
    settings = settings or SETTINGS
    rows = [o for o in orders if day in {str(d) for d in extract_dashboard_target_dates(o)}]
    for r in rows:
        r.shipment_visible_items = visible_items_for_dates(r, target_date=day)
    attach_shipment_row_kinds(rows, target_date=day)
    attach_shipment_separate(rows, sep_map=separate_map(settings), known=known_names(settings), today=TODAY,
                             target_date=day)
    return build_tablet_day_sheet(rows, normalize_erp_shipment_workers(settings["construction_workers"]), day,
                                  settings.get("as_technicians"), separate=True,
                                  separate_installers=normalize_separate_installers(settings["separate_installers"]))


def day_numbers(orders: list, settings: dict | None = None) -> dict:
    """날짜 숫자 · 남은 자수 · 남은 인원 · '시공자 없음' · 이름판 숫자 · 묶음 · 생산 판정을 한 번에 뽑는다."""
    settings = settings or SETTINGS
    sep = separate_map(settings)
    workers = normalize_erp_shipment_workers(settings["construction_workers"])
    worker_map = {w["name"].strip().lower(): w for w in workers}
    agg = compute_shipment_panel_aggregates(orders, START, END, worker_map, separate_map=sep)
    derived = compute_shipment_derived_template_payloads(
        START, END, set(), agg["construction_counts"], D, workers, agg["assigned_workers_by_date"],
        agg["spec_units_by_date"], as_visit_counts=agg["as_visit_counts"], separate_counts=agg["separate_counts"])
    out: dict[str, Any] = {
        "counts": {k: dict(sorted(agg[k].items())) for k in ("construction_counts", "as_visit_counts", "separate_counts")},
        "assigned": {k: sorted(v) for k, v in sorted(agg["assigned_workers_by_date"].items())},
        "units": {k: round(v, 4) for k, v in sorted(agg["spec_units_by_date"].items())},
        "remaining": {r["date"]: [r["remaining_capacity"], r["remaining_workers"], r["used_capacity"], r["assigned_workers"]]
                      for r in derived["remaining_panel_dates"] if r["date"] in (D, D2)},
        "sheets": {},
        "production": {},
    }
    for day in (D, D2):
        sheet = day_sheet(orders, day, settings)
        out["sheets"][day] = {
            "unassigned": sheet["unassigned"], "total": sheet["total"],
            "groups": [[g["key"], bool(g.get("separate")), [r["order"].id for r in g["rows"]]] for g in sheet["groups"]],
            "people": [[p["name"], p["count"], p["units"]] for p in sheet["people"]],
        }
    for o in orders:
        views = day_views(o, "시공", [], sep)
        prod = {"days": {d.isoformat(): [v.counted, v.separate] for d, v in sorted(views.items())},
                "out": is_outsource_sd(o.structured_data, "시공", sep)}
        if prod["days"] or prod["out"]:
            out["production"][str(o.id)] = prod
    return out
