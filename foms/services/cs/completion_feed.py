"""완료 탭(/erp/completion) 목록에 붙는 값 — 보는 사람별 화면 · 최근 30일 · 이번 주 집계.

시안(2026-12-14 완료 탭 시안 v2): 시공팀은 ① 자기 집만, 영업은 ④ 자기 고객만, 관리자는 ⑤ 전체와
시공 기사 · 영업 담당 고르기, PC 는 모두 ③. 목록 API(``GET /api/orders/completion``)가 이 모듈로
화면 갈래와 칸을 정한다. DB 를 읽는 함수는 ``db`` 를 받고, 나머지는 자료만 읽는 순수 함수다.
"""
from __future__ import annotations

import datetime
from typing import Any, Iterable

from sqlalchemy import false, or_

from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.construction.as_board import as_worker_names
from foms.services.datetime_kst import format_datetime_kst
from foms.services.erp_display import _ensure_dict
from foms.services.orders.as_schedule_link import read_as_visit_date
from foms.services.orders import remake_state as rs
from foms.services.orders.item_construction_done import is_partial_open, remaining_summary
from foms.services.shipment.main_installers import has_main, installer_products, main_applies, main_names
from models import Order, OrderConstructionAttempt

# 화면 갈래 — 시공팀 ①, 영업 ④, 그 밖(관리자 · CS 등) ⑤. PC 는 갈래와 상관없이 ③ 꼴로 그린다.
VIEW_FIELD = "field"
VIEW_SALES = "sales"
VIEW_BOSS = "boss"
_SALES_TEAMS = frozenset({"SALES", "MEASURE"})

# 끝난 것 목록 기본 기간(시안 ① 135-152 "최근 30일"). 더 지난 것은 ``older=1`` 로 따로 받는다.
RECENT_DAYS = 30
# 이번 주 집계 — 끝남 · AS · 남음 갈래(시안 ① 44-65, ⑤ 고리).
DONE_STATUSES = frozenset({"CS", "COMPLETED", "AS_COMPLETED"})
AS_OPEN_STATUSES = frozenset({"AS_RECEIVED"})
# 재시공 칸 상태 말 — 기사님 폰 카드(construction/partials/mobile_site_card.html)와 같은 말.
REMAKE_STATUS_WORDS = {
    rs.RECEIVED: "접수",
    rs.DRAWING_FIX: "도면 고치는 중",
    rs.TO_FACTORY: "제작 대기",
    rs.MAKING: "제작 중",
    rs.MADE: "제작 완료",
}
_WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")


def completion_view_for(user: Any) -> str:
    """보는 사람의 화면 갈래를 정한다(관리자는 팀과 상관없이 ⑤)."""
    if not user:
        return VIEW_BOSS
    if (getattr(user, "role", None) or "").strip().upper() == "ADMIN":
        return VIEW_BOSS
    team = (getattr(user, "team", None) or "").strip().upper()
    if team == "CONSTRUCTION":
        return VIEW_FIELD
    if team in _SALES_TEAMS:
        return VIEW_SALES
    return VIEW_SALES if is_list_freelancer(user) else VIEW_BOSS


def view_forces_mine(view: str) -> bool:
    """시공팀 · 영업은 늘 자기 것만 본다(요청 값으로 풀 수 없다)."""
    return view in (VIEW_FIELD, VIEW_SALES)


def recent_cutoff_iso(today: datetime.date) -> str:
    """최근 30일의 첫날(YYYY-MM-DD) — ``erp_construction_date`` 와 글자 비교한다."""
    return (today - datetime.timedelta(days=RECENT_DAYS)).isoformat()


def apply_period(query: Any, *, older: bool, today: datetime.date) -> Any:
    """최근 30일(기본) 또는 그보다 지난 것(``older``)으로 거른다.

    기준은 시공일(``erp_construction_date``, 색인)이다. 가야 할 AS(``AS_RECEIVED``)와 열린 재시공은
    시공일과 상관없이 늘 최근 쪽에 보인다 — 지난달 시공한 집 AS · 재시공이 목록에서 빠지면 안 된다.
    """
    cutoff = recent_cutoff_iso(today)
    as_open = Order.status.in_(tuple(AS_OPEN_STATUSES))
    remake_open = remake_open_clause()
    if older:
        return query.filter(
            ~as_open,
            ~remake_open,
            or_(Order.erp_construction_date.is_(None), Order.erp_construction_date < cutoff),
        )
    return query.filter(or_(as_open, remake_open, Order.erp_construction_date >= cutoff))


