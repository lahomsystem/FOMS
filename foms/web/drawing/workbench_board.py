"""도면 작업실 PC 첫 화면 새 판(가로 모니터 날짜 판 B4)의 줄 값 · 머리 값 — 스위치 ``drawing_board_b4``.

라우트가 이미 만든 큐 줄(25건으로 자르기 전 전체)과 이미 읽은 주문만 쓴다(추가 쿼리 0). 화면 약속:

- ``board_b4.rows_json`` — 줄 하나 ``{id, c, sales, dr, st, as, day, dl, late, r, f, u, chg, pend, mine, url}``.
- ``board_b4.meta_json`` — ``{today, weekdays, off_days, production_count, production_url, list_url, me, role, can_assign}``.

단계 ``st`` = 목록 칸 네 가지(대기중 · 작업중 · 수정 요청됨 · 확정 대기) + 생산 넘김 배지(최종 도면 기다림 · 생산 넘김 준비됨).
도면 마감 ``dl`` = 가장 이른 시공일(AS 도면은 AS 방문일) 앞 영업일 둘째 날(``drawing_arrival.drawing_deadline``),
``late`` = 오늘이 마감 뒤. 고객명 이스케이프는 화면 몫이다(여기서는 글을 그대로 싣는다).
"""
from __future__ import annotations

import datetime
import json
from typing import Any, Iterable, Mapping

from foms.services.datetime_kst import get_today_kst
from foms.services.common.business_calendar import is_business_day
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.feature_flags import (
    is_drawing_board_b4_enabled,
    wants_desktop_queue_surfaces,
    wants_wide_viewport_surfaces,
)
from foms.services.orders.as_schedule_link import read_as_visit_date
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.production.drawing_arrival import drawing_deadline, parse_day

#: 목록 칸 네 가지 — ``workbench._workbench_bucket`` · AS 차수 상태와 같은 값.
BOARD_BUCKETS = frozenset({"WAITING", "IN_PROGRESS", "RETURNED", "TRANSFERRED"})
#: 생산 넘김 배지(``workbench_handover_badge``) → 단계.
_HANDOVER_STATES = {"waiting": "FINAL_WAIT", "ready": "READY"}
#: 쉬는 날을 알려 줄 범위(이번 주 월요일부터 오늘 뒤 이 날수까지).
OFF_DAYS_AHEAD = 21
#: 옛 목록으로 가는 주소 인자 — ``?list=1``.
LIST_ARG = "list"
#: 이 인자 가운데 하나라도 값이 있으면 옛 목록(칸 · 검색 · 쪽 · 필터를 고른 요청). ``view``(셸 조각) · ``mine`` 은 첫 화면 그대로.
_LIST_SHAPING_ARGS = (
    LIST_ARG, "status", "q", "search", "page", "sort", "focus_order", "unread", "due_today", "overdue",
    "dday3", "pending", "include_confirmed", "assignee",
)

ROLE_ADMIN = "ADMIN"
ROLE_DRAWING = "DRAWING"
ROLE_SALES = "SALES"
ROLE_OTHER = "OTHER"


def wants_board_b4(req: Any) -> bool:
    """이 요청이 PC 첫 화면인가 — 목록을 고르는 인자가 없고, 폰 · 태블릿 가로 화면이 아니다(쿠키만 읽음)."""
    args = getattr(req, "args", None) or {}
    if any(str(args.get(name) or "").strip() for name in _LIST_SHAPING_ARGS):
        return False
    return wants_desktop_queue_surfaces(req) and wants_wide_viewport_surfaces(req)


def viewer_role(user: Any) -> str:
    """보는 사람 갈래 — 관리자 · 도면팀 · 영업(실측팀 포함) · 기타."""
    if not user:
        return ROLE_OTHER
    if getattr(user, "role", None) == "ADMIN":
        return ROLE_ADMIN
    team = normalize_team(getattr(user, "team", None))
    if team == "DRAWING":
        return ROLE_DRAWING
    if team == "SALES":
        return ROLE_SALES
    return ROLE_OTHER


def board_state(row: Mapping[str, Any]) -> str | None:
    """줄의 단계 — 여섯 가운데 하나. 새 판에 안 올리는 줄(누적 완료 등)은 None."""
    bucket = str(row.get("bucket") or "")
    if row.get("as_round_no"):
        return bucket if bucket in BOARD_BUCKETS else None
    handover = _HANDOVER_STATES.get(str(row.get("handover_badge") or ""))
    if handover:
        return handover
    return bucket if bucket in BOARD_BUCKETS else None


def earliest_day(row: Mapping[str, Any], sd: Mapping[str, Any]) -> datetime.date | None:
    """가장 이른 시공일(여러 날이면 가장 이른 날). AS 도면 줄은 AS 방문일."""
    if row.get("as_round_no"):
        return parse_day(read_as_visit_date(dict(sd)))
    days = [parse_day(part) for part in str(row.get("construction_date") or "").split(",")]
    days = [day for day in days if day is not None]
    return min(days) if days else None


def _is_mine(order: Any, user: Any, role: str) -> bool:
    """'내 일' — 영업은 주문 담당이 나, 도면팀 · 관리자 · 기타는 도면 담당이 나."""
    if not user or order is None:
        return False
    if role == ROLE_SALES:
        return is_order_related_to_user(order, user, scope="sales")
    return getattr(user, "id", None) in get_assignee_ids(order, "DRAWING_DOMAIN")


