"""설치 시공비 — AS 줄이 어느 AS 건인지 찾고, 그 건으로 자동 AS 줄 하나를 정한다(설계서 2026-12-15-as-main-installer-and-as-pay §2.4~2.6).

- 건 찾기: AS 방문일과 방문일이 같은 건, 없으면 지금 건(그것도 없으면 마지막 건).
- 시공 잘못 건에 본 시공자가 나갔으면 0원으로 닫는다(다녀왔으니 운임에는 든다). 다른 사람이 대신 나갔으면 지금 규칙.
- 월급 받는 AS 기사님 줄은 지금처럼 0원으로 닫는다. 그 건이 유상이면 '판단 필요'를 붙여 회계 담당자가 보게 한다
  (금액을 넣거나 0원으로 닫으면 확정 행이 이긴다 — ``lines._Builder.add_as``).
- 그 밖은 지금처럼 담당자가 AS 금액을 정할 때까지 확인 필요.

``structured_data`` 는 읽기만 한다. DB · Flask 없음.
"""
from __future__ import annotations

from dataclasses import replace
from typing import Any, Callable, Iterable, Mapping, Optional

from foms.services.as_content_safety import as_content_html_to_text
from foms.services.installer_pay.line_types import (
    AS_STATUSES,
    CANCELLED_STATUSES,
    REASON_AS_CHECK,
    REASON_AS_PAY_DECIDE,
    AsCase,
    AsConfirm,
    AsLine,
    OrderIn,
    Roster,
)
from foms.services.installer_pay.names import norm_name, split_name
from foms.services.orders.as_cycle_view import cycle_symptom_text
from foms.services.orders.as_fault import is_fault

__all__ = [
    "as_case_dict",
    "as_cases_from_structured",
    "as_names",
    "auto_as_line",
    "auto_as_lines",
    "case_for",
    "fault_own_line",
    "follow_worker",
    "main_keys",
    "no_visit_day",
    "with_case",
]

#: AS 줄에 보일 AS 내용 앞부분 글자 수.
CONTENT_MAX = 40
_BILLING_TYPES = ("free", "paid", "undecided")


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _visit_date(cycle: dict) -> Optional[str]:
    """그 건의 마지막 방문 잡기 · 풀기 기록의 방문일(``as_cycle_service._visit_projection`` 과 같은 규칙)."""
    for tr in reversed(cycle.get("transitions") or []):
        if isinstance(tr, dict) and tr.get("command") in ("AS_SCHEDULE", "AS_UNSCHEDULE"):
            return str(_dict(tr.get("payload")).get("visit_date") or "").strip()[:10] or None
    return None


def _billing(raw: Any) -> tuple[str, Optional[int]]:
    """비용 판정 → (무상/유상/미정, 유상 금액). 판정 기록이 없으면 ('', None)."""
    if not isinstance(raw, dict):
        return "", None
    kind = str(raw.get("type") or "free").strip().lower()
    kind = kind if kind in _BILLING_TYPES else "free"
    amount = raw.get("amount")
    ok = kind == "paid" and isinstance(amount, int) and not isinstance(amount, bool) and amount > 0
    return kind, amount if ok else None


def _cut(text: str) -> str:
    text = " ".join(str(text or "").split()).rstrip("…")
    return text if len(text) <= CONTENT_MAX else text[:CONTENT_MAX] + "…"


def _cycle_content(cycle: dict) -> str:
    return _cut(cycle_symptom_text(cycle))


def _legacy_content(shipment: dict) -> str:
    return _cut(as_content_html_to_text(shipment.get("as_content")))


