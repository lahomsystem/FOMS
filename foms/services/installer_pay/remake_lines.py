"""시공비 정산 — 재시공 재방문 줄(설계서 2026-12-16 재시공 §정산).

재방문은 AS 회차가 아니라 따로 된 '재시공' 줄로 기사님 내역 목록에 들어간다.

- 처음 시공비 · 처음 시공자는 건드리지 않는다(품목 줄은 처음 시공일 · 본 시공자 그대로).
- 금액은 출고 · 정산 담당이 [정하기]로 넣은 ``pay.amount`` 가 있을 때만 합계에 든다. 정하기 전 줄은 0원으로 보이기만 한다.
- 운임(그날 다녀온 곳)에는 정하기와 상관없이 든다.
- 한 건에 시공자가 여럿이면 금액은 첫 시공자 줄에 싣고, 나머지 분 줄은 0원 · 정함으로 둔다(운임만 든다).
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from foms.services.installer_pay.line_types import OrderIn, RemakeLine, RemakeVisit

KIND = "remake"
_CLOSED_OUT = "CANCELLED"


def remake_visits_from(sd: Any) -> tuple[RemakeVisit, ...]:
    """``structured_data['remake']`` → 재방문 표(취소 건 · 날짜나 시공자 없는 건은 뺀다)."""
    remake = sd.get("remake") if isinstance(sd, Mapping) else None
    cycles = remake.get("cycles") if isinstance(remake, Mapping) else None
    out: list[RemakeVisit] = []
    for c in cycles if isinstance(cycles, list) else []:
        if not isinstance(c, Mapping) or c.get("status") == _CLOSED_OUT:
            continue
        visit = c.get("visit") if isinstance(c.get("visit"), Mapping) else {}
        day = str(visit.get("date") or "").strip()[:10]
        workers = tuple(str(w).strip() for w in (visit.get("workers") or []) if str(w or "").strip())
        if not day or not workers:
            continue
        pay = c.get("pay") if isinstance(c.get("pay"), Mapping) else {}
        amount = pay.get("amount")
        items = tuple(str(i.get("name") or "") for i in (c.get("items") or []) if isinstance(i, Mapping))
        out.append(RemakeVisit(cycle_id=str(c.get("cycle_id") or ""), no=int(c.get("no") or 0), day=day,
                               workers=workers, amount=None if amount is None else int(amount), items=items))
    return tuple(out)


def add_remake(builder: Any, orders: Iterable[OrderIn]) -> None:
    """그 달 재방문마다 시공자별 줄을 ``result.remake_lines`` 에 붙이고 운임 칸(``visit``)에 넣는다."""
    for order in orders:
        for rv in order.remake_visits:
            if not rv.day.startswith(builder.month):
                continue
            for n, name in enumerate(rv.workers):
                worker = builder.roster.canon(name)
                if not worker:
                    continue
                decided = rv.amount is not None
                amount = int(rv.amount or 0) if n == 0 else 0
                builder.result.remake_lines.append(RemakeLine(
                    worker=worker, day=rv.day, order_id=int(order.order_id), cycle_id=rv.cycle_id, no=rv.no,
                    amount=amount, decided=decided, items=rv.items))
                builder.visit(builder.key(worker), rv.day, int(order.order_id), frozenset())


def remake_dict(line: RemakeLine, info: Mapping[int, Mapping[str, str]]) -> dict[str, Any]:
    """화면 · 내려받기에 내는 재시공 줄 자료."""
    return {"kind": KIND, "order_id": line.order_id, "worker": line.worker, "day": line.day,
            "cycle_id": line.cycle_id, "no": line.no, "amount": line.amount, "decided": line.decided,
            "items": list(line.items), **info.get(line.order_id, {})}


def remake_by(lines: Any, norm: Any) -> dict[tuple[str, str], list[RemakeLine]]:
    """``{(기사 열쇠, 날): [재시공 줄]}``."""
    out: dict[tuple[str, str], list[RemakeLine]] = {}
    for line in getattr(lines, "remake_lines", ()):
        out.setdefault((norm(line.worker), line.day), []).append(line)
    return out


def decided_total(lines: Any) -> int:
    """정한 재시공 금액 합(정하기 전 줄은 0)."""
    return sum(int(x.amount) for x in getattr(lines, "remake_lines", ()) if x.decided)
