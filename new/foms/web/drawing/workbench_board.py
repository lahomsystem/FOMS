"""도면 작업실 PC 첫 화면 새 판(가로 모니터 날짜 판 B4)의 줄 값 · 머리 값 — 스위치 ``drawing_board_b4``.

라우트가 이미 만든 큐 줄(25건으로 자르기 전 전체)과 이미 읽은 주문에, '생산 넘어감' 칸 줄을 SQL 한 번으로 더한다
(:func:`fetch_board_production_rows` — '생산 중' 칸 숫자와 같은 모집단 술어 + 출고일 창 후보). 화면 약속:

- ``board_b4.rows_json`` — 줄 하나 ``{id, c, sales, dr, st, as, day, sk, bd, dl, late, r, f, u, chg, pend, mine, url}``.
  '생산 넘어감' 줄은 ``st='PRODUCTION'`` · ``mine=False`` 에 생산으로 넘긴 날 ``ho``('YYYY-MM-DD', 모르면 빈 글)가 더 붙는다.
- ``board_b4.meta_json`` — ``{today, weekdays, off_days, production_count, production_url, list_url, me, role, can_assign}``.

단계 ``st`` = 목록 칸 네 가지(대기중 · 작업중 · 수정 요청됨 · 확정 대기) + 생산 넘김 배지(최종 도면 기다림 · 생산 넘김 준비됨)
+ 생산 넘어감. 생산 넘김 준비됨은 화면에서 최종 도면 기다림 칸 맨 위에 '넘길 준비 됨' 표시로 선다.

주문을 놓는 날 ``day`` = 생산 탭과 같은 출고 판정일(사장님 2026-12-16 "생산 탭 날짜에 맞추기" —
``production.ship_dates.ship_fields`` 의 ``ship_due``: 지방 주문은 상차 예정일, 시공일 없는 협력사 주문은 희망일, 시공일이
여럿이면 내일 이후 가장 가까운 날). AS 도면 줄은 AS 방문일. 출고일이 없으면 빈 글(시공일 미정 칸).
``sk`` = 그 날의 종류('상차' · '희망일', 시공일이면 빈 글), ``bd`` = 진짜 시공일('YYYY-MM-DD', 없거나 AS 줄이면 빈 글) —
카드에 '상차 12/17 · 시공 12/23' 처럼 두 날을 함께 적는다.
도면 마감 ``dl`` = ``day`` 앞 영업일 둘째 날(``drawing_arrival.drawing_deadline`` — 생산 탭 마감과 같은 함수),
``late`` = 오늘이 마감 뒤. 고객명 이스케이프는 화면 몫이다(여기서는 글을 그대로 싣는다).
"""
from __future__ import annotations

import datetime
import json
from types import SimpleNamespace
from typing import Any, Iterable, Mapping

from foms.services.common.business_calendar import is_business_day
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.drawing import tablet_pc_same
from foms.services.drawing_workbench_read_model import (
    PRODUCTION_TAB_STAGE_CODES,
    fetch_board_production_rows,
)
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.feature_flags import (
    is_drawing_board_b4_enabled,
    wants_desktop_queue_surfaces,
    wants_wide_viewport_surfaces,
)
from foms.services.notifications.remake_notice import _customer
from foms.services.orders import remake_state
from foms.services.orders.as_schedule_link import read_as_visit_date
from foms.services.orders.drawing_fix_transfer import can_fix_production_drawing, can_upload_final_drawing
from foms.services.orders.erp_policy_permissions import get_assignee_ids
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.order_mutation_policy import normalize_team
from foms.services.production.drawing_arrival import drawing_deadline, parse_day
from foms.services.production.ship_dates import SHIP_LOAD, SHIP_WISH, ship_fields

#: 목록 칸 네 가지 — ``workbench._workbench_bucket`` · AS 차수 상태와 같은 값.
BOARD_BUCKETS = frozenset({"WAITING", "IN_PROGRESS", "RETURNED", "TRANSFERRED"})
#: 생산 넘김 배지(``workbench_handover_badge``) → 단계.
_HANDOVER_STATES = {"waiting": "FINAL_WAIT", "ready": "READY"}
#: 쉬는 날을 알려 줄 범위(이번 주 월요일부터 오늘 뒤 이 날수까지).
OFF_DAYS_AHEAD = 21
#: '생산 넘어감' 칸 출고일 창 — 오늘 앞 이 날수(이번 주 지난 날 칸)부터 오늘 뒤 이 날수('다음 주 뒤' 칸에 넉넉한 상한)까지.
PRODUCTION_DAYS_BEHIND = 7
PRODUCTION_DAYS_AHEAD = 60
#: '생산 넘어감' 줄의 단계 값.
ST_PRODUCTION = "PRODUCTION"
#: 옛 목록으로 가는 주소 인자 — ``?list=1``.
LIST_ARG = "list"
#: 이 인자 가운데 하나라도 값이 있으면 옛 목록(칸 · 검색 · 쪽 · 필터를 고른 요청). ``view``(셸 조각) · ``mine`` 은 첫 화면 그대로.
#: ``?list=1`` 만으로는 옛 목록을 열지 않는다(12-20 사장님 "legacy 리스트는 없애" — [목록으로 보기] 단추도 뺐다).
_LIST_SHAPING_ARGS = (
    "status", "q", "search", "page", "sort", "focus_order", "unread", "due_today", "overdue",
    "dday3", "pending", "include_confirmed", "assignee",
)

