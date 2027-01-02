"""한 달 시공비 한 벌을 만든다."""

from __future__ import annotations

import calendar
import copy
from dataclasses import replace
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from typing import Any, Callable, Iterable, Mapping, Optional

from foms.areas.crew_pay.queries.month import _earlier_rows, _month_orders, _statements_by_month
from foms.areas.crew_pay.schemas.line_types import (
    Check,
    LinesResult,
    OrderIn,
    REASON_NO_CATEGORY,
    REASON_ORPHAN_OVERRIDE,
    Roster,
)
from foms.areas.crew_pay.schemas.month_kinds import CLOSED_STATUSES
from foms.areas.crew_pay.service.adjust import basis_of, month_adjustments
from foms.areas.crew_pay.service.advances import attach_advances
from foms.areas.crew_pay.service.as_cases import as_case_dict
from foms.areas.crew_pay.service.as_duty import as_duty_keys, without_as_duty
from foms.areas.crew_pay.service.branch_pay import attach_branch, load_branch
from foms.areas.crew_pay.service.days import DayResult, compute_days
from foms.areas.crew_pay.service.freight_region import closed_settings, frozen_settings
from foms.areas.crew_pay.service.person_totals import REASON_NO_TAX_TYPE, person_totals
from foms.areas.crew_pay.service.distance import distance_dicts, origin_from_settings, read_distances
from foms.areas.crew_pay.service.entry_inputs import entries_to_inputs
from foms.areas.crew_pay.service.issues import (
    SOURCE_DAY,
    SOURCE_ITEM,
    SOURCE_LINE,
    SOURCE_PERSON,
    code_for_reason,
    collect_issues,
)
from foms.areas.crew_pay.service.lines import build_lines
from foms.areas.crew_pay.service.units import units_text
from foms.areas.crew_pay.service.manual_lines import add_day_manuals, attach_manuals
from foms.areas.crew_pay.service.month_extras import (
    NO_CUSTOMER,
    STATUS_FILTERS,
    addresses_of,
    decorate_people,
    entries_with_names,
    entry_meta,
    fill_snapshot,
    order_info,
    status_filter,
    with_order_info,
)
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service.names import aliases_from_settings
from foms.areas.crew_pay.service.order_input import main_workers_of, order_from_structured
from foms.areas.crew_pay.service.remake_lines import remake_by, remake_dict, remake_open_info
from foms.areas.crew_pay.service.settings import load_settings
from foms.areas.crew_pay.service.statements import (
    add_filled_units,
    apply_state,
    closing_block,
    snapshot_payload,
    summary_of,
)
from foms.services import datetime_kst
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.erp_template_filters import item_spec_w300_value
from foms.services.orders.drawing_confirm_partial import is_item_cancelled
from foms.services.production.ship_dates import loaded_build_days
from foms.services.shipment.item_workers import clean_names, order_names
from foms.services.shipment.separate_install import separate_map
from models import InstallerPayEntry

NOTICE_NEGATIVE = "NEGATIVE_TOTAL"

#: 마감 사본에 굳히는 출고 설정 칸 — 시공자 명단 · AS 기사 · 별도 시공 상자(:func:`roster_from_settings` 가 읽는 것 전부).
_SHIPMENT_BASIS_KEYS = ("construction_workers", "as_technicians", "separate_installers")

#: ``(db, orders, origin_key) -> {order.id: 읽기}`` — 읽기는 ``meters`` · ``source`` · ``reason`` · ``previous_m`` 을 가진다.
DistanceReader = Callable[[Any, list, Optional[str]], Mapping[int, Any]]


# --------------------------------------------------------------------------- #
# 작은 도우미
# --------------------------------------------------------------------------- #
def month_bounds(month: str) -> tuple[date, date]:
    """``'YYYY-MM'`` → (첫날, 끝날)."""
    year, mon = int(month[:4]), int(month[5:7])
    return date(year, mon, 1), date(year, mon, calendar.monthrange(year, mon)[1])


def _num(value: Any, places: str = "0.01") -> Optional[float]:
    """Fraction · Decimal → 소수(사사오입). None 은 그대로."""
    if value is None:
        return None
    if isinstance(value, Fraction):
        value = Decimal(value.numerator) / Decimal(value.denominator)
    return float(Decimal(str(value)).quantize(Decimal(places), rounding=ROUND_HALF_UP))


