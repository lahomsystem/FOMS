"""revisit_rows.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable

from sqlalchemy import and_, or_
from sqlalchemy.orm import joinedload

from foms.areas.production_base.service.as_production_done import as_production_state
from foms.areas.production_base.service.home_day import production_home_day
from foms.areas.production_base.service.home_scope import production_home_mine_only
from foms.areas.production_base.service.lang import KO, t
from foms.areas.production_base.service.pc_view import pc_due
from foms.areas.production_base.service.production_dashboard_display import (
    _production_product_label,
)
from foms.areas.production_base.service.production_home_read_model import (
    PRODUCTION_HOME_STAGE_CODES,
)
from foms.areas.production_base.service.production_read_model import (
    build_production_orders_query,
)
from foms.areas.production_base.service.separate_rows import current_sep_map
from foms.areas.production_base.service.ship_dates import (
    PANE_LATER,
    PANE_RECENT,
    PAST_DAYS,
    PRE_MEASURE_STAGES,
    pane_key,
)
from foms.areas.production_floor.service.as_nodate_rows import (
    NODATE_WORD,
    is_nodate_as,
    nodate_candidate_clause,
)
from foms.areas.remake.service import remake_state as rs
from foms.areas.remake.service.remake_board import _STATUS_WORDS
from foms.areas.remake.service.remake_rows import REASON_WORDS
from foms.services.construction.as_board import as_worker_names
from foms.services.construction.as_visit_drawings import (
    as_drawing_items,
    office_as_drawings,
)
from foms.services.construction_read_model import CONSTRUCTION_ALL_STAGE_CODES
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders.as_content_text import as_factory_text, without_money
from foms.services.orders.schedule_row_kind import (
    AS_ORDER_STATUSES,
    SHIPMENT_OPEN_STAGE_CODES,
    as_hides_main_flow,
    is_as_status,
)
from foms.services.shipment.separate_install import judge_order
from foms.services.shipment_dashboard_helpers import (
    extract_all_construction_dates,
    extract_as_visit_dates,
    visible_items_for_dates,
)
from foms.services.shipment_read_model import as_row_days
from models import Order, OrderScheduleDate

REMAKE_VIEW = "remake"
AS_VIEW = "asvisit"

#: 후보 주문 단계 — 생산 첫 화면 단계 + 시공 · 완료류(AS 는 완료 · CS 단계에서도 시공일이 있다).
_CANDIDATE_STAGES: tuple[str, ...] = tuple(dict.fromkeys(
    (*PRODUCTION_HOME_STAGE_CODES, *PRE_MEASURE_STAGES, *CONSTRUCTION_ALL_STAGE_CODES)))
_PRODUCTION_STAGES = frozenset((*PRODUCTION_HOME_STAGE_CODES, *PRE_MEASURE_STAGES))

#: 줄 하나에 거는 도면 링크 수(나머지는 '외 n장').
DW_CAP = 3
_VIEW_PREFIX = "/api/files/view/"
_WHY_CAP = 100  # AS 내용 글 줄 길이(너무 긴 접수 글은 …)


def revisit_candidates(db: Any, user: Any, today: datetime.date, *, partner_org: str = "") -> list[Order]:
    """지난 7일부터 그 뒤까지 재시공 재방문(스위치 켬 · 열린 건) 또는 AS 시공일 · 방문일이 있는 주문,
    그리고 AS 도면을 보낸 열린 AS('날짜 미정' 후보). 쿼리 1(일정 줄은 같은 쿼리에 붙여 읽는다 — N+1 없음)."""
    start = (today - datetime.timedelta(days=PAST_DAYS)).isoformat()  # 지난 7일 장 · 그 뒤 장에도 선다(12-22)

    def _on(*kinds: str) -> Any:
        return Order.schedule_dates.any(and_(OrderScheduleDate.kind.in_(kinds), OrderScheduleDate.date >= start))

    conds = [and_(Order.status.in_(AS_ORDER_STATUSES), _on("construction", "as_visit")), nodate_candidate_clause()]
    if rs.enabled():
        conds.append(_on(rs.VISIT_KIND))
    query = build_production_orders_query(db, user, "", "", production_home_mine_only(user), partner_org,
                                          stage_codes=_CANDIDATE_STAGES,
                                          stage_or=Order.status.in_(AS_ORDER_STATUSES))  # AS 는 단계를 안 본다(출고 탭처럼 상태만)
    return query.filter(or_(*conds)).options(joinedload(Order.schedule_dates)).order_by(Order.id.asc()).all()


def _in_panes(day: datetime.date, today: datetime.date) -> bool:
    """재시공 · AS 줄이 서는 장인가 — 그날 장 + 지난 7일 장 + 그 뒤 장(사장님 2026-12-22 시안 ② · ③ 고름). 지난 출고일 장에는 안 선다."""
    key = pane_key(day, today)
    return key in (PANE_RECENT, PANE_LATER) or key == day.isoformat()


def _day(text: Any) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def _base(order: Order, day: datetime.date | None, today: datetime.date, view: str, label: str, why: list[dict[str, Any]]) -> dict[str, Any]:
    """줄 하나 — 시공일 표 · 이름 · 번호 · 품목 · 사유(``why`` 조각 목록). 링크는 템플릿이 작업 시트 주소로 단다. 이미 읽은 칸만(쿼리 0)."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    customer = parties.get("customer") if isinstance(parties.get("customer"), dict) else {}
    head = production_home_day(day, today)
    row: dict[str, Any] = {
        "id": order.id, "customer_name": str(customer.get("name") or order.customer_name or "").strip() or "-",
        "v3_product_label": label or "품목 없음", "home_view": view, "structured_data": {}, "ship_days": [day] if day else [], "ship_due": day,
        "build_day": day, "ship_mark": None, "day_label": head["label"], "day_sub": head["sub"], "day_is_today": head["is_today"],
        "sep": None, "sep_count": False, "why": why,
    }
    row["pc_due"] = pc_due(row, today)  # PC ① 시공일 칸(알림 줄과 같다)
    return row


