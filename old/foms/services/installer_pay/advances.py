"""설치 시공비 — 가불(설계서 ``docs/specs/2026-12-19-installer-pay-phone-dashboard_SPEC.md`` §3.8, 2026-12-19 사장님).

가불은 줄 입력(``installer_pay_entry``)의 종류 ``ADVANCE`` 한 줄이다. 드린 날(``work_date``) · 금액(``amount``, 양수) ·
기사님(``worker_name`` · ``worker_key``) · 메모(``reason`` 칸에 담는다).

셈 규칙(사장님 답 "이대로 좋음"):

- 세금(3.3% · 부가세)은 가불 빼기 **전** 합계로 센다 — :func:`days.tax_breakdown` 는 손대지 않는다. ``pay`` 도 그대로다.
- 가불은 드린 날이 든 달의 세후 받을 돈(``pay``)에서 뺀다 → ``pay_after_advance``.
- 넘치면 그 달은 0원, 남은 가불은 다음 달에서 뺀다(``advance_carry_out`` → 다음 달 ``advance_carry_in``). 사람마다 따로.
- 그 달 일 없이 가불만(또는 넘어온 가불만) 있는 분은 0원짜리 사람 행을 더한다 — 마감 사본에 넘김이 남아야 다음 달이 읽는다.

넘어온 가불 셈(:func:`carry_in`): 지난달이 마감돼 있으면 그 사본의 ``advance_carry_out`` 을 읽고 멈춘다. 열린 달이면 그 달
가불 · 받을 돈으로 다시 세되 **두 달까지만** 거슬러 간다(그 앞은 마감 사본만 읽고, 열려 있으면 0 으로 본다). 열린 지난달에
가불도 넘어온 가불도 없으면 그 달은 다시 셈하지 않는다 — 보통은 쿼리 하나(가불 줄 읽기)만 는다.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Callable, Iterable, Mapping, Optional

from foms.services.installer_pay.adjust import shift_month
from foms.services.installer_pay.days import TAX_NONE, tax_breakdown
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.statements import CLOSED_STATUSES
from models import InstallerPayEntry

__all__ = ["ADVANCE_KIND", "LOOKBACK_MONTHS", "apply_one", "attach_advances", "carry_in"]

ADVANCE_KIND = "ADVANCE"
#: 열린 지난달을 다시 셈하며 거슬러 가는 최대 달 수.
LOOKBACK_MONTHS = 2

#: ``{달: 사람 사전 목록}`` — 열린 달을 지금 값(지난달 조정 포함, 가불 빼기 전)으로 셈한다.
Recompute = Callable[[str], list]


def _bounds(month: str) -> tuple[date, date]:
    first = date(int(month[:4]), int(month[5:7]), 1)
    nxt = shift_month(month, 1)
    return first, date.fromordinal(date(int(nxt[:4]), int(nxt[5:7]), 1).toordinal() - 1)


def _read(db: Any, first: date, last: date) -> list:
    return (db.query(InstallerPayEntry)
            .filter(InstallerPayEntry.kind == ADVANCE_KIND, InstallerPayEntry.voided_at.is_(None),
                    InstallerPayEntry.work_date >= first, InstallerPayEntry.work_date <= last)
            .order_by(InstallerPayEntry.work_date, InstallerPayEntry.id).all())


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
        if isinstance(w, Mapping) and w.get("tax_type"):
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
    advances = _by_month(_read(db, first, last), key_of)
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

