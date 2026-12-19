"""출고 화면 맨 위 '재시공 묶음' — 열린 재시공 건과 재방문 잡기 판 자료(설계서 2026-12-16-remake-one-item §출고).

사장님 결정 "맨 위 재시공 묶음": 출고 화면 맨 위에 열린 재시공 건을 모아 보이고, 출고가 접수 때부터 재방문 날짜 ·
시공자를 잡는다(공장 단계와 상관없음 — 공장 상태는 상태 칸에 보여 주기만). 재방문 날짜가 잡히면 그날 표에도
'재시공 방문' 줄로 뜬다(:func:`remake_visit_dates` · :func:`attach_remake_visit_text`). 스위치가 꺼지면 아무것도 없다.
"""
from __future__ import annotations

from typing import Any, Iterable, Optional

from sqlalchemy import false

from foms.services.orders import remake_state as rs
from foms.services.orders.drawing_confirm_partial import item_ref

#: 일정 칸 종류(``order_date_sync`` 가 열린 건의 재방문 날짜를 이 이름으로 낸다).
KIND = "remake_visit"
#: 그날 표 줄에 붙이는 글(시공자 칸 아래 작은 글 — AS 방문 글과 같은 자리).
VISIT_TEXT = "재시공 방문"

_STATUS_WORDS = {rs.RECEIVED: "접수", rs.DRAWING_FIX: "도면 고치는 중", rs.TO_FACTORY: "공장으로 넘어감",
                 rs.MAKING: "만드는 중", rs.MADE: "제작 완료"}
_WEEK = "월화수목금토일"
#: 기사님이 접수 때 고른 까닭(공장이 다시 정했으면 그 까닭) — 정산 · 생산 화면과 같은 말.
_REASON_WORDS = {"make": "제작 잘못", "drawing": "도면 잘못", "measure": "실측 잘못", "unknown": "모름"}
#: 재방문 시간 고르기 칸 — 값 "" 은 '시간 미정'.
TIME_CHOICES = ("오전", "오후")


def kind_condition(kind_column: Any) -> Any:
    """출고 표 일정 조인에 더할 조건 — 스위치가 꺼지면 늘 거짓."""
    return kind_column == KIND if rs.enabled() else false()


def remake_visit_dates(order: Any) -> set[str]:
    """주문의 재방문 날짜(일정 칸) — 스위치가 꺼지면 빈 집합."""
    if not rs.enabled():
        return set()
    return {str(d.date) for d in (getattr(order, "schedule_dates", None) or []) if d.kind == KIND and d.date}


def remake_visit_items(sd: Any, items: list[Any], raw_items: Any, days: tuple[str, ...]) -> list[Any]:
    """그날(기간) 재방문하는 열린 건이면 ``items`` 가운데 다시 만들 장만 낸다 — 아니면 빈 목록(쿼리 0, 읽기만).

    ``visible_items_for_dates`` 가 나눠 시공 줄의 '그날 품목'과 같은 길로 부른다. 건의 장은 uid(없으면 ``idx:<자리>``)로 찾고,
    자리는 취소 품목을 빼기 전 ``raw_items`` 기준이다. 스위치가 꺼졌거나 열린 건 · 재방문 날이 없으면 빈 목록.

    Args:
        sd: 주문 ``structured_data``.
        items: 그날 후보 품목(취소 품목은 이미 빠진 것 — 같은 사전 객체).
        raw_items: 취소 품목을 빼기 전 ``sd['items']``(자리 번호 기준).
        days: 보는 날 — 하루면 ``(날,)``, 기간이면 ``(시작, 끝)``.

    Returns:
        ``items`` 의 부분 목록(차례 그대로).
    """
    if not days or not rs.enabled():
        return []
    cycle = rs.open_cycle(sd)
    day = rs.visit_date(cycle) if cycle else None
    if not day or not (days[0] <= day <= days[-1]):
        return []
    refs = {str(v) for i in cycle.get("items") or [] if isinstance(i, dict) for v in (i.get("uid"), i.get("ref")) if v}
    raw = raw_items if isinstance(raw_items, list) else []
    mine = {id(it) for n, it in enumerate(raw) if isinstance(it, dict) and item_ref(raw, n) in refs}
    return [it for it in items if id(it) in mine]