def _final_files(sd: dict) -> list[dict[str, str]]:
    """지금 확정 도면(재시공에서 고친 장이 들어간 것) — ``[{url, title}]``."""
    out = []
    for i, f in enumerate(resolve_final_drawing_files(sd), 1):
        key = str((f or {}).get("key") or "").strip()
        if key:
            out.append({"url": _VIEW_PREFIX + key, "title": f"{i}"})
    return out


def remake_drawing(sd: dict, cycle: dict) -> dict[str, Any]:
    """재시공 도면 칸 — 도면팀이 고른 길(``route``)과 지금 상태로 네 갈래(사장님 2026-12-21 "수정 해야 되는게 있고, 수정 필요 없는게 있어")."""
    route, status = cycle.get("route"), cycle.get("status")
    if route == "fix" and status in (rs.RECEIVED, rs.DRAWING_FIX):
        return {"state": "fix", "label": "도면 수정 필요", "files": []}  # 고치는 중 — 옛 도면을 걸면 그걸로 만든다
    if route == "fix":
        return {"state": "fixed", "label": "고친 도면", "files": _final_files(sd)}
    if route == "factory":
        return {"state": "keep", "label": "도면 수정 없음", "files": _final_files(sd)}
    return {"state": "wait", "label": "도면팀 확인 전", "files": []}


def as_drawing(sd: Any, office_atts: list | None) -> dict[str, Any]:
    """AS 도면 칸 — 사무실이 올린 것 + 도면팀 차수(폰 시공 탭과 같은 규칙). 없으면 'AS 도면 없음'."""
    files = [{"url": i["url"], "title": i["title"]} for i in as_drawing_items(sd, office_atts)]
    return {"state": "has" if files else "none", "label": "AS 도면" if files else "AS 도면 없음", "files": files}


