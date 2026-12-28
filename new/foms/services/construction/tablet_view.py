"""태블릿 가로 시공 탭 — 화면 모드 고르기 · 상세(3분할) 왼쪽 목록 (설계서 tablet-production-ui §13.3 · P13-3 · P13-4).

모드 (같은 주소 ``/erp/construction/dashboard``, 태블릿 가로에서만 보이는 표면)
* ``first``  — 첫 화면(날짜 버튼 + 시공자 묶음). ``?date=`` · ``?worker=``.
* ``detail`` — 상세 = 지금 3분할. ``?focus_order=`` (+ ``date`` · ``worker``) — 왼쪽은 그날 · 그 시공자 집.
* ``search`` — ``?q=`` 찾기 결과를 3분할 왼쪽에(지금 검색 그대로).
* ``undated`` — ``?undated=1`` 날짜 미정 집(시공 단계 · 시공일 없음)을 3분할 왼쪽에(D43 a51, 캡 200).
* ``''``     — 태블릿 가로 표면이 아니다(PC · 폰 · 코호트 밖) — 지금 그대로.

판정은 ``erp_mobile_v2 and coarse_pointer and wide_only`` 일 때만 한다. 폰은 화면 긴 변이 992px 보다 짧아
태블릿 가로 CSS 가 절대 안 보이므로 첫 화면 쿼리 둘을 아낀다(``wide_only_surfaces`` = 화면 긴 변 쿠키).
읽기만 한다.
"""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import select

from foms.services.construction.day_absent import absent_pairs
from foms.services.construction.drawing_glance import drawing_glance
from foms.services.construction_dashboard_display import DRAWING_WAIT_LABEL, MEASURE_WAIT_LABEL
from foms.services.construction.tablet_first import (
    DAY_ROWS_CAP,
    REMAKE_KIND,
    fetch_day_orders,
    fetch_undated_orders,
    parse_day,
    production_note,
    scope_conditions,
    time_sort_key,
)
from foms.services.construction.tablet_first_cells import _time_fields
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.remake_state import enabled as remake_enabled
from foms.services.orders.schedule_row_kind import ROW_DAY_ATTR, ROW_IS_AS_ATTR, as_hides_main_flow, is_as_status
from models import OrderScheduleDate

_WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")


def tablet_mode(*, mobile_v2: bool, coarse: bool, wide: bool, focus_order_id: Any, q: str, undated: bool = False) -> str:
    """태블릿 가로 화면 모드(위 머리말)."""
    if not (mobile_v2 and coarse and wide):
        return ""
    if focus_order_id:
        return "detail"
    if (q or "").strip():
        return "search"
    return "undated" if undated else "first"


def day_label(day: str | None) -> str:
    """``11/13(금)``."""
    if not day:
        return ""
    d = datetime.date.fromisoformat(day)
    return f"{d.month}/{d.day}({_WEEKDAYS[d.weekday()]})"


#: 상세 왼쪽 목록 줄에 붙이는 희망일 표식 — 틀(tablet_workmode_body.html)이 이 이름으로 읽는다.
ROW_IS_WISH_ATTR = "cons_row_is_wish"
ROW_WISH_TIME_ATTR = "cons_row_wish_time"