def _default_distance_reader(db: Any, orders: list, origin_key: Optional[str]) -> Mapping[int, Any]:
    return read_distances(db, orders, origin_key)


def _origin_key(settings: Mapping[str, Any]) -> Optional[str]:
    found = origin_from_settings(settings)
    return found[0] if found else None


def _default_shipment_settings() -> Mapping[str, Any]:
    return load_erp_shipment_settings() or {}


# --------------------------------------------------------------------------- #
# 설정 → 명단
# --------------------------------------------------------------------------- #
def roster_from_settings(shipment: Mapping[str, Any], pay: Mapping[str, Any]) -> Roster:
    """출고 설정(시공자 · AS 기사 · 별도 시공 상자) + 시공비 설정(기사님 옛 이름)으로 명단을 만든다."""
    names = tuple(clean_names(shipment.get("construction_workers")))
    as_tech = tuple(clean_names(shipment.get("as_technicians")))
    return Roster(names=names, separate=separate_map(shipment), as_technicians=as_tech,
                  aliases=aliases_from_settings(pay))


def calc_basis(pay: Mapping[str, Any], shipment: Mapping[str, Any]) -> dict[str, Any]:
    """그 달 셈에 쓴 설정 — 마감 사본에 굳힌다. 시공비 설정 전부(단가표 · 운임 규칙 · 추가 · AS 항목 · 분류 규칙 · 기사님
    옛 이름 · 본사 좌표)와 출고 설정의 시공자 명단 · AS 기사 · 별도 시공 상자."""
    return {"pay": copy.deepcopy(frozen_settings(pay)),
            "shipment": {k: copy.deepcopy(shipment.get(k)) for k in _SHIPMENT_BASIS_KEYS if k in shipment}}


def _basis_roster(basis: Mapping[str, Any], current: Roster) -> Roster:
    """굳힌 명단. 마감 뒤 새로 온 기사님 이름만 지금 명단에서 더한다 — 드린 달 줄을 새 기사님에게 옮겨도 셈이 된다
    (이름을 더 아는 것은 이미 다 확인한 그 달 금액을 바꾸지 않는다. 외주 · AS 기사 · 옛 이름은 굳힌 그대로)."""
    frozen = roster_from_settings(basis["shipment"], basis["pay"])
    extra = tuple(n for n in current.names if not frozen.is_known(n))
    return replace(frozen, names=(*frozen.names, *extra))


# --------------------------------------------------------------------------- #
# 주문 행 → 순수 입력
# --------------------------------------------------------------------------- #
def _order_in(order: Any, sep_map: Mapping[str, str]) -> OrderIn:
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    live = [it for it in raw if isinstance(it, dict) and not is_item_cancelled(it)]
    # 품목 시공자는 살아 있는 품목 전체를 한 번에 읽는다(출고 화면은 그날 보이는 품목 묶음으로 읽는다 — '표시 옮겨 읽기'가
    # 날마다 다를 수 있는 드문 주문은 어림이다). 본 시공 줄 이름 = 본 시공자 칸(없거나 품목 첫 시공일이 그 칸을 적은 AS 접수
    # 날 뒤면 지금 시공자 칸 — main_workers_of). AS 줄 이름은 아래 as_workers(지금 칸 = AS 담당).
    workers_of = main_workers_of(sd, live, sep_map)
    regional = [d.isoformat() for d in loaded_build_days(
        sd, regional=bool(order.is_regional), loading_date=order.shipping_scheduled_date)]
    return order_from_structured(order.id, sd, status=str(order.status or ""), units_of=item_spec_w300_value,
                                 workers_of=workers_of, regional_days=regional, as_workers=order_names(sd),
                                 scheduled_date=order.scheduled_date)


def orders_from_rows(orders: Iterable[Any], sep_map: Mapping[str, str]) -> list[OrderIn]:
    """주문 행들 → :class:`OrderIn` 목록(쿼리 없음)."""
    return [_order_in(o, sep_map) for o in orders]