def _remake_row(order: Order, day: datetime.date, today: datetime.date, lang: str) -> dict[str, Any]:
    """재시공 줄 — 품목 = 다시 만들 품목, 사유 = 까닭 낱말 · 적은 글 · 지금 상태."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    cycle = rs.open_cycle(sd) or {}
    names = [str(i.get("name") or "").strip() for i in cycle.get("items") or [] if isinstance(i, dict)]
    reason = str(cycle.get("decided_reason") or cycle.get("reason") or "")
    note = without_money(str(cycle.get("note") or ""))  # 돈 글은 공장에 안 보인다(AS 사유와 같은 규칙)
    status = _STATUS_WORDS.get(str(cycle.get("status") or ""), "")
    why: list[dict[str, Any]] = []
    if reason in REASON_WORDS:
        why.append({"t": t(REASON_WORDS[reason], lang), "raw": False})
    if note:
        why += _line_bits(note)  # 사람이 적은 글(줄마다) — 영어로 바꾸지 않는다
    if status:
        why.append({"t": t(status, lang), "raw": False})
    row = _base(order, day, today, REMAKE_VIEW, ", ".join(n for n in names if n) or "재시공", why)
    row["dw"] = remake_drawing(sd, cycle)
    return row


def _line_bits(text: str) -> list[dict[str, Any]]:
    """적은 줄마다 사유 조각 하나 — 화면이 조각 사이를 나눠 줄글로 붙지 않는다(사장님 2026-12-22). 다 합쳐 ``_WHY_CAP`` 자까지."""
    bits: list[dict[str, Any]] = []
    left = _WHY_CAP
    for line in filter(None, (" ".join(raw.split()) for raw in text.splitlines())):
        if left <= 0:
            bits[-1]["t"] = bits[-1]["t"].rstrip("…") + "…"
            break
        bits.append({"t": line if len(line) <= left else line[:left].rstrip() + "…", "raw": True})
        left -= len(line)
    return bits


def _as_row(order: Order, day: datetime.date | None, today: datetime.date, lang: str = KO) -> dict[str, Any]:
    """AS 줄 — 품목 = 그날 품목, 사유 = AS 접수 내용, 비었으면 금액 · 입금 글을 뺀 메모, 그것도 없으면 'AS 내용 없음'."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    label = _production_product_label(visible_items_for_dates(order, day.isoformat() if day else None)) or str(order.product or "").strip()
    row = _base(order, day, today, AS_VIEW, label,
                _line_bits(as_factory_text(sd)) or [{"t": t("AS 내용 없음", lang), "raw": False}])
    row["dw"] = as_drawing(sd, None)  # 사무실 AS 도면은 read_revisit_rows 가 한 번에 읽어 다시 채운다
    row["as_workers"] = as_worker_names(sd)
    row["as_done"] = as_production_state(sd)  # [AS 생산 완료] 칸(2026-12-22) — 이 회차 · 접수 건에 누가 · 언제 눌렀나(쿼리 0)
    return row


def _nodate_row(order: Order, today: datetime.date, lang: str) -> dict[str, Any]:
    """'AS · 날짜 미정' 줄 — AS 줄 그대로에 시공일 칸만 '날짜 미정'(설계서 2026-12-24 5절). 품목은 주문의 모든 품목."""
    row = _as_row(order, None, today, lang)
    row["as_nodate"] = True
    row["pc_due"] = {**row["pc_due"], "md": NODATE_WORD, "state": "none"}
    return row


