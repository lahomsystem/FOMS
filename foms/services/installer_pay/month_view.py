"""설치 시공비 — 달 모으기(설계서 ``docs/specs/2026-12-09-installer-pay_SPEC.md`` §5.3.2 · §5.5.1).

한 달 자료를 DB 에서 한 번에 읽어 순수 계산(:mod:`lines` · :mod:`days`)에 넘기고, 화면이 받을 사전을 만든다.

쿼리(사람 · 주문 수가 늘어도 그대로):

1. 시공비 설정  2. 출고 설정(요청 안 캐시)  3. 그 달 명세 행 — 마감된 달이면 여기서 끝(사본을 그대로)
4. 그 달 주문(날짜 찾기 표 → 주문, 휴지통 · 초안 · 취소 빼기를 같은 쿼리에 — 그 달 AS 방문 확정 행이 있는 주문도
   같이: 회차가 바뀌어 방문일 칸이 지워져도 확정 줄의 운임 거리를 읽는다)  5. 그 달 줄 입력(무효 행 빼고)  6. 거리 기억

줄 입력은 :mod:`entry_inputs` 가 순수 입력으로 바꾸고, 확인 필요 묶기는 :mod:`issues` 가 한다(:func:`month_issues`).
명세 상태(확인 끝 지문 · 돈 드림) · 마감 칸 · 마감 사본 읽기는 :mod:`statements`, 지난달 조정은 :mod:`adjust` 가 한다.
3 의 명세 행은 앞뒤 석 달까지 한 번에 읽고, 앞 석 달 가운데 마감한 달은 4 · 5 · 6 을 그 달로 한 번 더 돌려 다시 셈한다
(조정 줄 — 주문 수와 상관없이 달마다 같은 쿼리 수). 다시 셈은 그 달 사본에 굳힌 셈 설정(:func:`calc_basis`)으로 한다 —
설정만 바뀐 것은 조정이 되지 않고 주문이 바뀐 것만 남는다. 열린 달이면 7. 넘김 · 오래된 안 드림 명세 행을 한 번 더 읽는다
(이번 달 앞 마지막 마감 달의 합계 0 밑 행 + 석 달보다 앞 달의 안 드린 행).

마감된 달은 사본만 읽는다 — 달 화면 API 와 엑셀이 모두 이 :func:`month_view` 를 입구로 쓰므로 둘 다 ``closed: true`` 인
사본을 열린 달과 같은 모양으로 받는다. 내역 창 · 거르기용 덧칸(고객 · 줄 합계 · 고친 기록)과 옛 사본 채우기,
시공 끝 거르기는 :mod:`month_extras` 가 한다.

``structured_data`` 는 읽기만 한다. 거리 읽기는 ``distance_reader`` 인자로 바꿔 끼울 수 있다(기본은
:func:`foms.services.installer_pay.distance.read_distances` — 카카오를 부르지 않고 행을 쓰지 않는다).
"""
from __future__ import annotations

import calendar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction
import copy
from dataclasses import replace
from typing import Any, Callable, Iterable, Mapping, Optional

from sqlalchemy import and_, func, or_

from foms.services import datetime_kst
from foms.services.erp_shipment_settings import load_erp_shipment_settings
from foms.services.erp_template_filters import item_spec_w300_value
from foms.services.orders.drawing_confirm_partial import is_item_cancelled
from foms.services.production.ship_dates import loaded_build_days
from foms.services.shipment.item_workers import clean_names, order_names
from foms.services.shipment.separate_install import separate_map
from foms.services.shipment_dashboard_helpers import shipment_dashboard_order_scope
from foms.services.installer_pay.as_cases import as_case_dict
from foms.services.installer_pay.as_duty import as_duty_keys, without_as_duty
from foms.services.installer_pay.branch_pay import attach_branch, load_branch
from foms.services.installer_pay.distance import distance_dicts, origin_from_settings, read_distances
from foms.services.installer_pay.days import REASON_NO_TAX_TYPE, DayResult, compute_days, person_totals
from foms.services.installer_pay.freight_region import closed_settings, frozen_settings
from foms.services.installer_pay.entry_inputs import entries_to_inputs
from foms.services.installer_pay.manual_lines import add_day_manuals, attach_manuals
from foms.services.installer_pay.order_input import main_workers_of
from foms.services.installer_pay.remake_lines import remake_by, remake_dict, remake_open_info
from foms.services.installer_pay.lines import (
    CANCELLED_STATUSES,
    REASON_NO_CATEGORY,
    REASON_ORPHAN_OVERRIDE,
    Check,
    LinesResult,
    OrderIn,
    Roster,
    build_lines,
    order_from_structured,
    units_text,
)
from foms.services.installer_pay.issues import (
    SOURCE_DAY,
    SOURCE_ITEM,
    SOURCE_LINE,
    SOURCE_PERSON,
    code_for_reason,
    collect_issues,
)
from foms.services.installer_pay.adjust import WINDOW_MONTHS, basis_of, month_adjustments, months_around, shift_month
from foms.services.installer_pay.month_extras import (
    NO_CUSTOMER,
    STATUS_FILTERS,
    addresses_of, decorate_people,
    entries_with_names,
    entry_meta,
    fill_snapshot,
    order_info,
    status_filter, with_order_info,
)
from foms.services.installer_pay.names import aliases_from_settings, norm_name
from foms.services.installer_pay.settings import load_settings
from foms.services.installer_pay.statements import (add_filled_units, apply_state, closing_block, snapshot_payload,
                                                    summary_of, CLOSED_STATUSES as _CLOSED)