# --------------------------------------------------------------------------- #
# 응답 꼴
# --------------------------------------------------------------------------- #
def _issue(reason: str, day: Optional[str], *, source: str, order_id: Optional[int] = None,
           item_ref: Optional[str] = None, worker: Optional[str] = None, item_name: Optional[str] = None,
           entry_id: Optional[int] = None, target: Optional[str] = None,
           item_units: Optional[str] = None) -> dict[str, Any]:
    """확인 필요 한 건(화면 · :mod:`issues` 가 받는 꼴). ``code`` 는 바뀌지 않는 영문 열쇠(모르는 글이면 None).
    ``item_units`` 는 그 품목의 지금 자수(글) — 시공비 없음 확정을 보낼 때 snapshot 에 그대로 쓴다."""
    return {"reason": reason, "code": code_for_reason(reason), "day": day, "order_id": order_id,
            "item_ref": item_ref, "worker": worker, "item_name": item_name, "item_units": item_units,
            "entry_id": entry_id, "target": target, "source": source}


def _check_dict(c: Check, source: str) -> dict[str, Any]:
    return _issue(c.reason, c.day, source=source, order_id=c.order_id, item_ref=c.item_ref, worker=c.worker,
                  item_name=c.item_name, entry_id=c.entry_id, target=c.target, item_units=c.item_units)


def _line_dict(line: Any, info: Mapping[int, Mapping[str, str]]) -> dict[str, Any]:
    return {
        "order_id": line.order_id, "item_ref": line.item_ref, "item_uid": line.item_uid, "item_name": line.item_name,
        "item_units": _num(line.item_units), "share": _num(line.share), "units": _num(line.units),
        "category": line.category, "unit_price": line.unit_price, "price_label": line.price_label,
        "auto_amount": line.auto_amount, "amount": line.amount, "checks": list(line.checks), "done": line.done,
        "with_outsource": line.with_outsource, "regional": line.regional, "name_split": line.name_split, "name_sources": list(line.name_sources),
        "overridden": line.overridden, "date_fallback": line.date_fallback,
        # 직접 고침 — 자동 값(auto_*) 옆에 고친 값을 보이고, [자동으로 되돌리기]는 override_entry_id 행을 무효로 돌린다.
        "auto_units": _num(line.share), "override_entry_id": line.override_entry_id,
        "override_mode": line.override_mode, "units_overridden": line.units_overridden,
        "counts_for_day": line.counts_for_day,
        # 이 한 건만 정한 시공자 · 분류(줄 입력 WORKER · CATEGORY) — 되돌리기는 그 번호를 void 한다.
        "workers_picked": line.workers_picked, "worker_pick_entry_id": line.worker_pick_entry_id,
        "category_picked": line.category_picked, "category_pick_entry_id": line.category_pick_entry_id,
        "remake_half": line.remake_half, **info.get(line.order_id, NO_CUSTOMER),
    }


def _as_dict(line: Any, info: Mapping[int, Mapping[str, str]]) -> dict[str, Any]:
    return {"order_id": line.order_id, "worker": line.worker, "slot_worker": line.slot_worker,
            "amount": line.amount, "confirmed": line.confirmed, "absent": line.absent, "checks": list(line.checks),
            "entry_id": line.entry_id, "salaried": line.salaried, **as_case_dict(line), **info.get(line.order_id, NO_CUSTOMER)}


def _extra_dict(extra: Any, amount: int) -> dict[str, Any]:
    return {"entry_id": extra.entry_id, "order_id": extra.order_id, "item_ref": extra.item_ref, "amount": int(amount)}


def _day_dict(d: DayResult, plines: list, alines: list, info: Mapping[int, Mapping[str, str]], rlines: Any = ()) -> dict[str, Any]:
    return {
        "day": d.day, "units": _num(d.units_display, "0.1"), "product_amount": d.product_amount,
        "fill": d.fill, "fill_auto": d.fill_auto, "fill_overridden": d.fill_overridden, "fill_held": d.fill_held,
        "fill_entry_id": d.fill_entry_id, "units_floor": _num(d.units_floor, "0.1"),
        "freight": d.freight, "freight_auto": d.freight_auto, "freight_overridden": d.freight_overridden,
        "freight_held": d.freight_held, "freight_entry_id": d.freight_entry_id, "far_km": d.far_km, "freight_region": d.freight_region,
        "sites": list(d.sites), "extras_total": d.extras_total,
        "extras": [_extra_dict(extra, amount) for extra, amount in d.extras],
        "lines": [_line_dict(x, info) for x in plines], "as_lines": [_as_dict(x, info) for x in alines],
        "remake_lines": [remake_dict(x, info) for x in rlines], "min_units": _num(d.min_units, "0.1"),
    }


