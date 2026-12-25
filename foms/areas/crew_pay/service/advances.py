"""가불과 앞 달에서 넘어온 돈을 셈에 붙인다."""

from __future__ import annotations

from datetime import date
from typing import Any, Callable, Iterable, Mapping, Optional

from foms.areas.crew_pay.queries.entries import read_advances
from foms.areas.crew_pay.schemas.month_names import shift_month
from foms.areas.crew_pay.service.person_totals import TAX_NONE, tax_breakdown
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.schemas.month_kinds import CLOSED_STATUSES

#: 열린 지난달을 다시 셈하며 거슬러 가는 최대 달 수.
LOOKBACK_MONTHS = 2

#: ``{달: 사람 사전 목록}`` — 열린 달을 지금 값(지난달 조정 포함, 가불 빼기 전)으로 셈한다.
Recompute = Callable[[str], list]


def _bounds(month: str) -> tuple[date, date]:
    first = date(int(month[:4]), int(month[5:7]), 1)
    nxt = shift_month(month, 1)
    return first, date.fromordinal(date(int(nxt[:4]), int(nxt[5:7]), 1).toordinal() - 1)


def _by_month(entries: Iterable[Any], key_of: Callable[[str], str]) -> dict[str, dict[str, list]]:
    """가불 줄 → ``{달: {사람 열쇠: [{id, date, amount, memo, worker}]}}``."""
    out: dict[str, dict[str, list]] = {}
    for e in entries:
        name = str(e.worker_name or e.worker_key or "")
        key = key_of(name)
        if not key:
            continue
        out.setdefault(e.work_date.strftime("%Y-%m"), {}).setdefault(key, []).append(
            {"id": int(e.id), "date": e.work_date.isoformat(), "amount": int(e.amount or 0),
             "memo": str(e.reason or ""), "worker": name})
    return out


def _closed_carry(rows: Iterable[Any], key_of: Callable[[str], str], names: dict[str, str]) -> Optional[dict[str, int]]:
    """마감 사본의 넘김(``advance_carry_out``). 그 달이 마감 전이면 None."""
    rows = list(rows or [])
    if not any(r.status in CLOSED_STATUSES for r in rows):
        return None
    out: dict[str, int] = {}
    for r in rows:
        if r.status not in CLOSED_STATUSES or not isinstance(r.lines, dict):
            continue
        amount = int(r.lines.get("advance_carry_out") or 0)
        if amount > 0:
            key = key_of(r.worker_name or "") or r.worker_key
            out[key] = out.get(key, 0) + amount
            names.setdefault(key, r.worker_name or key)
    return out


def _key(p: Mapping[str, Any], key_of: Callable[[str], str]) -> str:
    """사람 사전의 열쇠 — 지난달 조정(adjust)과 같이 이름을 맞춘 열쇠, 없으면 ``worker_key``."""
    return key_of(str(p.get("worker") or "")) or str(p.get("worker_key") or "")


def _pays(people: Iterable[Mapping[str, Any]], key_of: Callable[[str], str]) -> dict[str, int]:
    return {_key(p, key_of): max(0, int(p.get("pay") or 0)) for p in people or []}


def carry_in(month: str, *, statements_by_month: Mapping[str, Iterable[Any]], advances: Mapping[str, Mapping[str, list]],
             recompute: Recompute, key_of: Callable[[str], str], names: Optional[dict[str, str]] = None,
             depth: int = LOOKBACK_MONTHS) -> dict[str, int]:
    """``month`` 로 넘어오는 가불(사람 열쇠 → 원) — ``month`` 바로 앞 달의 넘김. ``names`` 에 열쇠 → 이름을 채운다."""
    names = {} if names is None else names
    source = shift_month(month, -1)
    closed = _closed_carry(statements_by_month.get(source) or [], key_of, names)
    if closed is not None:
        return closed
    if depth <= 0:
        return {}
    came = carry_in(source, statements_by_month=statements_by_month, advances=advances, recompute=recompute,
                    key_of=key_of, names=names, depth=depth - 1)
    given = {k: sum(a["amount"] for a in v) for k, v in (advances.get(source) or {}).items()}
    keys = set(came) | set(given)
    if not keys:
        return {}
    people = recompute(source) or []
    pays = _pays(people, key_of)
    for p in people:
        names.setdefault(_key(p, key_of), p["worker"])
    for key, rows in (advances.get(source) or {}).items():
        names.setdefault(key, rows[0]["worker"])
    out = {}
    for key in keys:
        left = came.get(key, 0) + given.get(key, 0) - pays.get(key, 0)
        if left > 0:
            out[key] = left
    return out


def _tax_types(settings: Mapping[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for w in settings.get("workers") or []:
        if not isinstance(w, Mapping) or not w.get("tax_type"):
            continue
        for label in [w.get("name"), *(w.get("aliases") or [])]:
            if norm_name(label):
                out[norm_name(label)] = str(w["tax_type"]).strip().upper()
    return out


def _empty_person(name: str, key: str, tax_type: Optional[str]) -> dict[str, Any]:
    """그 달 일 없이 가불(또는 넘어온 가불)만 있는 분 — 0원 행."""
    return {"worker": name, "worker_key": key, "construction": 0, "extras": 0, "freight": 0, "adjustment": 0,
            "total": 0, "tax_type": tax_type, "tax": tax_breakdown(0, tax_type or TAX_NONE), "pay": 0, "checks": [],
            "days": [], "adjustments": []}


def apply_one(person: dict[str, Any], given: list, came: int) -> None:
    """사람 사전 하나에 가불 칸을 붙인다(제자리 고침)."""
    total = sum(a["amount"] for a in given)
    pay = person.get("pay")
    taken = min(total + came, max(0, int(pay or 0)))
    person.update(advances=[{k: a[k] for k in ("id", "date", "amount", "memo")} for a in given],
                  advance_carry_in=came, advance_total=total,
                  pay_after_advance=None if pay is None else int(pay) - taken,
                  advance_carry_out=total + came - taken)


def attach_advances(db: Any, month: str, people: list[dict[str, Any]], *,
                    statements_by_month: Mapping[str, Iterable[Any]], settings: Mapping[str, Any],
                    canon: Callable[[str], str], recompute: Recompute) -> list[dict[str, Any]]:
    """열린 달 사람 사전마다 가불 칸을 붙인다 → 사람 목록(가불만 있는 분 행을 더해 이름 차례로). 쿼리 하나(가불 줄)."""
    def key_of(name: str) -> str:
        return norm_name(canon(name)) if name else ""

    first, _ = _bounds(shift_month(month, -LOOKBACK_MONTHS))
    _, last = _bounds(month)
    advances = _by_month(read_advances(db, first, last), key_of)
    names: dict[str, str] = {}
    came = carry_in(month, statements_by_month=statements_by_month, advances=advances, recompute=recompute,
                    key_of=key_of, names=names)
    mine = advances.get(month) or {}
    have = {_key(p, key_of) for p in people}
    taxes = _tax_types(settings)
    for key in sorted((set(mine) | set(came)) - have):
        name = canon(mine[key][0]["worker"] if key in mine else names.get(key) or key)
        people.append(_empty_person(name, key, taxes.get(key)))
    for p in people:
        key = _key(p, key_of)
        apply_one(p, mine.get(key) or [], int(came.get(key) or 0))
    people.sort(key=lambda p: p["worker"])
    return people
