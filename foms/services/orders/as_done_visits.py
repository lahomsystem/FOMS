"""이미 다녀온 AS 방문을 AS 이력에서 찾는다 — 주문의 'AS 방문일' 칸은 한 칸이라 지난 방문이 남지 않는다.

AS 를 다시 접수하면 방문일 칸과 AS 기사 칸이 비고, 미결로 끝나 다음 날을 잡으면 방문일 칸이 새 날로 바뀐다. 그래도
다녀온 기사님의 시공비는 남아야 하므로(사장님 12-29) 정산은 이 모듈이 돌려주는 지난 방문도 AS 줄로 세운다.

다녀왔다고 보는 근거는 둘이다.

* 끝난 건 — 방문일을 잡았거나 기사님이 [AS 처리 완료]를 눌렀다. 둘 다 없으면 사무실이 날짜만 적어 닫은 건이라 뺀다.
* 미결 판정 — 다녀왔지만 못 끝낸 방문. 건이 아직 열려 있어도 센다.

방문 없이 종료한 건과 영업이 물건만 전한 건은 뺀다. 순수 함수만 둔다(``structured_data`` 는 읽기만 한다).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from foms.services.datetime_kst import format_datetime_kst
from foms.services.orders.as_assignees import recorded_assignees
from foms.services.orders.as_cycle_status import AS_COMPLETED, cycle_status
from foms.services.orders.as_no_visit_policy import NO_VISIT_KEY
from foms.services.shipment.item_workers import clean_names, norm_name

__all__ = ["DONE_KIND", "DoneVisit", "done_visit_days", "done_visits"]

#: 일정 찾기 표의 종류 — 지난 AS 방문일. 정산만 읽고 화면(폰 · 출고 · 태블릿)은 읽지 않는다.
DONE_KIND = "as_done"


@dataclass(frozen=True)
class DoneVisit:
    """다녀온 AS 방문 하나. ``workers`` 가 비면 누가 갔는지 기록이 없다."""

    day: str
    workers: tuple[str, ...] = ()
    cycle_id: Optional[str] = None


def _dict(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _dicts(value: Any) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _day(value: Any) -> str:
    text = str(value or "").strip()[:10]
    return text if len(text) == 10 and text[4] == text[7] == "-" else ""


def _planned_days(cycle: dict) -> list[str]:
    """그 건에 잡았던 방문일(적은 차례). 방문을 푼 기록은 빈 글이다."""
    return [_day(_dict(t.get("payload")).get("visit_date")) for t in _dicts(cycle.get("transitions"))
            if t.get("command") in ("AS_SCHEDULE", "AS_UNSCHEDULE")]


def _merged(*groups: Any) -> tuple[str, ...]:
    names: dict[str, str] = {}
    for group in groups:
        for name in clean_names(group):
            names.setdefault(norm_name(name), name)
    return tuple(names.values())


def _was_delivery(cycle: dict, following: Optional[dict]) -> bool:
    """영업이 물건만 전한 건인가 — 다음 접수가 덮기 전에 남긴 전달 배정이 있거나 그 건 분류가 영업 전달이다."""
    prior = _dict(_dict(following).get("pre_register"))
    return bool(prior.get("sales_delivery")) or bool(_dict(cycle.get("classification")).get("sales_delivery"))


def _delivery_now(shipment: dict) -> bool:
    """지금 건이 영업 전달인가. ``shipment_dashboard_helpers.is_sales_delivery_sd`` 와 같은 값(부르면 import 가 돌고 돈다)."""
    return str(shipment.get("sales_delivery")).strip().lower() in ("true", "1", "yes")


def _unfinished(cycle: dict, log: list[dict]) -> list[DoneVisit]:
    """미결로 끝난 방문들. 날은 판정한 날까지 잡았던 방문일 가운데 가장 늦은 날이고, 없으면 판정한 날이다."""
    cid, planned, out = cycle.get("cycle_id"), [d for d in _planned_days(cycle) if d], []
    for entry in log:
        if entry.get("type") != "verdict" or entry.get("verdict") != "unresolved":
            continue
        judged = _day(format_datetime_kst(entry.get("ts"), "%Y-%m-%d"))
        if not judged:
            continue
        before = [e for e in recorded_assignees(cycle) if str(e.get("at") or "") <= str(entry.get("ts") or "")]
        pressed = [e.get("by") for e in log if e.get("type") == "completion" and e.get("round") == entry.get("round")]
        out.append(DoneVisit(max((d for d in planned if d <= judged), default=judged),
                             _merged(before[-1].get("names") if before else None, pressed), cid))
    return out


def _finished(cycle: dict, cell: Any, log: list[dict]) -> Optional[DoneVisit]:
    """끝난 건의 마지막 방문. 방문일을 잡지 않은 건은 기사님이 완료를 눌렀을 때만 완료일로 센다.

    ``cell`` 은 그 건의 AS 기사 칸 글이다 — 맡은 기사 이력이 없을 때만 본다.
    """
    if cycle_status(cycle) != AS_COMPLETED:
        return None
    planned, closed = _planned_days(cycle), _day(cycle.get("completed_date"))
    unfinished = {e.get("round") for e in log if e.get("type") == "verdict" and e.get("verdict") == "unresolved"}
    pressed = [e.get("by") for e in log if e.get("type") == "completion" and e.get("round") not in unfinished]
    day = planned[-1] if planned else ""
    if not day or (closed and day > closed):   # 방문일을 안 잡았거나 그날이 오기 전에 닫았다
        day = closed if pressed else ""
    if not day:
        return None
    recorded = recorded_assignees(cycle)
    names = _merged(recorded[-1].get("names") if recorded else cell, pressed)   # 맡은 기사 + 완료를 누른 기사
    return DoneVisit(day, names, cycle.get("cycle_id"))


def done_visits(structured_data: Any) -> tuple[DoneVisit, ...]:
    """지금 'AS 방문일' 칸으로는 보이지 않는 다녀온 방문들(건 차례 · 방문 차례).

    지금 건은 방문일 칸이 차 있으면 미결 방문만 돌려준다 — 끝난 방문은 정산이 이미 그 칸으로 세운다. 미결로
    판정하고 아직 다음 날을 안 잡았으면 방문일 칸이 그 방문이므로 그것도 뺀다. 다시 접수했다가 그 접수를 취소하면
    끝난 건이 지금 건으로 돌아와도 방문일 칸은 빈 채라, 그때는 끝난 방문도 돌려준다.
    """
    sd = _dict(structured_data)
    lifecycle = _dict(sd.get("as_lifecycle"))
    cycles = _dicts(lifecycle.get("cycles"))
    shipment = _dict(sd.get("shipment"))
    logs = [e for e in _dicts(shipment.get("as_log")) if e.get("deleted") is not True]
    slot = _day(_dict(_dict(sd.get("schedule")).get("as_visit")).get("date"))
    out: list[DoneVisit] = []
    for index, cycle in enumerate(cycles):
        following = cycles[index + 1] if index + 1 < len(cycles) else None
        if cycle.get(NO_VISIT_KEY) or _was_delivery(cycle, following):
            continue
        cid = cycle.get("cycle_id")
        log = [e for e in logs if cid and e.get("cycle_id") == cid]
        visits = _unfinished(cycle, log)
        if cid and cid == lifecycle.get("current_cycle_id"):
            out.extend(v for v in visits if v.day != slot)
            last = None if slot or _delivery_now(shipment) else _finished(
                cycle, shipment.get("construction_workers"), log)
            if last is not None and all(v.day != last.day for v in visits):
                out.append(last)
            continue
        before = _dict(_dict(_dict(following).get("pre_register")).get("construction_workers")).get("before")
        last = _finished(cycle, before, log)
        out.extend(v for v in visits if last is None or v.day != last.day)
        if last is not None:
            out.append(last)
    return tuple(out)


def done_visit_days(structured_data: Any) -> list[str]:
    """일정 찾기 표에 남길 지난 방문일(겹친 날은 한 번)."""
    return sorted({v.day for v in done_visits(structured_data)})