def _all_checks(lines: LinesResult, day_checks: list[Check], totals: list) -> list[dict[str, Any]]:
    """확인 필요 전부 — 줄에 걸린 것 · 줄 없는 것 · 하루 값에 걸린 것(이름 없는 AS 줄 포함) · 지급 방식 없는 사람."""
    out: list[dict[str, Any]] = []
    for line in lines.product_lines:
        for reason in line.checks:
            # 짝 잃은 고침 · 못 쓴 분류 정하기는 그 줄 입력 번호를 실어 화면이 [지우기] · replaces 에 쓴다
            entry = {REASON_ORPHAN_OVERRIDE: line.override_entry_id,
                     REASON_NO_CATEGORY: line.category_pick_entry_id}.get(reason)
            out.append(_issue(reason, line.day, source=SOURCE_LINE, order_id=line.order_id, item_ref=line.item_ref,
                              worker=line.worker, item_name=line.item_name, entry_id=entry,
                              item_units=units_text(line.item_units)))
    for line in lines.as_lines:
        for reason in line.checks:
            out.append(_issue(reason, line.day, source=SOURCE_LINE, order_id=line.order_id, worker=line.worker,
                              entry_id=line.entry_id))
    out.extend(_check_dict(c, SOURCE_ITEM) for c in lines.checks)
    out.extend(_check_dict(c, SOURCE_DAY) for c in day_checks)
    for p in totals:   # 합계는 내지만 받을 돈(세금 뗀 돈)을 못 센다
        if REASON_NO_TAX_TYPE in p.checks:
            out.append(_issue(REASON_NO_TAX_TYPE, None, source=SOURCE_PERSON, worker=p.worker))
    return out


# --------------------------------------------------------------------------- #
# 달 모으기
# --------------------------------------------------------------------------- #
def _people_rows(lines: LinesResult, day_results: list[DayResult], totals: list,
                 info: Optional[Mapping[int, Mapping[str, str]]] = None) -> list[dict[str, Any]]:
    """사람마다 합계 · 날마다 줄(명세 상태는 :func:`statements.apply_state` 가 붙인다). ``info`` 는 주문마다 고객 칸."""
    info = info or {}
    plines_by: dict[tuple[str, str], list] = {}
    for line in lines.product_lines:
        plines_by.setdefault((norm_name(line.worker), line.day), []).append(line)
    alines_by: dict[tuple[str, str], list] = {}
    for line in lines.as_lines:
        alines_by.setdefault((norm_name(line.worker), line.day), []).append(line)
    rlines_by = remake_by(lines, norm_name)
    days_by: dict[str, list[DayResult]] = {}
    for d in day_results:
        days_by.setdefault(d.worker_key, []).append(d)

    people: list[dict[str, Any]] = []
    for p in totals:
        keys = sorted({d.day for d in days_by.get(p.worker_key, [])}
                      | {k[1] for k in alines_by if k[0] == p.worker_key})
        day_map = {d.day: d for d in days_by.get(p.worker_key, [])}
        day_rows = []
        for one in keys:
            d = day_map.get(one) or DayResult(worker=p.worker, worker_key=p.worker_key, day=one)
            day_rows.append(_day_dict(d, plines_by.get((p.worker_key, one), []),
                                      alines_by.get((p.worker_key, one), []), info, rlines_by.get((p.worker_key, one), [])))
        people.append({
            "worker": p.worker, "worker_key": p.worker_key, "construction": p.construction, "extras": p.extras,
            "freight": p.freight, "adjustment": p.adjustment, "total": p.total, "tax_type": p.tax_type,
            "tax": p.tax, "pay": p.pay, "checks": list(p.checks), "days": day_rows, "adjustments": [],
        })
    return people