def build_revisit_rows(orders: Iterable[Order], today: datetime.date, *, sep_map: dict[str, str] | None = None,
                       lang: str = KO) -> list[dict[str, Any]]:
    """후보 주문에서 줄 만들기(쿼리 0). 재시공 · AS 모두 그날 장 · 지난 7일 장 · 그 뒤 장에
    (사장님 2026-12-21 "다 넣는데" · 2026-12-22 시안 ② · ③). 날 순 · 재시공 → AS 순으로 낸다. AS 방문 줄(``as_visit`` 켬)은 출고 탭 'AS n' 과 같은 판정.

    Args:
        orders: :func:`revisit_candidates` 결과(일정 줄을 읽어 둔 주문).
        today: KST 오늘.
        sep_map: 출고 설정 별도 시공 지도(AS 줄의 별도 판정용 — 없으면 요청 설정을 읽는다. AS 후보가 없으면 안 읽는다).
        lang: ``'ko'`` · ``'en'`` — 까닭 · 상태 낱말.

    Returns:
        줄 목록(``home_view`` = ``'remake'`` · ``'asvisit'``, ``build_day`` = 그 줄의 날). 맨 뒤는 '날짜 미정' 줄(``as_nodate``, 최근 주문부터).
    """
    remakes: list[tuple[datetime.date, int, dict[str, Any]]] = []
    asses: list[tuple[datetime.date, int, dict[str, Any]]] = []
    remake_on = rs.enabled()
    orders = list(orders)  # 아래에서 두 번 돈다
    for order in orders:
        as_days: set[datetime.date] = set()
        if is_as_status(order):  # 출고 탭 'AS n' 줄(AS 방문일 · 본 흐름이 닫힌 옛 AS 의 시공일) — 같은 판정 as_row_days(12-22 시안 ③)
            days = {str(d)[:10] for d in (*extract_all_construction_dates(order), *extract_as_visit_dates(order))}
            for text in sorted(as_row_days(order, {d for d in days if (dd := _day(d)) and _in_panes(dd, today)})):
                day = _day(text)
                if day:
                    row = _as_row(order, day, today, lang)
                    row["as_visit"] = True  # 출고가 아니라 'AS n' 으로 센다
                    asses.append((day, order.id, row))
                    as_days.add(day)
        if as_hides_main_flow(order, SHIPMENT_OPEN_STAGE_CODES):
            continue  # 출고 탭이 이 주문을 건너뛴다(본 흐름이 닫힌 옛 AS) — 숫자를 맞춘다
        stage = str(order.erp_stage_code or "").strip()
        if is_as_status(order) and stage not in _PRODUCTION_STAGES and stage.upper() not in _PRODUCTION_STAGES:  # 생산 단계 시공일은 생산 줄
            for day in sorted(set(filter(None, map(_day, extract_all_construction_dates(order))))):
                if not _in_panes(day, today) or day in as_days or pane_key(day, today) == PANE_RECENT:
                    continue  # 이미 AS 방문 줄로 섰거나, 이미 시공한 지난 7일
                if sep_map is None:
                    sep_map = current_sep_map()
                row = _as_row(order, day, today, lang)
                row["sep_count"] = not judge_order(order, day.isoformat(), sep_map, today, as_row=False).counted  # 별도 시공이면 '별도'로
                asses.append((day, order.id, row))
                as_days.add(day)
        if remake_on:
            visits = sorted(set(filter(None, (_day(d.date) for d in order.schedule_dates or () if d.kind == rs.VISIT_KIND and d.date))))  # 같은 날 일정 줄이 둘이어도 한 줄
            for day in visits:
                if _in_panes(day, today) and day not in as_days:  # 같은 날 AS 줄로 이미 센 주문은 한 번만
                    remakes.append((day, order.id, _remake_row(order, day, today, lang)))
    stood: dict[int, set[datetime.date]] = {}
    for day, oid, _row in asses:
        stood.setdefault(oid, set()).add(day)
    nodates = [_nodate_row(o, today, lang) for o in sorted(orders, key=lambda o: o.id, reverse=True) if is_nodate_as(o, today, stood.get(o.id, ()))]
    return ([row for _d, _i, row in sorted(remakes, key=lambda x: x[:2])]
            + [row for _d, _i, row in sorted(asses, key=lambda x: x[:2])] + nodates)


def read_revisit_rows(db: Any, user: Any, today: datetime.date, *, partner_org: str = "", lang: str = KO) -> list[dict[str, Any]]:
    """후보 읽기 + 줄 만들기 — 첫 화면 라우트가 날짜 · 도면 카드 탭에서만 부른다(쿼리 +1 — 일정 줄은 같은 쿼리에 붙여 읽는다; AS 줄이 있으면 사무실 AS 도면 +1)."""
    orders = revisit_candidates(db, user, today, partner_org=partner_org)
    rows = build_revisit_rows(orders, today, lang=lang)
    as_ids = sorted({r["id"] for r in rows if r["home_view"] == AS_VIEW})
    if as_ids:  # 사무실이 올린 AS 도면 — AS 줄이 있을 때만 한 번(쿼리 +1)
        office = office_as_drawings(db, as_ids)
        sd_by_id = {o.id: o.structured_data for o in orders}
        for r in rows:
            if r["home_view"] == AS_VIEW:
                r["dw"] = as_drawing(sd_by_id.get(r["id"]), office.get(r["id"]))
    return rows