def resolve_focus_day(db: Any, order_id: int, today: datetime.date | None = None, *, is_as: bool = False,
                      as_status: bool = False) -> str | None:
    """옛 딥링크(날짜 없음)의 날짜 — 오늘 이후 가장 가까운 날, 없으면 가장 최근 날(쿼리 1).

    첫 화면 짝 규칙과 같은 종류를 먼저 본다: AS 줄로만 드는 집(``is_as`` — AS 상태 · 본 흐름 닫힘) = AS 방문일,
    그 밖(본 흐름이 열린 AS 집 포함) = 시공일. 그 종류가 없을 때만 다른 종류.
    (AS 집을 시공일로 열면 그날 첫 화면에 그 집이 없어 왼쪽 목록과 수가 어긋났다 — 스테이징 11-12.)
    본 흐름이 열린 AS 집(``as_status`` 참 · ``is_as`` 거짓)은 시공일이 모두 지났고 AS 방문일이 오늘 이후면 그 AS 방문일로 연다
    (지난 시공일보다 다가올 방문이 볼 날이다).
    """
    rows = db.execute(
        select(OrderScheduleDate.kind, OrderScheduleDate.date).where(
            OrderScheduleDate.order_id == order_id, OrderScheduleDate.kind.in_(("construction", "as_visit")))
    ).all()
    want = "as_visit" if is_as else "construction"
    days = sorted({str(d) for k, d in rows if k == want and parse_day(d)}) or sorted({str(d) for _k, d in rows if parse_day(d)})
    if not days:
        return None
    base = (today or get_today_kst()).isoformat()
    upcoming = [d for d in days if d >= base]
    if not upcoming and as_status and not is_as:
        visits = sorted({str(d) for k, d in rows if k == "as_visit" and parse_day(d) and str(d) >= base})
        if visits:
            return visits[0]
    return upcoming[0] if upcoming else days[-1]


def day_row_kinds(db: Any, order_id: int, day: str) -> tuple[bool, bool] | None:
    """그날 그 집 줄 종류 ``(시공 줄, AS 방문 줄)`` — 첫 화면 짝 규칙(``_day_pairs``)과 같은 기준(쿼리 1).

    상세가 주문 상태(``as_hides_main_flow``)만 보고 줄 종류를 정하면, 본 흐름이 열린 AS 접수 집(#2208)의
    AS 방문 날 상세가 시공 줄로 만들어져 단계가 비고 빈 화면이 떴다(2026-12-21). 그날 줄이 없으면 None.
    """
    if not day:
        return None
    kinds = {str(k) for (k,) in db.execute(select(OrderScheduleDate.kind).where(
        OrderScheduleDate.order_id == order_id, OrderScheduleDate.date == day)).all()}
    cons_kinds = {"construction", REMAKE_KIND} if remake_enabled() else {"construction"}
    has_cons, has_as = bool(kinds & cons_kinds), "as_visit" in kinds
    return (has_cons, has_as) if (has_cons or has_as) else None


def build_detail(db: Any, *, focus: Any, user: Any, mine_only: bool, partner_org: str,
                 date_arg: Any, worker_arg: Any, today: datetime.date | None = None) -> dict:
    """상세 왼쪽 목록 = 고른 날 · 고른 시공자 집(쿼리 B 그날 하나). 누른 집은 늘 든다(맨 앞에 끼움).

    Args:
        focus: 라우트가 이미 찾고 범위(mine)를 본 주문 1건.
        date_arg: ``?date=``(없으면 그 주문 시공일로 잡는다). worker_arg: ``?worker=``(없으면 전체).

    Returns:
        {'orders': 주문 목록(시간 순), 'date', 'date_label', 'worker', 'focus_id'}.
    """
    day = parse_day(date_arg) or resolve_focus_day(db, focus.id, today, is_as=as_hides_main_flow(focus),
                                                   as_status=is_as_status(focus))
    worker = str(worker_arg or "").strip()
    orders: list[Any] = []
    if day:
        conds = scope_conditions(user=user, mine_only=mine_only, partner_org=partner_org, worker=worker)
        # 그날 줄 종류를 주문에 붙여 넘긴다 — 카드 단계 글(build_construction_row_dtos) · 단추가 첫 화면 줄과 같은 판정을 쓴다
        # (AS 방문일로 든 줄 = 'AS 방문 집이에요', 시공일로 든 줄 = 본 흐름 글 + 단추). 하루만 읽으므로 한 주문에 값은 하나다.
        rows = sorted(fetch_day_orders(db, conds, [day]),
                      key=lambda r: (r.schedule_row_is_as, time_sort_key(r.order, wish=r.is_wish), r.order.id))  # 시공 줄 먼저 · AS 방문 줄 뒤(첫 화면 묶음과 같은 순서, D44)
        drop = absent_pairs(rows, user=user, mine_only=mine_only, worker=worker)  # 그날 안 가는 집(이틀 시공)
        rows = [r for r in rows if (r.order.id, r.day) not in drop]
        for row in rows:
            setattr(row.order, ROW_IS_AS_ATTR, row.schedule_row_is_as)
            setattr(row.order, ROW_DAY_ATTR, row.day)
            # 협력사 희망일로 든 줄 — 왼쪽 목록이 첫 화면처럼 희망 시간 + '협력사 희망' 표시를 그린다(12-17)
            setattr(row.order, ROW_IS_WISH_ATTR, row.is_wish)
            setattr(row.order, ROW_WISH_TIME_ATTR, _time_fields(row.order.structured_data or {}, True)[0] if row.is_wish else "")
        orders = [row.order for row in rows]
    if all(o.id != focus.id for o in orders):
        orders = [focus] + orders
    return {"orders": orders, "date": day, "date_label": day_label(day), "worker": worker, "focus_id": focus.id}