def _named(value: Any, *blanks: str) -> str:
    """빈 칸 표시('-' · '미지정')를 빈 글로."""
    text = str(value or "").strip()
    return "" if text in blanks else text


def board_row(row: Mapping[str, Any], order: Any, *, user: Any, role: str, today: datetime.date,
              detail_url: str) -> dict[str, Any] | None:
    """큐 줄 하나 → 새 판 줄 하나. 새 판에 안 올리는 줄이면 None."""
    st = board_state(row)
    if st is None:
        return None
    sd = getattr(order, "structured_data", None)
    sd = sd if isinstance(sd, Mapping) else {}
    day = earliest_day(row, sd)
    deadline = drawing_deadline(day) if day else None
    return {
        "id": int(row["id"]),
        "c": str(row.get("customer_name") or ""),
        "sales": _named(row.get("manager_name"), "-"),
        "dr": _named(row.get("assignee_text"), "-", "미지정"),
        "st": st,
        "as": int(row.get("as_round_no") or 0),
        "day": day.isoformat() if day else "",
        "dl": deadline.isoformat() if deadline else "",
        "late": bool(deadline and today > deadline),
        "r": str(row.get("round_text") or ""),
        "f": int(row.get("file_count") or 0),
        "u": int(row.get("unread_count") or 0),
        "chg": bool(row.get("order_change_pending")),
        "pend": int(row.get("pending_count") or 0),
        "mine": _is_mine(order, user, role),
        "url": detail_url,
    }


def week_days(today: datetime.date) -> list[datetime.date]:
    """이번 주 월~금 · 다음 주 월~금 열 날(일요일은 그 주 월요일부터)."""
    monday = today - datetime.timedelta(days=today.weekday())
    return [monday + datetime.timedelta(days=w * 7 + i) for w in (0, 1) for i in range(5)]


def off_days(today: datetime.date) -> list[datetime.date]:
    """이번 주 월요일부터 오늘 뒤 :data:`OFF_DAYS_AHEAD` 일까지의 쉬는 날(토 · 일 · 공휴일)."""
    monday = today - datetime.timedelta(days=today.weekday())
    span = (today - monday).days + OFF_DAYS_AHEAD
    days = (monday + datetime.timedelta(days=i) for i in range(span + 1))
    return [day for day in days if not is_business_day(day)]


def build_board_b4(
    rows: Iterable[Mapping[str, Any]],
    orders: Iterable[Any],
    *,
    user: Any,
    today: datetime.date,
    production_count: int,
    urls: Mapping[str, str],
) -> dict[str, str]:
    """새 판 맥락 값 ``{'rows_json', 'meta_json'}`` — 순수 함수(쿼리 0).

    Args:
        rows: 라우트가 만든 큐 줄 전부(25건으로 자르기 전). 기본 큐 밖 줄(``in_queue`` 거짓)은 뺀다.
        orders: 같은 요청에서 읽은 주문들(``id`` 로 줄과 맞춘다).
        user: 보는 사람.
        today: KST 오늘.
        production_count: '생산 중' 칸 숫자.
        urls: ``detail``(주문 번호 자리 ``{id}``) · ``production`` · ``list`` 주소.
    """
    role = viewer_role(user)
    by_id = {int(o.id): o for o in orders}
    detail = urls["detail"]
    out: list[dict[str, Any]] = []
    for row in rows:
        if row.get("in_queue") is False:
            continue
        order = by_id.get(int(row["id"]))
        item = board_row(row, order, user=user, role=role, today=today,
                         detail_url=detail.replace("{id}", str(int(row["id"]))))
        if item is not None:
            out.append(item)
    meta = {
        "today": today.isoformat(),
        "weekdays": [day.isoformat() for day in week_days(today)],
        "off_days": [day.isoformat() for day in off_days(today)],
        "production_count": int(production_count or 0),
        "production_url": urls["production"],
        "list_url": urls["list"],
        "me": str(getattr(user, "name", "") or "") if user else "",
        "role": role,
        "can_assign": role in (ROLE_ADMIN, ROLE_DRAWING),
    }
    dumps = {"ensure_ascii": False, "separators": (",", ":")}
    return {"rows_json": json.dumps(out, **dumps), "meta_json": json.dumps(meta, **dumps)}


def board_b4_for_request(
    req: Any,
    user: Any,
    rows: list[Mapping[str, Any]],
    orders: list[Any],
    *,
    production_count: int,
) -> dict[str, str] | None:
    """스위치가 켜진 사람의 PC 첫 화면이면 새 판 값, 아니면 None(지금 화면 그대로)."""
    if not is_drawing_board_b4_enabled(getattr(user, "id", None) if user else None):
        return None
    if not wants_board_b4(req):
        return None
    from flask import url_for

    endpoint = "erp_drawing_workbench.erp_drawing_workbench_dashboard"
    marker = 987654321
    urls = {
        "detail": url_for("erp_drawing_workbench.erp_drawing_workbench_detail", order_id=marker).replace(
            str(marker), "{id}"),
        "production": url_for(endpoint, status="PRODUCTION"),
        "list": url_for(endpoint, **{LIST_ARG: 1}),
    }
    return build_board_b4(rows, orders, user=user, today=get_today_kst(),
                          production_count=production_count, urls=urls)


__all__ = [
    "BOARD_BUCKETS",
    "LIST_ARG",
    "board_b4_for_request",
    "board_row",
    "board_state",
    "build_board_b4",
    "earliest_day",
    "off_days",
    "viewer_role",
    "wants_board_b4",
    "week_days",
]
