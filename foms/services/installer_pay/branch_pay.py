"""설치 시공비 — 지사(협력사) 기사님의 그 달 실측비와 운영비용(수당-002).

- 실측비: 담당자(대표 한 명)가 그 지사인 주문을 실측일마다 한 줄로 센다. 거점에서 잰 거리로 셈한다(:mod:`branch_rules`).
  거점 주소가 없거나 거리를 못 잰 집은 금액을 비우고 확인 필요에 올린다. 아직 가지 않은 집은 '실측 전'이라 합계에 넣지 않는다.
- 운영비용: 달마다 한 번. 그 달에 시공이 없어도 준다.
- 고친 기록: ``MEASURE``(실측일 · 주문 · 기사님마다 하나) · ``MONTHLY``(그 달 1일 · 기사님마다 하나)가 자동 값을 이긴다.

두 금액은 시공비(``construction``)에 들어가고, 사람 사전에는 지사만 ``branch`` 칸이 붙는다. 지사 기준이 그 달에 하나도 없으면
DB 를 더 읽지 않고 아무것도 바꾸지 않는다. 읽기만 한다. 쓰기는 :mod:`branch_entries` 가 한다.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable, Mapping, Optional

from foms.services import datetime_kst
from foms.services.installer_pay.branch_orders import (branch_labels, branch_order_query, is_branch_order, measure_days,
                                                       squeeze)
from foms.services.installer_pay.branch_rules import (ORIGIN_OK, branch_workers, measure_fee, origin_state)
from foms.services.installer_pay.distance_keys import origin_key_for
from foms.services.installer_pay.issues import (REASON_BRANCH_MOVED, REASON_NO_BRANCH_DISTANCE, REASON_NO_BRANCH_ORIGIN, SOURCE_LINE,
                                                SOURCE_PERSON, code_for_reason)
from foms.services.installer_pay.line_types import CANCELLED_STATUSES
from foms.services.installer_pay.month_extras import order_info
from foms.services.installer_pay.names import norm_name

__all__ = ["BranchMonth", "KIND_MEASURE", "KIND_MONTHLY", "attach_branch", "branch_counts", "branch_money",
           "load_branch"]

KIND_MEASURE, KIND_MONTHLY = "MEASURE", "MONTHLY"
MODE_KM, MODE_AMOUNT, MODE_OFF = "km", "amt", "off"
#: 실측 줄의 상태 — 합계에 듦 · 아직 안 감 · 거점 주소 없음 · 거리 못 잼 · 고친 뒤 실측일이 바뀜.
ST_OK, ST_BEFORE, ST_NO_ORIGIN, ST_NO_DISTANCE, ST_MOVED = "ok", "before", "no_origin", "no_distance", "moved"
_HELD = {ST_NO_ORIGIN: REASON_NO_BRANCH_ORIGIN, ST_NO_DISTANCE: REASON_NO_BRANCH_DISTANCE, ST_MOVED: REASON_BRANCH_MOVED}
#: '추가'나 '직접 넣은 줄'로 이미 넣은 것이 아닌지 살필 낱말.
_TWICE_WORDS = ("실측", "운영")


@dataclass
class BranchMonth:
    """그 달 지사 셈. ``people`` 은 기사님 열쇠 → ``branch`` 칸."""

    people: dict[str, dict[str, Any]] = field(default_factory=dict)
    checks: list[dict[str, Any]] = field(default_factory=list)


# --------------------------------------------------------------------------- #
# 줄 만들기
# --------------------------------------------------------------------------- #
def _km_text(meters: Optional[int]) -> Optional[float]:
    """보여 줄 km(소수 첫째 자리, 버림 — 79.96km 를 80.0km 로 보이지 않게)."""
    return None if meters is None else int(meters) // 100 / 10


def _priced(meters: Optional[int], rule: Optional[Mapping[str, Any]]) -> Optional[dict[str, int]]:
    return None if meters is None or not rule else measure_fee(meters, rule)


def _measure_line(order: Any, day: str, rule: Optional[Mapping[str, Any]], state: str, reading: Any, entry: Any,
                  record: Any, today: str, planned: bool) -> dict[str, Any]:
    """실측 한 줄. 고친 기록이 있으면 그것이 이긴다."""
    snap = entry.snapshot if entry is not None and isinstance(entry.snapshot, Mapping) else {}
    mode, added = snap.get("mode") if entry is not None else None, bool(snap.get("added"))
    meters = getattr(reading, "meters", None)
    auto = _priced(meters, rule)
    used, amount = auto, auto["amount"] if auto else None
    if mode == MODE_KM:
        meters = int(round(float(snap.get("km") or 0) * 1000))
        used = _priced(meters, rule)
        amount = used["amount"] if used else None
    elif mode in (MODE_AMOUNT, MODE_OFF):
        used, amount = None, int(entry.amount or 0) if mode == MODE_AMOUNT else 0
    if entry is not None and not planned and not added:
        status = ST_MOVED
    elif day > today:
        status = ST_BEFORE
    elif amount is None:
        status = ST_NO_DISTANCE if state == ORIGIN_OK else ST_NO_ORIGIN
    else:
        status = ST_OK
    return {"day": day, "order_id": order.id, **order_info(order), "km": _km_text(meters),
            "amount": amount if status == ST_OK else None, "base": used["base"] if used else None,
            "step": used["added"] if used else None, "auto_amount": auto["amount"] if auto else None,
            "auto_km": _km_text(getattr(reading, "meters", None)), "status": status, "mode": mode, "added": added,
            "distance_reason": "" if auto else str(getattr(reading, "reason", "") or ""),
            "cancelled": str(order.status or "") in CANCELLED_STATUSES, "trashed": bool(order.deleted_at),
            "entry_id": int(entry.id) if entry is not None else None, "record": record}


def _mark_doubles(rows: list[dict[str, Any]]) -> None:
    """같은 날 같은 주소로 주문이 둘 이상이거나, 한 주문에 실측일이 둘 이상이면 표시한다(한 번 다녀온 집에 두 번 줄 수 있어 담당자가 보게)."""
    seen: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for r in rows:
        if r["address"]:
            seen.setdefault((r["day"], squeeze(r["address"])), []).append(r)
    for group in seen.values():
        for r in group if len(group) > 1 else ():
            r["same_house"] = True
    for r in rows:
        if sum(x["order_id"] == r["order_id"] for x in rows if x["status"] != ST_MOVED) > 1:
            r["same_order"] = True


def _check(reason: str, worker: str, day: Optional[str], row: Optional[Mapping[str, Any]]) -> dict[str, Any]:
    out = dict.fromkeys(("reason", "code", "day", "order_id", "item_ref", "worker", "item_name", "item_units",
                         "entry_id", "target", "source"))
    out.update(reason=reason, code=code_for_reason(reason), day=day, worker=worker, target=KIND_MEASURE,
               order_id=row["order_id"] if row else None, entry_id=row["entry_id"] if row else None,
               item_name="실측", source=SOURCE_LINE if row else SOURCE_PERSON)
    return out


def _held_checks(worker: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """거점 주소가 없는 것은 사람마다 한 건, 거리를 못 잰 것과 고친 뒤 실측일이 바뀐 것은 집마다 한 건."""
    out = [_check(_HELD[r["status"]], worker, r["day"], r) for r in rows if r["status"] in (ST_NO_DISTANCE, ST_MOVED)]
    if any(r["status"] == ST_NO_ORIGIN for r in rows):
        out.append(_check(_HELD[ST_NO_ORIGIN], worker, None, None))
    return out


def _twice_notes(worker_key: str, lines: Any, extras: Iterable[Mapping[str, Any]]) -> list[str]:
    """이미 다른 칸에 적어 둔 실측비 · 운영비용이 있는가(두 번 주지 않게 알린다)."""
    names = [m.item_name for m in lines.manual_lines if m.worker_key == worker_key]
    names += [x["text"] for x in extras if x["worker_key"] == worker_key]
    hits = sorted({n.strip() for n in names if any(w in n for w in _TWICE_WORDS)})
    return [f"'추가'나 '직접 넣은 줄'에 이미 적은 것이 있습니다({', '.join(hits)}). 두 번 드리지 않는지 확인해 주세요."] if hits else []


def _monthly(day: str, fee: Optional[Mapping[str, Any]], entry: Any, record: Any) -> Optional[dict[str, Any]]:
    auto = int(fee["amount"]) if fee else None
    if entry is None and auto is None:
        return None
    return {"day": day, "amount": int(entry.amount or 0) if entry is not None else auto, "auto_amount": auto,
            "entry_id": int(entry.id) if entry is not None else None, "record": record,
            "reason": str((fee or {}).get("reason") or "")}


def load_branch(db: Any, month: str, lines: Any, entries: list, meta: Mapping[int, Mapping[str, Any]], *,
                settings: Mapping[str, Any], canon: Callable[[str], str], reader: Callable[..., Mapping[int, Any]]
                ) -> Optional[BranchMonth]:
    """그 달 지사 셈을 만들고 합계에 넣을 돈을 ``lines.branch_money`` 에 싣는다. 지사 기준이 없으면 None(쿼리 0).

    쿼리는 지사 수 · 주문 수와 상관없이 주문 한 벌(실측일 포함)과 거점마다 거리 한 번이다.
    """
    branches = branch_workers(settings, month)
    if not branches:
        return None
    mine = {(e.kind, norm_name(canon(e.worker_name or "")), e.order_id, e.work_date.isoformat()): e
            for e in entries if e.kind in (KIND_MEASURE, KIND_MONTHLY)}
    orders = branch_order_query(db, [x for w, _b in branches for x in branch_labels(w)], f"{month}-01", f"{month}-31",
                                [k[2] for k in mine if k[0] == KIND_MEASURE]).all()
    extras = [{"worker_key": norm_name(canon(e.worker_name or "")),
               "text": f"{(meta.get(int(e.id)) or {}).get('label') or ''} {e.reason or ''}"}
              for e in entries if e.kind == "EXTRA"]
    records = {k: {f: v.get(f, "") for f in ("reason", "created_by", "created_at")} for k, v in meta.items()}
    out, today = BranchMonth(), datetime_kst.get_today_kst().isoformat()
    for worker, rule_set in branches:
        name = canon(str(worker.get("name") or ""))
        key, rule = norm_name(name), rule_set["measure"]
        state, origin = origin_state(rule), (rule or {}).get("origin") or {}
        fixes = {(k[2], k[3]): e for k, e in mine.items() if k[0] == KIND_MEASURE and k[1] == key}
        plan = {(o.id, d) for o in orders if is_branch_order(o, branch_labels(worker)) for d in measure_days(o, month)} \
            if rule else set()
        by_id = {o.id: o for o in orders}
        wanted = [by_id[i] for i in sorted({i for i, _d in {*plan, *fixes}} & set(by_id))]
        origin_key = origin_key_for(origin.get("lat"), origin.get("lng")) if state == ORIGIN_OK else None
        readings = reader(db, wanted, origin_key) if origin_key and wanted else {}
        rows = [_measure_line(by_id[i], d, rule, state, readings.get(i), fixes.get((i, d)),
                              records.get(int(fixes[(i, d)].id)) if (i, d) in fixes else None, today, (i, d) in plan)
                for d, i in sorted((d, i) for i, d in {*plan, *fixes} if i in by_id)]
        _mark_doubles(rows)
        fee_entry = mine.get((KIND_MONTHLY, key, None, f"{month}-01"))
        monthly = _monthly(f"{month}-01", rule_set["monthly_fee"], fee_entry,
                           records.get(int(fee_entry.id)) if fee_entry is not None else None)
        measure_total = sum(r["amount"] or 0 for r in rows)
        out.people[key] = {
            "origin_state": state if rule else "", "origin_address": str(origin.get("address") or ""),
            "rule": {k: rule[k] for k in ("free_km", "base", "step_km", "step_pay")} if rule else None,
            "measures": rows, "measure_total": measure_total, "measure_count": sum(r["status"] == ST_OK for r in rows),
            "monthly": monthly, "monthly_total": monthly["amount"] if monthly else 0,
            "notes": _twice_notes(key, lines, extras)}
        out.checks += _held_checks(name, rows)
        lines.names.setdefault(key, name)
        lines.branch_money.append((name, measure_total + out.people[key]["monthly_total"]))
    return out


# --------------------------------------------------------------------------- #
# 사람 사전
# --------------------------------------------------------------------------- #
def _after_tax(person: Mapping[str, Any]) -> Optional[dict[str, int]]:
    """정산서 맨 아래 '세후' 줄의 칸마다 금액. 세금계산서로 받는 지사만. 칸을 더하면 받을 돈과 1원도 다르지 않게, 1원 미만은 시공비 칸에서 맞춘다."""
    if person.get("tax_type") != "VAT_10" or person.get("pay") is None:
        return None
    out = {k: int(person.get(k) or 0) * 110 // 100 for k in ("extras", "freight", "adjustment")}
    return {"construction": int(person["pay"]) - sum(out.values()), **out}


def attach_branch(people: list[dict[str, Any]], month: Optional[BranchMonth]) -> list[dict[str, Any]]:
    """지사 사람 사전에 ``branch`` 칸과 걸린 까닭을 붙인다 → 더할 확인 필요들."""
    if month is None:
        return []
    for p in people:
        cell = month.people.get(p["worker_key"])
        if cell is None:
            continue
        p["branch"] = {**cell, "install_total": int(p["construction"]) - branch_money({"branch": cell}),
                       "after_tax": _after_tax(p)}
        held = {r["status"] for r in cell["measures"]} & set(_HELD)
        p["checks"] = list(dict.fromkeys([*p["checks"], *(_HELD[s] for s in sorted(held))]))
    return month.checks


def branch_money(person: Mapping[str, Any]) -> int:
    """시공비(``construction``)에 든 실측비 + 운영비용. 지사가 아니면 0."""
    branch = person.get("branch") if isinstance(person.get("branch"), Mapping) else {}
    return int(branch.get("measure_total") or 0) + int(branch.get("monthly_total") or 0)


def branch_counts(people: Iterable[Mapping[str, Any]]) -> Optional[dict[str, int]]:
    """숫자 칸에 쓸 지사 합 — 지사가 한 곳도 없으면 None."""
    cells = [p["branch"] for p in people if isinstance(p.get("branch"), Mapping)]
    if not cells:
        return None
    return {k: sum(int(c.get(k) or 0) for c in cells) for k in ("measure_total", "measure_count", "monthly_total")}