def remake_open_clause() -> Any:
    """재시공이 열린 주문 조건 — 평면 칸(``remake_status``, 부분 색인)은 열린 값일 때만 채워진다.

    재시공 스위치가 꺼져 있으면 아무 주문도 고르지 않는다(완료 탭에 재시공 칸을 싣지 않는다).
    """
    if not rs.enabled():
        return false()
    return Order.remake_status.isnot(None)


def remake_view(sd: Any, today: datetime.date) -> dict | None:
    """완료 탭 재시공 칸 — 열린 재시공이 없거나 스위치가 꺼졌으면 None."""
    card = rs.card_view(sd)
    if not card:
        return None
    status = card.get("status") or ""
    visit = card.get("visit_date") or ""
    items = [str(name).strip() for name in (card.get("items") or []) if str(name or "").strip()]
    return {
        "status": status,
        "label": REMAKE_STATUS_WORDS.get(status, "접수"),
        "items_text": " · ".join(items),
        "visit_date": visit,
        "visit_label": day_label(visit, today) if visit else "",
    }


def week_range(today: datetime.date) -> tuple[datetime.date, datetime.date]:
    """이번 주 월요일 ~ 일요일."""
    monday = today - datetime.timedelta(days=today.weekday())
    return monday, monday + datetime.timedelta(days=6)


def day_label(iso: str | None, today: datetime.date) -> str:
    """카드 날짜 — 오늘이면 "오늘", 아니면 "12-15(월)"."""
    try:
        day = datetime.date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return ""
    if day == today:
        return "오늘"
    return f"{day:%m-%d}({_WEEKDAYS[day.weekday()]})"


def latest_attempts(db: Any, order_ids: Iterable[int]) -> dict[int, dict[str, str]]:
    """주문마다 가장 늦게 끝난 시공 기록의 완료 시각(KST) · 기사님 메모를 한 번에 읽는다."""
    ids = [int(i) for i in order_ids]
    if not ids:
        return {}
    rows = (
        db.query(
            OrderConstructionAttempt.order_id,
            OrderConstructionAttempt.completed_at,
            OrderConstructionAttempt.completion_note,
        )
        .filter(
            OrderConstructionAttempt.order_id.in_(ids),
            OrderConstructionAttempt.completed_at.isnot(None),
        )
        .order_by(OrderConstructionAttempt.order_id, OrderConstructionAttempt.completed_at.asc())
        .all()
    )
    found: dict[int, dict[str, str]] = {}
    for order_id, completed_at, note in rows:  # 시각 오름차순 — 마지막 줄이 남는다
        found[order_id] = {
            "completed_at": format_datetime_kst(completed_at, "%Y-%m-%d %H:%M") or "",
            "completion_note": (note or "").strip(),
        }
    return found


def worker_names(sd: dict) -> list[str]:
    """완료 탭 줄의 시공 기사 이름 목록 — 본 시공자 칸(``shipment.main_installers``)이 있으면 그것, 없으면 시공자 칸.

    AS 접수가 시공자 칸을 비워도 완료 탭은 본 시공 결과를 보는 곳이라 본 시공자를 보인다.
    시공자 칸은 목록 · 쉼표 글 둘 다 받는다.
    """
    if has_main(sd):
        return main_names(sd)
    raw = (sd.get("shipment") or {}).get("construction_workers")
    values = raw if isinstance(raw, list) else str(raw or "").replace("\n", ",").split(",")
    names: list[str] = []
    for item in values:
        if isinstance(item, dict):
            item = item.get("name") or item.get("text") or item.get("value") or ""
        name = str(item or "").strip()
        if name and name not in names:
            names.append(name)
    return names


def main_done(sd: Any, construction_iso: Any) -> bool:
    """본 시공을 끝낸 뒤 AS 가 걸린 집인가 — 기사 완료 기록 없이 완료된 집도 본 시공일 줄을 그리게 한다.

    AS 접수가 적어 둔 본 시공자 칸이 그 시공일에 맞고 단계가 COMPLETED 일 때만 참(AS 만 따로 접수된 집은 칸이 없다).
    """
    sd = _ensure_dict(sd)
    stage = _ensure_dict(sd.get("workflow")).get("stage")
    return bool(construction_iso) and stage == "COMPLETED" and main_applies(sd, construction_iso)