ROLE_ADMIN = "ADMIN"
ROLE_DRAWING = "DRAWING"
ROLE_SALES = "SALES"
ROLE_OTHER = "OTHER"


def wants_board_b4(req: Any, user: Any = None) -> bool:
    """이 요청이 PC 첫 화면인가 — 목록을 고르는 인자가 없고, 폰 · 태블릿 가로 화면이 아니다(쿠키만 읽음).

    도면 작업실 PC 화면 대상(도면팀 · 관리자, ``tablet_pc_same``)은 태블릿 가로에서도 PC 날짜 판을 본다
    (12-20 사장님 "테블릿도 이 화면을 띄우라고 > 테블릿에 UI 최적화 해서"). 폰 폭(좁은 창)은 그대로 뺀다.
    """
    args = getattr(req, "args", None) or {}
    if any(str(args.get(name) or "").strip() for name in _LIST_SHAPING_ARGS):
        return False
    if not wants_wide_viewport_surfaces(req):
        return False
    return wants_desktop_queue_surfaces(req) or tablet_pc_same.applies(user)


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


def ship_day_fields(order: Any, today: datetime.date) -> dict[str, str]:
    """주문을 놓는 날 ``day`` · 그 날 종류 ``sk`` · 진짜 시공일 ``bd`` — 생산 탭 출고일 규칙(:func:`ship_fields`, 쿼리 0)."""
    ship = ship_fields(order, today)
    due, build = ship["ship_due"], ship["build_day"]
    return {
        "day": due.isoformat() if due else "",
        "sk": ship["ship_kind"] if ship["ship_kind"] in (SHIP_LOAD, SHIP_WISH) else "",
        "bd": build.isoformat() if build else "",
    }


def _row_days(row: Mapping[str, Any], order: Any, today: datetime.date) -> dict[str, str]:
    """큐 줄의 날 칸 — AS 도면 줄은 AS 방문일(종류 · 시공일 빈 글), 나머지는 :func:`ship_day_fields`."""
    if row.get("as_round_no"):
        sd = getattr(order, "structured_data", None)
        day = parse_day(read_as_visit_date(dict(sd) if isinstance(sd, Mapping) else {}))
        return {"day": day.isoformat() if day else "", "sk": "", "bd": ""}
    return ship_day_fields(order, today)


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
    days = _row_days(row, order, today)
    day = parse_day(days["day"])
    deadline = drawing_deadline(day) if day else None
    return {
        "id": int(row["id"]),
        "c": str(row.get("customer_name") or ""),
        "sales": _named(row.get("manager_name"), "-"),
        "dr": _named(row.get("assignee_text"), "-", "미지정"),
        "st": st,
        "as": int(row.get("as_round_no") or 0),
        **days,
        "dl": deadline.isoformat() if deadline else "",
        "late": bool(deadline and today > deadline),
        "r": str(row.get("round_text") or ""),
        "f": int(row.get("file_count") or 0),
        "u": int(row.get("unread_count") or 0),
        "chg": bool(row.get("order_change_pending")),
        "pend": int(row.get("pending_count") or 0),
        "mine": _is_mine(order, user, role),
        # 최종 도면 올리기 · 생산 넘기기는 도면팀 누구나 · 관리자 — 담당이 아니어도 단추를 보인다(사장님 12-20).
        "act": bool(st in ("FINAL_WAIT", "READY") and can_upload_final_drawing(user, order)),
        "url": detail_url,
    }


def _assignee_names(value: Any) -> str:
    """``drawing_assignees``(``{"name"}`` 또는 글 목록) → 쉼표로 이은 이름(작업실 줄의 도면 담당 글과 같은 꼴)."""
    names = []
    for item in value if isinstance(value, list) else []:
        name = item.get("name") if isinstance(item, Mapping) else item
        if isinstance(name, str) and name.strip():
            names.append(name.strip())
    return ", ".join(names)


