"""시공비 정산 — 재시공 재방문 줄(설계서 2026-12-16 재시공 §정산).

재방문은 AS 회차가 아니라 따로 된 '재시공' 줄로 기사님 내역 목록에 들어간다.

- 처음 시공일 · 처음 시공자는 그대로 두되, 재시공으로 접수된 품목은 그날 시공비를 절반만 센다(사장님 2026-12-21
  "재시공 1건의 경우 원 시공비의 절반을 정산"). 줄 · 자수는 그날 내역에 다 보인다. 취소된 접수는 다시 전액.
- 금액은 출고 · 정산 담당이 [정하기]로 넣은 ``pay.amount`` 가 있을 때만 합계에 든다. 정하기 전 줄은 0원으로 보이기만 한다.
- 운임(그날 다녀온 곳)에는 정하기와 상관없이 든다.
- 한 건에 시공자가 여럿이면 금액은 첫 시공자(명단에 있는 첫 사람 = ``payer``) 줄에만 싣는다. 금액 칸 · [정하기]도
  그 줄에만 있고, 나머지 분 줄은 "금액은 OO 님 줄에서 정합니다" 안내만 보인다(운임만 든다). 한 건에 금액 하나 ·
  실리는 곳 하나라 두 번 셀 일이 없다.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping

from foms.services.installer_pay.line_types import OrderIn, RemakeLine, RemakeVisit
from foms.services.orders.remake_state import OPEN_STATUSES, enabled

KIND = "remake"
_CLOSED_OUT = "CANCELLED"
# 기사님이 고른 까닭(시안 PhoneReport 39-42줄 단추 글). 적은 말이 있으면 그 말을 먼저 보인다.
_REASON_WORDS = {"make": "제작 잘못", "drawing": "도면 잘못", "measure": "실측 잘못", "unknown": "모름"}


def _reason(c: Mapping[str, Any]) -> str:
    note = str(c.get("note") or "").strip()
    return note or _REASON_WORDS.get(str(c.get("decided_reason") or c.get("reason") or ""), "")


def _first(c: Mapping[str, Any], order_dates: Iterable[str] = ()) -> tuple[str, tuple[str, ...]]:
    """처음 시공한 날 · 처음 시공자. 날은 회차가 적어 둔 날, 없으면 주문 시공일 가운데 가장 이른 날(접수한 날이 아니다)."""
    first = c.get("first_installers") if isinstance(c.get("first_installers"), Mapping) else {}
    names = tuple(str(w).strip() for w in (first.get("workers") or []) if str(w or "").strip())
    day = str(first.get("day") or "").strip()[:10] or min((str(d)[:10] for d in order_dates if d), default="")
    return day, names


def _refs(c: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(str(i.get("ref") or i.get("uid") or "") for i in (c.get("items") or []) if isinstance(i, Mapping))


def remake_item_keys(sd: Any) -> frozenset[str]:
    """취소 안 된 재시공 회차의 품목 열쇠 — uid 가 있으면 ``uid:…``, 없으면 ``ref:…``. 스위치가 꺼지면 빈 묶음."""
    if not enabled():
        return frozenset()
    remake = sd.get("remake") if isinstance(sd, Mapping) else None
    cycles = remake.get("cycles") if isinstance(remake, Mapping) else None
    out: set[str] = set()
    for c in cycles if isinstance(cycles, list) else []:
        if not isinstance(c, Mapping) or c.get("status") == _CLOSED_OUT:
            continue
        for i in c.get("items") or []:
            if isinstance(i, Mapping) and (i.get("uid") or i.get("ref") not in (None, "")):
                out.add(f"uid:{i['uid']}" if i.get("uid") else f"ref:{i['ref']}")
    return frozenset(out)


def is_remake_item(keys: frozenset[str], uid: Any, ref: Any) -> bool:
    """이 품목이 재시공 접수 품목인가 — uid 로 먼저, 없으면 ref 로 맞춘다."""
    return bool(keys) and ((bool(uid) and f"uid:{uid}" in keys) or f"ref:{ref}" in keys)


def remake_open_info(sd: Any) -> dict[str, Any]:
    """재방문 날이 아직 없고 아직 열려 있는 재시공 접수 건 — 처음 시공 줄 칩 "재시공 접수 · 장만"에 쓴다(줄이 아니라 주문 칸).

    닫힌 건(관리자 강제 완료로 재방문 없이 닫힌 것 포함)은 접수 중이 아니라 칩이 없다. 재방문까지 해서 닫힌 건의 정산 줄은
    :func:`remake_visits_from` 이 그대로 낸다.
    """
    if not enabled():
        return {}
    remake = sd.get("remake") if isinstance(sd, Mapping) else None
    cycles = remake.get("cycles") if isinstance(remake, Mapping) else None
    out = []
    for c in cycles if isinstance(cycles, list) else []:
        if not isinstance(c, Mapping) or c.get("status") not in OPEN_STATUSES:
            continue
        visit = c.get("visit") if isinstance(c.get("visit"), Mapping) else {}
        if str(visit.get("date") or "").strip():
            continue
        out.append({"no": int(c.get("no") or 0), "refs": list(_refs(c)),
                    "items": [str(i.get("name") or "") for i in (c.get("items") or []) if isinstance(i, Mapping)]})
    return {"remake_open": out} if out else {}


def remake_visits_from(sd: Any, order_dates: Iterable[str] = ()) -> tuple[RemakeVisit, ...]:
    """``structured_data['remake']`` → 재방문 표(취소 건 · 날짜나 시공자 없는 건은 뺀다). 스위치가 꺼지면 빈 표."""
    if not enabled():
        return ()
    remake = sd.get("remake") if isinstance(sd, Mapping) else None
    cycles = remake.get("cycles") if isinstance(remake, Mapping) else None
    ship = sd.get("shipment") if isinstance(sd, Mapping) and isinstance(sd.get("shipment"), Mapping) else {}
    order_dates = tuple(order_dates) or tuple(str(ship.get("construction_date") or "").replace(" ", "").split(",")[:1])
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
        first_day, first_workers = _first(c, order_dates)
        refs = _refs(c)
        out.append(RemakeVisit(cycle_id=str(c.get("cycle_id") or ""), no=int(c.get("no") or 0), day=day,
                               workers=workers, amount=None if amount is None else int(amount), items=items,
                               reason=_reason(c), first_day=first_day, first_workers=first_workers,
                               refs=refs))
    return tuple(out)


def add_remake(builder: Any, orders: Iterable[OrderIn]) -> None:
    """그 달 재방문마다 시공자별 줄을 ``result.remake_lines`` 에 붙이고 운임 칸(``visit``)에 넣는다."""
    for order in orders:
        for rv in order.remake_visits:
            if not rv.day.startswith(builder.month):
                continue
            workers = [w for w in (builder.roster.canon(name) for name in rv.workers) if w]
            payer = workers[0] if workers else ""
            for worker in workers:
                amount = int(rv.amount or 0) if worker == payer else 0
                builder.result.remake_lines.append(RemakeLine(
                    worker=worker, day=rv.day, order_id=int(order.order_id), cycle_id=rv.cycle_id, no=rv.no,
                    amount=amount, decided=rv.amount is not None, items=rv.items, reason=rv.reason,
                    first_day=rv.first_day, first_workers=rv.first_workers, refs=rv.refs, payer=payer))
                builder.visit(builder.key(worker), rv.day, int(order.order_id), frozenset())


def remake_dict(line: RemakeLine, info: Mapping[int, Mapping[str, str]]) -> dict[str, Any]:
    """화면 · 내려받기에 내는 재시공 줄 자료."""
    return {"kind": KIND, "order_id": line.order_id, "worker": line.worker, "day": line.day,
            "cycle_id": line.cycle_id, "no": line.no, "amount": line.amount, "decided": line.decided,
            "items": list(line.items), "reason": line.reason, "first_day": line.first_day,
            "first_workers": list(line.first_workers), "refs": list(line.refs), "payer": line.payer, **info.get(line.order_id, {})}


def remake_by(lines: Any, norm: Any) -> dict[tuple[str, str], list[RemakeLine]]:
    """``{(기사 열쇠, 날): [재시공 줄]}``."""
    out: dict[tuple[str, str], list[RemakeLine]] = {}
    for line in getattr(lines, "remake_lines", ()):
        out.setdefault((norm(line.worker), line.day), []).append(line)
    return out


def decided_total(lines: Any) -> int:
    """정한 재시공 금액 합(정하기 전 줄은 0)."""
    return sum(int(x.amount) for x in getattr(lines, "remake_lines", ()) if x.decided)
