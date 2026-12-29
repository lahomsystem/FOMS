"""완료 화면에 띄울 재시공 날을 뽑는다: 접수로 끝난 날과 다시 가서 끝낸 날.

재시공을 접수하면 그날 방문 줄이 닫히지만 닫은 시각은 남지 않는다. 그래서 재시공 기록(``remake.cycles``)에서
날짜 · 기사 · 사진을 읽는다. 다시 가서 끝낸 날(``redone``)은 완료 줄이 처음 시공일에만 서므로 따로 한 줄을 만든다.
읽기만 하므로 예전에 접수한 집도 함께 보인다. 취소한 접수는 줄이 없다.
"""
from __future__ import annotations

from typing import Any

from foms.areas.completion.service import as_visits as av
from foms.services.orders import remake_state as rs
from foms.services.orders.item_construction_done import item_lines, order_construction_dates

__all__ = ["REMAKE_KEY", "REASON_LABELS", "remake_days"]

REMAKE_KEY = "remake"
REASON_LABELS = {"make": "제작 잘못", "drawing": "도면 잘못", "measure": "실측 잘못"}


def _dict(value: Any) -> dict[str, Any]:
    """dict 가 아니면 빈 dict."""
    return value if isinstance(value, dict) else {}


def _register_attempt_id(cycle: dict[str, Any]) -> str:
    """접수 때 닫은 방문 줄의 id(없으면 빈 글)."""
    for step in cycle.get("transitions") or []:
        if isinstance(step, dict) and step.get("command") == "REMAKE_REGISTER":
            return str(_dict(step.get("payload")).get("attempt_id") or "")
    return ""


def _visited_day(sd: dict[str, Any], cycle: dict[str, Any], prev: dict[str, Any] | None, received: str) -> str:
    """다녀온 날 — 접수한 날까지의 시공일(두 번째 건부터는 앞 건의 재방문 날) 가운데 가장 늦은 날, 없으면 접수한 날."""
    if prev is not None:
        days = [rs.visit_date(prev)]
    else:
        days = [str(_dict(cycle.get("first_installers")).get("day") or "")[:10], *order_construction_dates(sd)]
    return max((d for d in days if d and d <= received), default=received)


def _keys(items: Any) -> set[Any]:
    """장마다 짝지을 열쇠 — 제품 번호(uid), 접수 때 번호가 없던 장은 줄 차례(나중에 번호가 붙어도 짝이 맞는다)."""
    keys = {i.get("uid") or i.get("index") for i in items or [] if isinstance(i, dict)}
    return keys - {None}


def _redone_day(cycle: dict[str, Any]) -> dict[str, Any] | None:
    """재시공하러 다시 가서 끝낸 날 한 건(끝내지 않았거나 재방문 날을 안 잡고 닫은 건은 None)."""
    closed, clock = av.kst_parts(cycle.get("closed_at"))
    day = rs.visit_date(cycle)
    if cycle.get("status") != rs.CLOSED or not closed or not day:
        return None
    workers = [str(w) for w in _dict(cycle.get("visit")).get("workers") or [] if w]
    return {"key": f"d{cycle.get('cycle_id') or cycle.get('no')}", "clock": clock, "day": min(day, closed), "kind": "redone",
            "installer": av.NAME_JOIN.join(workers),
            "note": ", ".join(str(i.get("name") or "") for i in cycle.get("items") or [] if isinstance(i, dict)),
            "attempt_id": "", "closed_at": str(cycle.get("closed_at")), "photo_ids": []}


def remake_days(sd: dict[str, Any]) -> list[dict[str, Any]]:
    """재시공 접수로 끝난 날 · 다시 가서 끝낸 날마다 한 건: 날짜 · 시각 · 기사 · 한 일 · 적은 말 · 방문 줄 id · 접수 사진 id."""
    out: list[dict[str, Any]] = []
    prev: dict[str, Any] | None = None
    for cycle in _dict(sd.get(REMAKE_KEY)).get("cycles") or []:
        if not isinstance(cycle, dict) or cycle.get("status") == rs.CANCELLED:
            continue
        received, clock = av.kst_parts(cycle.get("opened_at"))
        if not received:
            continue
        again = _keys(cycle.get("items"))
        left = [str(i.get("name") or "") for i in cycle.get("items") or [] if isinstance(i, dict)]
        if prev is None:
            rest = [line for line in item_lines(sd) if not {line.uid, line.index} & again]
            later = [line.name for line in rest if line.dates and min(line.dates) > received]  # 아직 시공일이 안 된 제품
            names = [line.name for line in rest if not (line.dates and min(line.dates) > received)]
            left += later
        else:  # 재방문 날은 그날 다시 달러 간 장만 따진다(다른 제품은 처음 간 날 이미 끝났다)
            names = [str(i.get("name") or "") for i in prev.get("items") or []
                     if isinstance(i, dict) and not {i.get("uid"), i.get("index")} & again]
        day = _visited_day(sd, cycle, prev, received)
        if out and out[-1]["kind"] == "redone" and out[-1]["day"] == day:
            out.pop()  # 끝냈다가 그날 다시 재시공을 접수했으면 끝낸 날이 아니다
        partial = bool(cycle.get("rest_installed")) and bool(names)
        reason = REASON_LABELS.get(str(cycle.get("reason") or ""), "")
        workers = [str(w) for w in _dict(cycle.get("first_installers")).get("workers") or [] if w]
        out.append({
            "key": f"r{cycle.get('cycle_id') or cycle.get('no')}", "clock": clock,
            "day": day,
            "kind": "partial" if partial else "fail",
            "installer": av.NAME_JOIN.join(workers) or str(cycle.get("opened_by") or ""),
            "note": ", ".join(names) if partial else " · ".join(x for x in ("재시공 접수", reason) if x),
            "attempt_id": _register_attempt_id(cycle),
            "photo_ids": [p for p in cycle.get("photo_ids") or [] if isinstance(p, int)],
        })
        if partial:
            out[-1]["remaining"] = ", ".join(name for name in left if name)
        redone = _redone_day(cycle)
        if redone is not None:
            out.append(redone)
        prev = cycle
    return out