def _md(day: str) -> str:
    try:
        return f"{int(day[5:7])}/{int(day[8:10])}"
    except (TypeError, ValueError):
        return ""


def attach_remake_visit_text(rows: Iterable[Any], *, target_date: Optional[str] = None,
                             date_from: Optional[str] = None, date_to: Optional[str] = None) -> None:
    """그날(기간) 재방문이 있는 줄에 '재시공 방문'(기간 보기는 날짜까지)을 붙인다. ``attach_shipment_row_kinds`` 뒤에 부른다."""
    for r in rows:
        days = remake_visit_dates(r)
        if target_date:
            hit = sorted(d for d in days if d == str(target_date))
        elif date_from and date_to:
            hit = sorted(d for d in days if str(date_from) <= d <= str(date_to))
        else:
            hit = []
        if not hit:
            continue
        text = VISIT_TEXT if target_date else f"{VISIT_TEXT} " + " · ".join(_md(d) for d in hit)
        setattr(r, "schedule_as_visit_text", text)


def _when(visit: dict) -> str:
    """'2026-12-19 (토) 오전' — 판의 날짜 칸 첫 값."""
    day = str(visit.get("date") or "")
    if not day:
        return ""
    try:
        from datetime import date
        week = _WEEK[date.fromisoformat(day).weekday()]
        text = f"{day} ({week})"
    except ValueError:
        text = day
    time = str(visit.get("time") or "").strip()
    return f"{text} {time}" if time else text


def _row(order: Any, workers: list[str]) -> Optional[dict]:
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    cycle = rs.open_cycle(sd)
    if cycle is None:
        return None
    items = [str(i.get("name") or "").strip() for i in cycle.get("items") or [] if isinstance(i, dict)]
    items = [i for i in items if i]
    visit = dict(cycle.get("visit") or {})
    first = [str(w).strip() for w in ((cycle.get("first_installers") or {}).get("workers") or []) if str(w).strip()]
    chosen = [str(w).strip() for w in visit.get("workers") or [] if str(w).strip()]
    pills = first + [w for w in workers if w not in first]
    pills += [w for w in chosen if w not in pills]
    status = str(cycle.get("status") or "")
    reason = str(cycle.get("decided_reason") or cycle.get("reason") or "")
    time = str(visit.get("time") or "").strip()
    return {
        "order_id": order.id, "customer": str(order.customer_name or ""), "no": int(cycle.get("no") or 0),
        "items_text": " · ".join(items) or "재시공", "status_text": _STATUS_WORDS.get(status, ""),
        "date_text": _md(str(visit.get("date") or "")), "when": _when(visit),
        "workers_text": ", ".join(chosen), "first": first, "chosen": chosen or first, "pills": pills,
        "date": str(visit.get("date") or "")[:10], "time": time,
        "times": TIME_CHOICES + ((time,) if time and time not in TIME_CHOICES else ()),
        "reason": reason if reason in _REASON_WORDS else "unknown",
        "reason_text": _REASON_WORDS.get(reason, "모름"), "note": str(cycle.get("note") or "").strip(),
    }


def build_remake_board(db: Any, worker_names: Iterable[str]) -> Optional[dict]:
    """열린 재시공 건 목록 — 스위치가 꺼졌거나 건이 없으면 None. 날짜 없는 건이 먼저, 그다음 재방문 날짜 순."""
    if not rs.enabled():
        return None
    from models import Order

    orders = (db.query(Order).filter(Order.remake_status.in_(rs.OPEN_STATUSES), Order.not_deleted_filter())
              .order_by(Order.id).limit(100).all())
    workers = [str(w).strip() for w in worker_names if str(w or "").strip()]
    rows = [r for r in (_row(o, workers) for o in orders) if r]
    if not rows:
        return None
    rows.sort(key=lambda r: (bool(r["when"]), r["when"], r["order_id"]))
    return {"rows": rows, "undecided": sum(1 for r in rows if not r["date"])}