def mark_wish_rows(rows: list[dict], orders: list[Any]) -> None:
    """상세 왼쪽 목록 틀은 줄 사전(build_construction_row_dtos)을 받는다 — 주문에 단 희망일 표식을 줄 사전으로 옮긴다."""
    by_id = {o.id: o for o in orders if getattr(o, ROW_IS_WISH_ATTR, False)}
    for row in rows:
        order = by_id.get(row.get("id"))
        if order is not None:
            row[ROW_IS_WISH_ATTR] = True
            row[ROW_WISH_TIME_ATTR] = getattr(order, ROW_WISH_TIME_ATTR, "")


def build_undated(db: Any, *, user: Any, mine_only: bool, partner_org: str, date_arg: Any, worker_arg: Any) -> dict:
    """``?undated=1`` 상세 왼쪽 = 날짜 미정 집(D43 a51) — 첫 화면과 같은 범위 · 사람 칸, 캡 200(넘치면 ``more``).

    Returns:
        {'orders', 'count'(보이는 수), 'more'(캡 넘음), 'date', 'worker', 'focus_id'(첫 집)}.
    """
    worker = str(worker_arg or "").strip()
    conds = scope_conditions(user=user, mine_only=mine_only, partner_org=partner_org, worker=worker)
    rows = fetch_undated_orders(db, conds)
    more = len(rows) > DAY_ROWS_CAP
    rows = rows[:DAY_ROWS_CAP]
    return {"orders": rows, "count": len(rows), "more": more, "date": parse_day(date_arg) or "",
            "worker": worker, "focus_id": rows[0].id if rows else None}


def annotate_rows(rows: list[dict]) -> None:
    """3분할 줄 DTO 에 상세 가운데 안내 한 줄을 단다(D43 — 같은 말 한 번): 생산중 · AS 방문 · 도면 대기 집만.

    ``drawing_glance`` = 가운데 도면 아래 한 줄(첫 화면 도면 칸과 같은 글 — 최종 도면 N장 · 날짜 / 도면 바뀜 · 날짜).
    """
    for row in rows:
        sd = row.get("structured_data") or {}
        row["drawing_glance"] = drawing_glance(sd)
        if row.get("stage") == "생산중":
            row["tablet_note"] = production_note(sd)
        elif row.get("stage") == "AS 방문":
            row["tablet_note"] = "AS 방문 집이에요"
        elif row.get("stage") == MEASURE_WAIT_LABEL:
            row["tablet_note"] = "아직 실측 전이에요"
        elif row.get("stage") == DRAWING_WAIT_LABEL:
            row["tablet_note"] = "아직 도면이 공장에 안 넘어왔어요"