def as_cases_from_structured(structured_data: Any, status: str = "") -> tuple[AsCase, ...]:
    """주문의 AS 건 표. 지금 건은 주문 칸 비용 판정을, 지난 건은 그 건에 봉인한 판정(``billing_snapshot``)을 쓴다.

    건 표식이 없는 옛 AS 주문은 주문 칸 판정 · AS 내용으로 건 하나(건 번호 없음)를 만든다.
    """
    sd = _dict(structured_data)
    shipment = _dict(sd.get("shipment"))
    lifecycle = _dict(sd.get("as_lifecycle"))
    cycles = [c for c in (lifecycle.get("cycles") or []) if isinstance(c, dict)]
    if not cycles and str(status or "").upper() not in AS_STATUSES:
        return ()
    flat = shipment.get("as_billing")
    if not cycles:
        kind, amount = _billing(flat)
        return (AsCase(cycle_id=None, billing=kind, customer_amount=amount, content=_legacy_content(shipment),
                       current=True),)
    current_id = str(lifecycle.get("current_cycle_id") or "")
    out = []
    for cycle in cycles:
        cid = str(cycle.get("cycle_id") or "") or None
        now = cid is not None and cid == current_id
        kind, amount = _billing(flat if now else cycle.get("billing_snapshot"))
        out.append(AsCase(cycle_id=cid, visit_date=_visit_date(cycle), fault=is_fault(cycle), billing=kind,
                          customer_amount=amount, content=_cycle_content(cycle), current=now,
                          no_visit=bool(_dict(cycle.get("no_visit")))))
    return tuple(out)


def no_visit_day(order: Optional[OrderIn], day: Optional[str]) -> bool:
    """그 방문일이 든 건이 방문 없이 종료한 건인가 — 그렇다면 AS 시공비 줄을 만들지 않는다."""
    case = case_for(order, day) if order is not None else None
    return bool(case and case.no_visit)


def _case_by_id(order: OrderIn, cycle_id: Optional[str]) -> Optional[AsCase]:
    return next((c for c in order.as_cases or () if c.cycle_id == cycle_id), None)


def case_for(order: OrderIn, day: Optional[str]) -> Optional[AsCase]:
    """그 방문일이 든 건 — 없으면 지금 건, 그것도 없으면 마지막 건."""
    cases = order.as_cases or ()
    for case in cases:
        if day and case.visit_date == day:
            return case
    done = next((v.cycle_id for v in order.as_done if v.day == day), None)
    if done:
        return _case_by_id(order, done)
    return next((c for c in cases if c.current), cases[-1] if cases else None)


def main_keys(order: OrderIn, roster: Roster) -> frozenset[str]:
    """본 시공자 칸 이름(명단 이름으로 나눠 지금 이름으로 맞춘 것)의 견줄 열쇠."""
    keys = set()
    for text in order.main_workers:
        for part in split_name(text, roster.all_names()).parts:
            name = roster.canon(part.name)
            if name:
                keys.add(norm_name(name))
    return frozenset(keys)


def as_names(texts: Iterable[str], roster: Roster) -> list[str]:
    """AS 나간 사람 칸 글 → 명단 이름(외주는 빼고 같은 이름은 한 번). AS 는 품목 번호를 보지 않는다."""
    names: dict[str, str] = {}
    for text in texts:
        for part in split_name(text, roster.all_names()).parts:
            name = roster.canon(part.name)
            if name and not roster.is_separate(name):
                names.setdefault(norm_name(name), name)
    return list(names.values())


def auto_as_lines(order: OrderIn, roster: Roster, in_month: Callable[[Optional[str]], bool]) -> list[AsLine]:
    """주문 하나의 그 달 자동 AS 줄 — 방문일 칸의 방문과, 다시 접수하거나 다음 날을 잡아 칸에서 사라진 지난 방문.

    적힌 기사님 수만큼 줄이 서고, 아무도 안 적혔으면 이름 빈 줄 하나다. 방문 없이 종료한 건은 뺀다.
    """
    status, day = str(order.status or "").upper(), order.as_visit_date
    if status in CANCELLED_STATUSES:
        return []
    mains = main_keys(order, roster)
    out: list[AsLine] = []
    if status in AS_STATUSES and in_month(day) and not no_visit_day(order, day):
        out += [auto_as_line(order, str(day), n, roster, mains) for n in as_names(order.as_workers, roster) or [""]]
    for visit in order.as_done:
        if not in_month(visit.day):
            continue
        here = {norm_name(line.slot_worker) for line in out if line.day == visit.day}
        names = as_names(visit.workers, roster) or [""]
        out += [auto_as_line(order, visit.day, n, roster, mains, _case_by_id(order, visit.cycle_id))
                for n in names if norm_name(n) not in here and (n or not here)]
    return out