def row_extras(order: Order, sd: Any, attempt: dict[str, str] | None, today: datetime.date) -> dict:
    """목록 한 줄에 더하는 칸(주소 · 전화 · 기사 · 완료 시각 · AS 날짜 · 못 끝낸 것 · 재시공)."""
    sd = _ensure_dict(sd)
    site = sd.get("site") or {}
    address = site.get("address_full") or site.get("address") or getattr(order, "address", None) or ""
    workers = worker_names(sd)
    attempt = attempt or {}
    construction_iso = getattr(order, "erp_construction_date", None) or ""
    as_visit = read_as_visit_date(sd) or ""
    return {
        "address": str(address).strip(),
        "phone": (getattr(order, "phone", None) or "").strip(),
        "workers": workers,
        "worker_count": len(workers),
        "worker_items": installer_products(sd),
        "as_workers": as_worker_names(sd),  # AS 에 나가는 기사(지금 시공자 칸) — AS 줄에만 쓴다
        "completed_at": attempt.get("completed_at", ""),
        "main_done": main_done(sd, construction_iso),
        "completion_note": attempt.get("completion_note", ""),
        # 한 번에 끝낸 집은 제품마다 '시공 끝' 표시가 없다. 나눠 시공하다 남은 집만 적는다.
        "remaining_summary": remaining_summary(sd) if is_partial_open(sd) else "",
        "construction_iso": construction_iso,
        "construction_label": day_label(construction_iso, today),
        "as_received_date": getattr(order, "as_received_date", None) or "",
        "as_completed_date": getattr(order, "as_completed_date", None) or "",
        "as_visit_date": as_visit,
        "as_visit_label": day_label(as_visit, today) if as_visit else "",
        "this_week": _in_week(construction_iso, today),
        "remake": remake_view(sd, today),
    }


def _in_week(iso: str, today: datetime.date) -> bool:
    monday, sunday = week_range(today)
    return monday.isoformat() <= (iso or "")[:10] <= sunday.isoformat() if iso else False


def week_summary(scoped_query: Any, today: datetime.date, *, worker: str = "", manager: str = "") -> dict[str, Any]:
    """이번 주 시공 집 수를 끝남 · AS · 남음으로 센다(``scoped_query`` = 사람 범위만 건 Order 조회).

    관리자가 시공 기사 · 영업 담당을 고르면 그 사람 집만 센다(목록 고르기와 같은 규칙).
    """
    monday, sunday = week_range(today)
    rows = (
        scoped_query.filter(
            Order.erp_construction_date >= monday.isoformat(),
            Order.erp_construction_date <= sunday.isoformat(),
        )
        .with_entities(Order.status, Order.manager_name, Order.structured_data["shipment"])
        .all()
    )
    statuses = [
        status for status, manager_name, shipment in rows
        if (not worker or worker in worker_names({"shipment": _ensure_dict(shipment)}))
        and (not manager or (manager_name or "") == manager)
    ]
    done = sum(1 for status in statuses if status in DONE_STATUSES)
    as_open = sum(1 for status in statuses if status in AS_OPEN_STATUSES)
    total = len(statuses)
    return {
        "total": total,
        "done": done,
        "as": as_open,
        "left": max(total - done - as_open, 0),
        "label": f"{monday.month}월 {monday.day}일({_WEEKDAYS[0]}) ~ {sunday.day}일({_WEEKDAYS[6]})",
    }


def filter_by_people(rows: list[dict], *, worker: str = "", manager: str = "") -> list[dict]:
    """관리자 고르기(시공 기사 · 영업 담당) — 이름이 같은 줄만 남긴다."""
    worker = (worker or "").strip()
    manager = (manager or "").strip()
    if worker:
        rows = [r for r in rows if worker in (r.get("workers") or [])]
    if manager:
        rows = [r for r in rows if (r.get("manager_name") or "") == manager]
    return rows


def people_options(rows: list[dict]) -> dict[str, list[str]]:
    """고르기 상자에 넣을 시공 기사 · 영업 담당 이름(가나다순)."""
    workers = sorted({w for r in rows for w in (r.get("workers") or [])})
    managers = sorted({r.get("manager_name") for r in rows if r.get("manager_name") not in (None, "", "-")})
    return {"workers": workers, "managers": managers}


__all__ = [
    "AS_OPEN_STATUSES",
    "DONE_STATUSES",
    "RECENT_DAYS",
    "REMAKE_STATUS_WORDS",
    "VIEW_BOSS",
    "VIEW_FIELD",
    "VIEW_SALES",
    "apply_period",
    "completion_view_for",
    "day_label",
    "filter_by_people",
    "latest_attempts",
    "main_done",
    "people_options",
    "recent_cutoff_iso",
    "remake_open_clause",
    "remake_view",
    "row_extras",
    "view_forces_mine",
    "week_range",
    "week_summary",
    "worker_names",
]