def _compute(db: Any, month: str, *, settings: Mapping[str, Any], roster: Roster, reader: DistanceReader,
             adjustments: Optional[Mapping[str, int]] = None) -> tuple[list, list, Mapping[int, Any]]:
    """그 달을 지금 값으로 셈한다 → ``(사람 사전들, 확인 필요들, 거리 읽기)``. 쿼리는 주문 · 줄 입력 · 거리 셋."""
    first, last = month_bounds(month)
    orders = _month_orders(db, first, last)                                      # 4
    entries, names = entries_with_names(db.query(InstallerPayEntry).filter(      # 5(누른 사람 이름 같이)
        InstallerPayEntry.voided_at.is_(None),
        InstallerPayEntry.work_date >= first,
        InstallerPayEntry.work_date <= last,
    ).order_by(InstallerPayEntry.id))
    readings = reader(db, orders, _origin_key(settings))                         # 6

    inputs = entries_to_inputs(entries, canon=roster.canon)
    lines = build_lines(month, orders_from_rows(orders, roster.separate), roster=roster, config=settings,
                        overrides=inputs["overrides"], dismissals=inputs["dismissals"],
                        as_confirms=inputs["as_confirms"], worker_picks=inputs["worker_picks"],
                        category_picks=inputs["category_picks"])
    attach_manuals(lines, entries, roster.canon)
    meta = entry_meta(entries, names, settings)
    branch = load_branch(db, month, lines, entries, meta, settings=settings, canon=roster.canon, reader=reader)   # 지사만
    distances_m = {oid: getattr(r, "meters", None) for oid, r in readings.items()}
    day_results, day_checks = compute_days(lines, config=settings, distances_m=distances_m, addresses=addresses_of(orders),
                                           day_overrides=inputs["day_overrides"], extras=inputs["extras"])
    totals = person_totals(lines, day_results, workers=settings.get("workers") or [], adjustments=adjustments)
    people = _people_rows(lines, day_results, totals, info := {o.id: {**order_info(o), **remake_open_info(o.structured_data)} for o in orders})
    add_day_manuals(db, people, lines, info, order_info)
    decorate_people(people, meta, cleared=lines.cleared, info=info, pending=lines.pending)
    return people, _all_checks(lines, day_checks, totals) + attach_branch(people, branch), readings


def _negative_notice(month: str, p: Mapping[str, Any]) -> dict[str, Any]:
    short = -int(p["total"])
    return {"code": NOTICE_NEGATIVE, "month": month, "worker": p["worker"], "amount": p["total"],
            "message": f"{p['worker']} 님은 지난달 조정을 넣으니 합계가 {p['total']:,}원으로 0원보다 적습니다."
                       f" 이번 달은 0원을 드리고, 모자란 {short:,}원은 다음 달 시공비에서 '지난달 남은 금액'으로 뺍니다."}


def _adjusted(db: Any, month: str, by_month: Mapping[str, list], *, settings: Mapping[str, Any], roster: Roster,
              reader: DistanceReader) -> tuple[list, list, Mapping[int, Any], list]:
    """지난달 조정 · 넘김을 넣어 그 달을 셈한다 → ``(사람들, 확인 필요들, 거리 읽기, 알림들)``."""
    def canon_key(name: str) -> str:
        return norm_name(roster.canon(name))

    def recompute(source: str) -> Optional[list]:
        basis = basis_of(by_month.get(source) or [])
        if basis is None:
            return None
        return _compute(db, source, settings=closed_settings(basis["pay"]), roster=_basis_roster(basis, roster), reader=reader)[0]

    latest_rows, old_unpaid = _earlier_rows(db, month)
    adjust, notices = month_adjustments(month, statements_by_month=by_month, recompute=recompute,
                                        canon_key=canon_key, latest_rows=latest_rows, old_unpaid=old_unpaid)
    amounts = {roster.canon(a["worker"]): sum(x["amount"] for x in a["lines"]) for a in adjust.values()}
    people, checks, readings = _compute(db, month, settings=settings, roster=roster, reader=reader,
                                        adjustments=amounts or None)
    for p in people:
        p["adjustments"] = list((adjust.get(p["worker_key"]) or {}).get("lines") or [])
        if int(p.get("total") or 0) < 0:
            notices.append(_negative_notice(month, p))
    return people, checks, readings, notices


def _worker_match(worker: Optional[str], roster: Roster) -> Optional[Callable[[Mapping[str, Any]], bool]]:
    """마감 사본 거르기 — 사본 열쇠와 지금 이름 둘 다로 찾는다(마감 뒤 이름을 바꾸고 옛 이름을 별명으로 넣어도)."""
    if not worker:
        return None
    wanted = {norm_name(worker), norm_name(roster.canon(worker))}
    return lambda p: p.get("worker_key") in wanted or norm_name(roster.canon(p.get("worker") or "")) in wanted