def auto_as_line(order: OrderIn, day: str, name: str, roster: Roster, mains: frozenset[str],
                 case: Optional[AsCase] = None) -> AsLine:
    """확정 행이 없을 때의 AS 줄 하나. ``case`` 를 주지 않으면 그 방문일이 든 건을 찾는다."""
    case = case or case_for(order, day)
    base = AsLine(worker=name, day=day, order_id=order.order_id, slot_worker=name, case=case)
    if name and case is not None and case.fault and norm_name(name) in mains:
        return replace(base, confirmed=True, fault_own=True)
    if name and roster.is_as_technician(name):   # 월급 받는 AS 전담 기사님 — 저절로 0원(추가는 따로 넣는다)
        if case is not None and case.billing == "paid":
            return replace(base, salaried=True, checks=(REASON_AS_PAY_DECIDE,))
        return replace(base, confirmed=True, salaried=True)
    return replace(base, checks=(REASON_AS_CHECK,))


def follow_worker(auto: Iterable[AsLine], confirmed: Mapping[tuple[str, int, str], list[AsConfirm]],
                  canon: Callable[[str], str]) -> dict[tuple[str, int, str], list[AsConfirm]]:
    """확정한 뒤 주문의 시공자 칸이 바뀐 AS 확정을 지금 그 기사님 줄로 옮긴다.

    시공자 칸이 빈 채로 확정하고 나중에 그 기사님을 넣으면, 확정은 옛 칸(빈 이름)에 남고 새 이름의 줄이 또 서서
    AS 한 건이 두 줄이 된다. 확정할 때의 칸이 지금 없고 확정한 기사님의 줄이 지금 있을 때만 옮긴다.
    """
    slots = {(line.day, line.order_id, norm_name(line.slot_worker)) for line in auto}
    out: dict[tuple[str, int, str], list[AsConfirm]] = {}
    for key, group in confirmed.items():
        for c in group:
            mine = (key[0], key[1], norm_name(canon(c.worker)))
            out.setdefault(mine if key not in slots and mine[2] and mine in slots else key, []).append(c)
    return out


def with_case(line: AsLine, case: Optional[AsCase]) -> AsLine:
    """확정 행으로 세운 줄에도 그 건 정보를 싣는다(화면이 AS 내용 · 시공 잘못 단추를 그린다)."""
    return line if case is None or line.case is not None else replace(line, case=case)


def as_case_dict(line: AsLine) -> dict[str, Any]:
    """AS 줄 응답에 더하는 칸 — 건 번호 · 시공 잘못 · 무상/유상 · 고객 금액 · AS 내용 · 본 시공자 시공 잘못 0원."""
    case = line.case
    return {"cycle_id": case.cycle_id if case else None, "installer_fault": bool(case and case.fault),
            "billing": case.billing if case else "", "customer_amount": case.customer_amount if case else None,
            "as_content": case.content if case else "", "fault_own": line.fault_own}


def fault_own_line(line: AsLine, mains: frozenset[str]) -> AsLine:
    """확정 행으로 세운 줄도 시공 잘못 건에 본 시공자가 나갔으면 넣은 금액과 상관없이 0원으로 닫는다(사장님: 시공자 잘못이면 무상)."""
    case = line.case
    if line.absent or case is None or not case.fault or norm_name(line.worker) not in mains:
        return line
    return replace(line, amount=0, confirmed=True, checks=(), fault_own=True)