def production_window(today: datetime.date) -> tuple[datetime.date, datetime.date]:
    """'생산 넘어감' 칸이 싣는 출고일 창(양 끝 포함)."""
    return (today - datetime.timedelta(days=PRODUCTION_DAYS_BEHIND),
            today + datetime.timedelta(days=PRODUCTION_DAYS_AHEAD))


def production_board_row(item: Mapping[str, Any], *, today: datetime.date, detail_url: str) -> dict[str, Any] | None:
    """:func:`fetch_board_production_rows` 줄 하나 → '생산 넘어감' 판 줄.

    놓는 날은 큐 줄과 같은 출고 판정일(:func:`ship_day_fields`). SQL 은 넉넉한 후보만 고르므로, 다시 센 날이 없거나
    :func:`production_window` 밖이면 None.
    """
    order = SimpleNamespace(structured_data=item.get("sd") if isinstance(item.get("sd"), dict) else {},
                            is_regional=bool(item.get("is_regional")), shipping_scheduled_date=item.get("loading_date"),
                            partner_org_id=item.get("partner_org_id"), erp_stage_code=item.get("stage"))
    days = ship_day_fields(order, today)
    day = parse_day(days["day"])
    start, end = production_window(today)
    if day is None or not start <= day <= end:
        return None
    parties = item.get("parties") if isinstance(item.get("parties"), Mapping) else {}
    customer = parties.get("customer") if isinstance(parties.get("customer"), Mapping) else {}
    handed = ""
    if str(item.get("stage") or "") in PRODUCTION_TAB_STAGE_CODES and item.get("stage_updated_at"):
        handed = format_datetime_kst(item["stage_updated_at"], "%Y-%m-%d") or ""
    deadline = drawing_deadline(day)
    return {
        "id": int(item["id"]),
        "c": str(customer.get("name") or item.get("customer_name") or ""),
        "sales": _named(manager_label_from_parties(parties), "-"),
        "dr": _assignee_names(item.get("drawing_assignees")),
        "st": ST_PRODUCTION, "as": 0, **days, "dl": deadline.isoformat() if deadline else "",
        "late": False, "r": "", "f": 0, "u": 0, "chg": False, "pend": 0, "mine": False,
        "url": detail_url, "ho": handed,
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
    production_rows: Iterable[Mapping[str, Any]] = (),
) -> dict[str, str]:
    """새 판 맥락 값 ``{'rows_json', 'meta_json'}`` — 순수 함수(쿼리 0).

    Args:
        rows: 라우트가 만든 큐 줄 전부(25건으로 자르기 전). 기본 큐 밖 줄(``in_queue`` 거짓)은 뺀다.
        orders: 같은 요청에서 읽은 주문들(``id`` 로 줄과 맞춘다).
        user: 보는 사람.
        today: KST 오늘.
        production_count: '생산 중' 칸 숫자.
        urls: ``detail``(주문 번호 자리 ``{id}``) · ``production`` · ``list`` 주소.
        production_rows: '생산 넘어감' 칸 줄(:func:`fetch_board_production_rows`). 큐 줄에 이미 있는 주문(생산 단계 재전달 ·
            수정 요청)은 큐 줄 그대로 두고 여기서는 뺀다(한 주문이 두 칸에 서지 않게).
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
    seen = {item["id"] for item in out}
    for prod in production_rows:
        oid = int(prod["id"])
        item = production_board_row(prod, today=today, detail_url=detail.replace("{id}", str(oid)))
        if item is not None and oid not in seen:
            seen.add(oid)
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
    orders_query: Any = None,
) -> dict[str, Any] | None:
    """스위치가 켜진 사람의 PC 첫 화면이면 새 판 값, 아니면 None(지금 화면 그대로).

    ``orders_query``(라우트와 같은 스코프)가 오면 '생산 넘어감' 칸 줄을 SQL 한 번으로 더 읽는다(판이 켜진 요청에서만).
    """
    if not is_drawing_board_b4_enabled(getattr(user, "id", None) if user else None):
        return None
    if not wants_board_b4(req, user):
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
    today = get_today_kst()
    production_rows: list[dict[str, Any]] = []
    if orders_query is not None:
        start, end = production_window(today)
        production_rows = fetch_board_production_rows(
            orders_query, today=today.isoformat(), start=start.isoformat(), end=end.isoformat())
    board = build_board_b4(rows, orders, user=user, today=today, production_count=production_count, urls=urls,
                           production_rows=production_rows)
    board["remake"] = remake_chip(orders_query, urls["detail"])
    return board


# --------------------------------------------------------------------------- #
# 재시공(장 하나만 다시 만들기) — 설계서 2026-12-16-remake-one-item §6, 시안 DrawingQueue 21-54줄.
# --------------------------------------------------------------------------- #
#: 기사님이 고른 까닭 — remake_state.REASONS 와 같은 값.
REMAKE_REASON_WORDS = {"make": "제작 잘못", "drawing": "도면 잘못", "measure": "실측 잘못", "unknown": "모름"}
#: 도면팀이 고르는 두 길에 같이 싣는 까닭 — 공장으로 = 제작 잘못, 고치기 = 기사님 까닭(제작 · 모름이면 도면 잘못).
REMAKE_FIX_FALLBACK_REASON = "drawing"


def remake_chip(orders_query: Any, detail_url: str) -> dict[str, Any] | None:
    """칩 "재시공 접수 N" — 도면팀이 아직 길을 안 고른(RECEIVED) 주문 수 · 가장 먼저 받은 주문 주소 · 주문 목록.
    2건 이상이면 칩을 눌러 목록에서 고른다(12-21 사장님 "재시공 2건인데 들어가보면 1건"). 0건 · 스위치 꺼짐이면 None."""
    from models import Order

    if orders_query is None or not remake_state.enabled():
        return None
    rows = (orders_query.filter(Order.remake_status == remake_state.RECEIVED)
            .with_entities(Order.id, Order.customer_name).order_by(Order.id).limit(100).all())
    if not rows:
        return None
    items = [{"id": int(r[0]), "customer": str(r[1] or "").strip(), "href": detail_url.replace("{id}", str(int(r[0])))}
             for r in rows]
    return {"count": len(items), "href": items[0]["href"], "items": items}


def _remake_photos(db: Any, order_id: int, photo_ids: list[Any]) -> list[dict[str, str]]:
    from models import OrderAttachment

    ids = [int(p) for p in photo_ids if str(p).isdigit()]
    if not ids:
        return []
    rows = db.query(OrderAttachment).filter(OrderAttachment.order_id == order_id, OrderAttachment.id.in_(ids)).all()
    by_id = {int(r.id): r for r in rows if r.storage_key}
    return [{"name": by_id[i].filename or "사진", "url": f"/api/files/view/{by_id[i].storage_key}"}
            for i in ids if i in by_id]


def remake_card_view(db: Any, order: Any, sd: Mapping[str, Any], user: Any) -> dict[str, Any] | None:
    """도면 작업실 상세 맨 위 재시공 카드 값 — 스위치가 꺼졌거나, 도면팀 차례(접수 · 도면 고치는 중)가 아니면 None. 조회 1번(사진)."""

    if not remake_state.enabled():
        return None
    cycle = remake_state.open_cycle(dict(sd or {}))
    if cycle is None or cycle.get("status") not in (remake_state.RECEIVED, remake_state.DRAWING_FIX):
        return None
    items = [i for i in (cycle.get("items") or []) if isinstance(i, dict)]
    reason = str(cycle.get("reason") or "")
    opened = format_datetime_kst(str(cycle.get("opened_at") or ""), "%m/%d %H:%M") or ""
    first = (cycle.get("first_installers") or {}).get("workers") or []
    installer = ", ".join(str(n) for n in first if str(n or "").strip()) or str(cycle.get("opened_by") or "")
    files = sd.get("drawing_current_files") if isinstance(sd.get("drawing_current_files"), list) else []
    return {
        "no": int(cycle.get("no") or 0),
        "status": cycle.get("status"),
        "received": cycle.get("status") == remake_state.RECEIVED,
        "customer": _customer(order),
        "product": str(getattr(order, "product", "") or "").strip(),
        "opened": opened,
        "installer": installer,
        "items_text": ", ".join(f"{i.get('name')} ({i['spec'].replace(' x ', ' × ')})" if i.get("spec")
                                else str(i.get("name") or "") for i in items),
        "reason": reason,
        "reason_text": REMAKE_REASON_WORDS.get(reason, ""),
        "fix_reason": reason if reason in ("drawing", "measure") else REMAKE_FIX_FALLBACK_REASON,
        "rest_text": "설치함" if cycle.get("rest_installed", True) else "설치 못 함",
        "note": str(cycle.get("note") or ""),
        "photos": _remake_photos(db, int(order.id), list(cycle.get("photo_ids") or [])),
        "sheet_count": len(files),
        "can_decide": bool(can_fix_production_drawing(user, order)),
    }

__all__ = [
    "BOARD_BUCKETS",
    "LIST_ARG",
    "board_b4_for_request",
    "board_row",
    "board_state",
    "build_board_b4",
    "off_days",
    "remake_card_view",
    "remake_chip",
    "production_board_row",
    "production_window",
    "ship_day_fields",
    "viewer_role",
    "wants_board_b4",
    "week_days",
]