def _only(people: list, checks: list, roster: Roster, *, worker: Optional[str], day: Optional[str]) -> tuple[list, list]:
    """다 셈한 사람들 · 확인 필요에서 그 기사님 · 그날만 남긴다(비운 것은 거르지 않는다)."""
    if worker:
        key = norm_name(roster.canon(worker))
        people = [p for p in people if p["worker_key"] == key]
        checks = [c for c in checks if norm_name(roster.canon(c.get("worker") or "")) == key]
    if day:
        for p in people:
            p["days"] = [d for d in p["days"] if d["day"] == day]
        checks = [c for c in checks if c.get("day") == day]
    return people, checks


def month_view(db: Any, month: str, *, worker: Optional[str] = None, day: Optional[str] = None,
               status: Optional[str] = None, distance_reader: Optional[DistanceReader] = None,
               shipment_settings_loader: Optional[Callable[[], Mapping[str, Any]]] = None,
               today: Optional[date] = None, with_basis: bool = False) -> dict[str, Any]:
    """그 달(``'YYYY-MM'``) 화면 자료. 읽기만 한다(커밋 · 쓰기 없음). 마감된 달이면 사본(``closed: true``).

    Args:
        worker · day: 응답에서 그 기사님 · 그날만 남긴다. 셈은 달 전체로 한 뒤 거른다(합계 · 묶음 숫자는 달 전체).
        status: 시공 끝 거르기(:func:`month_extras.status_filter`). 숫자 칸 · 마감 칸은 달 전체 그대로.
        distance_reader: 거리 읽기(시험에서 가짜로 바꿔 끼운다).
        shipment_settings_loader: 출고 설정 읽기(시험에서 바꿔 끼운다).
        today: 오늘(마감은 그 달이 다 지난 뒤에만 — 시험에서 바꿔 끼운다). 없으면 한국 시각 오늘.
        with_basis: 열린 달이면 셈에 쓴 설정(:func:`calc_basis`)을 ``basis`` 로 같이 돌려준다(마감이 사본에 굳힌다).
    """
    if status not in (None, *STATUS_FILTERS):
        raise ValueError(f"unknown status filter: {status!r}")
    today = today or datetime_kst.get_today_kst()
    version, settings = load_settings(db)                                        # 1
    shipment = (shipment_settings_loader or _default_shipment_settings)() or {}  # 2
    by_month = _statements_by_month(db, month)                                   # 3
    statements = by_month.get(month) or []
    roster = roster_from_settings(shipment, settings)
    if any(s.status in CLOSED_STATUSES for s in statements):
        out = snapshot_payload(month, statements, version, today=today, match=_worker_match(worker, roster), day=day)
        fill_snapshot(db, out["people"], settings)
        return {**out, "people": status_filter(out["people"], status)}

    reader = distance_reader or _default_distance_reader
    people, checks, readings, notices = _adjusted(db, month, by_month, settings=settings, roster=roster, reader=reader)
    people = attach_advances(db, month, people, statements_by_month=by_month, settings=settings, canon=roster.canon,
                             recompute=lambda m: _adjusted(db, m, _statements_by_month(db, m), settings=settings,
                                                           roster=roster, reader=reader)[0])   # 가불
    people, checks, notices = without_as_duty(as_duty_keys(db, settings, roster.canon), roster.canon, people, checks,
                                              notices)   # AS 담당 기사님은 목록에서 뺀다
    for p in people:
        add_filled_units(p)
    apply_state(people, statements, checks, canon=roster.canon)
    summary = summary_of(people, len(checks))
    closing = closing_block(month=month, closed=False, people=people, checks_count=len(checks),
                            settings_version=version, today=today, notices=notices)
    distances = distance_dicts(readings)

    people, checks = _only(people, checks, roster, worker=worker, day=day)
    people = status_filter(people, status)

    out = {"month": month, "closed": False, "settings_version": version, "summary": summary,
           "closing": closing, "people": people, "checks": checks, "distances": distances}
    if with_basis:
        out["basis"] = calc_basis(settings, shipment)
    return out


def month_issues(db: Any, month: str, **kwargs: Any) -> dict[str, Any]:
    """그 달 확인 필요를 종류마다 묶어서(:func:`issues.collect_issues`). 인자는 :func:`month_view` 와 같다.

    마감된 달은 사본을 그대로 보이므로 확인 필요가 없다(여덟 가지가 모두 0 건).
    """
    view = month_view(db, month, **kwargs)
    found = with_order_info(db, collect_issues(view.get("checks") or []))
    return {"month": month, "closed": bool(view.get("closed")), **found}