from foms.services.installer_pay.advances import attach_advances
from models import InstallerPayEntry, InstallerPayStatement, Order, OrderScheduleDate

__all__ = ["CLOSED_STATUSES", "DistanceReader", "STATUS_FILTERS", "calc_basis", "month_bounds", "month_issues",
           "month_view", "orders_from_rows"]

#: 사본을 그대로 돌려주는 명세 상태(설계서 §5.2.4).
CLOSED_STATUSES = frozenset(_CLOSED)
#: 달 화면이 보는 날짜 찾기 표 종류 — 본 시공일 · AS 방문일(지금 · 지난 방문) · 재시공 재방문일(열린 건 · 닫힌 건).
_SCHEDULE_KINDS = ("construction", "as_visit", "as_done", "remake_visit", "remake_done")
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


def _month_orders(db: Any, first: date, last: date) -> list[Order]:
    ids = db.query(OrderScheduleDate.order_id).filter(
        OrderScheduleDate.kind.in_(_SCHEDULE_KINDS),
        OrderScheduleDate.date >= first.isoformat(),
        OrderScheduleDate.date <= last.isoformat(),
    )
    # 확정한 AS 줄은 방문일 칸이 지워져도 남는다 — 그 주문도 읽어야 운임 거리를 잰다(같은 쿼리 안 하위 쿼리).
    as_ids = db.query(InstallerPayEntry.order_id).filter(
        InstallerPayEntry.kind == "AS_VISIT",
        InstallerPayEntry.voided_at.is_(None),
        InstallerPayEntry.order_id.isnot(None),
        InstallerPayEntry.work_date >= first,
        InstallerPayEntry.work_date <= last,
    )
    return (
        db.query(Order)
        .filter(
            or_(Order.id.in_(ids), Order.id.in_(as_ids)),
            Order.active_filter(),
            shipment_dashboard_order_scope(),
            or_(Order.status.is_(None), Order.status.notin_(tuple(CANCELLED_STATUSES))),
        )
        .order_by(Order.id)
        .all()
    )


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


def _statements_by_month(db: Any, month: str) -> dict[str, list[InstallerPayStatement]]:
    rows = db.query(InstallerPayStatement).filter(InstallerPayStatement.month.in_(months_around(month))).all()  # 3
    out: dict[str, list[InstallerPayStatement]] = {}
    for row in rows:
        out.setdefault(row.month, []).append(row)
    return out


def _earlier_rows(db: Any, month: str) -> tuple[list, list]:
    """(이번 달 앞 마지막 마감 달의 합계 0 밑 행, 석 달보다 앞 달의 안 드린 행) — 쿼리 하나(7)."""
    Stmt = InstallerPayStatement
    latest = (db.query(func.max(Stmt.month))
              .filter(Stmt.month < month, Stmt.status.in_(tuple(CLOSED_STATUSES))).scalar_subquery())
    window_start = shift_month(month, -WINDOW_MONTHS)
    rows = db.query(Stmt).filter(or_(
        and_(Stmt.month == latest, Stmt.status.in_(tuple(CLOSED_STATUSES)), Stmt.gross < 0),
        and_(Stmt.month < window_start, Stmt.status == "CLOSED"),
    )).order_by(Stmt.month, Stmt.id).all()
    negative = [r for r in rows if int(r.gross or 0) < 0 and r.status in CLOSED_STATUSES]
    old_unpaid = [r for r in rows if r.month < window_start and r.status == "CLOSED"]
    return negative, old_unpaid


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
        out["people"] = status_filter(out["people"], status)
        return out

    reader = distance_reader or _default_distance_reader
    people, checks, readings, notices = _adjusted(db, month, by_month, settings=settings, roster=roster, reader=reader)
    people = attach_advances(db, month, people, statements_by_month=by_month, settings=settings, canon=roster.canon,
                             recompute=lambda m: _adjusted(db, m, _statements_by_month(db, m), settings=settings,
                                                           roster=roster, reader=reader)[0])   # 가불(§3.8)
    people, checks, notices = without_as_duty(as_duty_keys(db, settings, roster.canon), roster.canon, people, checks,
                                              notices)   # AS 담당 기사님은 목록에서 뺀다(사장님 12-22)
    for p in people:
        add_filled_units(p)
    apply_state(people, statements, checks, canon=roster.canon)
    summary = summary_of(people, len(checks))
    closing = closing_block(month=month, closed=False, people=people, checks_count=len(checks),
                            settings_version=version, today=today, notices=notices)
    distances = distance_dicts(readings)

    if worker:
        key = norm_name(roster.canon(worker))
        people = [p for p in people if p["worker_key"] == key]
        checks = [c for c in checks if norm_name(roster.canon(c.get("worker") or "")) == key]
    if day:
        for p in people:
            p["days"] = [d for d in p["days"] if d["day"] == day]
        checks = [c for c in checks if c.get("day") == day]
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
