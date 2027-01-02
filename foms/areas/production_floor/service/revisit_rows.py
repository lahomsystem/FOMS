"""날짜 탭의 '재시공' · 'AS' 묶음. 출고 탭이 그날 시공으로 세지만 생산 줄에는 없는 주문을 까닭과 도면을 달아 세운다.

어느 날에 서는지는 출고 탭과 같은 판정을 쓴다. 그래야 두 화면의 출고 숫자가 같다.
"""

from __future__ import annotations

import datetime
from functools import cache
from typing import Any, Callable, Iterable

from sqlalchemy import and_, or_
from sqlalchemy.orm import joinedload

from foms.areas.production_base.service.as_production_done import as_production_state
from foms.areas.production_base.service.as_shown_drawings import shown_as_drawings
from foms.areas.production_base.service.home_day import production_home_day
from foms.areas.production_base.service.home_scope import production_home_mine_only
from foms.areas.production_base.service.lang import KO, t
from foms.areas.production_base.service.pc_view import pc_due
from foms.areas.production_base.service.production_dashboard_display import (
    production_product_label,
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
from foms.areas.production_floor.service.as_delivery_rows import (
    Handed,
    delivery_candidate_clause,
    delivery_day,
    delivery_fields,
    is_delivery_as,
    read_handed,
)
from foms.areas.production_floor.service.as_nodate_rows import (
    NODATE_WORD,
    done_and_gone,
    is_nodate_as,
    nodate_candidate_clause,
)
from foms.areas.remake.service import remake_state as rs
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
_WHY_CAP = 100  # 사유 글 길이. 넘으면 '…' 로 줄인다

#: (날, 주문 번호, 줄) — 앞의 둘로 차례를 세운다.
_Dated = tuple[datetime.date, int, dict[str, Any]]


def revisit_candidates(db: Any, user: Any, today: datetime.date, *, partner_org: str = "") -> list[Order]:
    """지난 7일부터 앞날까지 재시공 재방문이 있거나 AS 시공일 · 방문일이 있는 주문, AS 도면을 보낸 열린 AS, 영업/택배 AS.

    일정 줄까지 쿼리 한 번에 읽는다.
    """
    start = (today - datetime.timedelta(days=PAST_DAYS)).isoformat()

    def _on(*kinds: str) -> Any:
        return Order.schedule_dates.any(and_(OrderScheduleDate.kind.in_(kinds), OrderScheduleDate.date >= start))

    conds = [and_(Order.status.in_(AS_ORDER_STATUSES), _on("construction", "as_visit")), nodate_candidate_clause(),
             delivery_candidate_clause()]
    if rs.enabled():
        conds.append(_on(rs.VISIT_KIND))
    query = build_production_orders_query(db, user, "", "", production_home_mine_only(user), partner_org,
                                          stage_codes=_CANDIDATE_STAGES,
                                          stage_or=Order.status.in_(AS_ORDER_STATUSES))  # AS 는 출고 탭처럼 상태만 본다
    return query.filter(or_(*conds)).options(joinedload(Order.schedule_dates)).order_by(Order.id.asc()).all()


def _in_panes(day: datetime.date, today: datetime.date) -> bool:
    """재시공 · AS 줄이 서는 장인가. 그날 장 · 지난 7일 장 · 그 뒤 장이고, 지난 출고일 장에는 안 선다."""
    key = pane_key(day, today)
    return key in (PANE_RECENT, PANE_LATER) or key == day.isoformat()


def _day(text: Any) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def _base(order: Order, day: datetime.date | None, today: datetime.date, view: str, label: str, why: list[dict[str, Any]]) -> dict[str, Any]:
    """줄 하나의 바탕(시공일 표 · 이름 · 번호 · 품목 · 사유 조각 ``why``). 링크는 템플릿이 단다."""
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
    """재시공 도면 칸. 도면팀이 고른 길(``route``)과 지금 상태에 따라 넷으로 가른다."""
    route, status = cycle.get("route"), cycle.get("status")
    if route == "fix" and status in (rs.RECEIVED, rs.DRAWING_FIX):
        return {"state": "fix", "label": "도면 수정 필요", "files": []}  # 고치는 중에 옛 도면을 걸면 그 도면으로 만들게 된다
    if route == "fix":
        return {"state": "fixed", "label": "고친 도면", "files": _final_files(sd)}
    if route == "factory":
        return {"state": "keep", "label": "도면 수정 없음", "files": _final_files(sd)}
    return {"state": "wait", "label": "도면팀 확인 전", "files": []}


def as_drawing(sd: Any, office_atts: list | None) -> dict[str, Any]:
    """AS 도면 칸. 사무실이 올린 것과 도면팀이 보낸 것 가운데 이번 차수 것만 모은다. 없으면 'AS 도면 없음'."""
    files = [{"url": i["url"], "title": i["title"]} for i in as_drawing_items(*shown_as_drawings(sd, office_atts))]
    return {"state": "has" if files else "none", "label": "AS 도면" if files else "AS 도면 없음", "files": files}


def _remake_row(order: Order, day: datetime.date, today: datetime.date, lang: str) -> dict[str, Any]:
    """재시공 줄. 품목은 다시 만들 품목, 사유는 까닭 낱말 · 적은 글 · 지금 상태."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    cycle = rs.open_cycle(sd) or {}
    names = [str(i.get("name") or "").strip() for i in cycle.get("items") or [] if isinstance(i, dict)]
    reason = str(cycle.get("decided_reason") or cycle.get("reason") or "")
    note = without_money(str(cycle.get("note") or ""))  # 돈 이야기는 공장에 안 보인다
    status = rs.STATUS_WORDS.get(str(cycle.get("status") or ""), "")
    why: list[dict[str, Any]] = []
    if reason in rs.REASON_WORDS:
        why.append({"t": t(rs.REASON_WORDS[reason], lang), "raw": False})
    if note:
        why += _line_bits(note)  # 사람이 적은 글은 영어로 바꾸지 않는다
    if status:
        why.append({"t": t(status, lang), "raw": False})
    row = _base(order, day, today, REMAKE_VIEW, ", ".join(n for n in names if n) or "재시공", why)
    row["dw"] = remake_drawing(sd, cycle)
    return row


def _line_bits(text: str) -> list[dict[str, Any]]:
    """적은 줄마다 사유 조각 하나. 화면이 조각 사이를 나눈다. 다 합쳐 ``_WHY_CAP`` 자까지."""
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
    """AS 줄. 품목은 그날 품목, 사유는 AS 접수 내용이나 돈 이야기를 뺀 메모이고 둘 다 없으면 'AS 내용 없음'."""
    sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    label = production_product_label(visible_items_for_dates(order, day.isoformat() if day else None)) or str(order.product or "").strip()
    row = _base(order, day, today, AS_VIEW, label,
                _line_bits(as_factory_text(sd)) or [{"t": t("AS 내용 없음", lang), "raw": False}])
    row["dw"] = as_drawing(sd, None)  # 사무실 AS 도면은 read_revisit_rows 가 한 번에 읽어 다시 채운다
    row["as_workers"] = as_worker_names(sd)
    row["as_done"] = as_production_state(sd)  # [AS 생산 완료]를 누가 언제 눌렀나
    return row


def _nodate_row(order: Order, today: datetime.date, lang: str) -> dict[str, Any]:
    """'AS · 날짜 미정' 줄. AS 줄과 같고 시공일 칸만 '날짜 미정'이다. 품목은 주문의 모든 품목."""
    row = _as_row(order, None, today, lang)
    row["as_nodate"] = True
    row["pc_due"] = {**row["pc_due"], "md": NODATE_WORD, "state": "none"}
    return row


def _as_visit_rows(order: Order, today: datetime.date, lang: str) -> list[_Dated]:
    """출고 탭이 'AS n' 으로 세는 날의 줄(AS 방문일, 본 흐름이 닫힌 옛 AS 의 시공일)."""
    texts = {str(d)[:10] for d in (*extract_all_construction_dates(order), *extract_as_visit_dates(order))}
    in_panes = {text for text in texts if (day := _day(text)) and _in_panes(day, today)}
    rows: list[_Dated] = []
    for day in filter(None, map(_day, sorted(as_row_days(order, in_panes)))):
        row = _as_row(order, day, today, lang)
        row["as_visit"] = True  # 출고가 아니라 'AS n' 으로 센다
        rows.append((day, order.id, row))
    return rows


def _in_production(order: Order) -> bool:
    """생산 단계 주문인가. 그 시공일은 이미 생산 줄로 서 있다."""
    stage = str(order.erp_stage_code or "").strip()
    return stage in _PRODUCTION_STAGES or stage.upper() in _PRODUCTION_STAGES


def _as_build_rows(order: Order, today: datetime.date, lang: str, stood: set[datetime.date],
                   read_sep_map: Callable[[], dict[str, str]]) -> list[_Dated]:
    """AS 주문의 시공일 줄. 이미 AS 방문 줄로 선 날(``stood``)과, 시공을 마친 지난 7일은 뺀다."""
    rows: list[_Dated] = []
    for day in sorted(set(filter(None, map(_day, extract_all_construction_dates(order))))):
        if not _in_panes(day, today) or day in stood or pane_key(day, today) == PANE_RECENT:
            continue
        sep_map = read_sep_map()
        row = _as_row(order, day, today, lang)
        row["sep_count"] = not judge_order(order, day.isoformat(), sep_map, today, as_row=False).counted  # 별도 시공이면 '별도'로 센다
        rows.append((day, order.id, row))
    return rows


def _remake_rows(order: Order, today: datetime.date, lang: str, stood: set[datetime.date]) -> list[_Dated]:
    """재시공 재방문일마다 한 줄. 같은 날 AS 줄로 이미 센 주문(``stood``)은 또 세지 않는다."""
    visits = {_day(d.date) for d in order.schedule_dates or () if d.kind == rs.VISIT_KIND and d.date}
    return [(day, order.id, _remake_row(order, day, today, lang)) for day in sorted(filter(None, visits))
            if _in_panes(day, today) and day not in stood]


def _rows_by_day(dated: list[_Dated]) -> list[dict[str, Any]]:
    return [row for _day_, _id, row in sorted(dated, key=lambda item: item[:2])]


def _delivery_row(order: Order, handed: Handed | None, today: datetime.date, lang: str) -> dict[str, Any]:
    """'AS · 영업/택배' 줄. AS 줄과 같고 날 칸이 시공일이 아니라 전달하는 날이다. 품목은 주문의 모든 품목."""
    day = delivery_day(order, handed, today)
    row = _as_row(order, None, today, lang)
    head = production_home_day(day, today)
    row.update(delivery_fields(order, handed, day, today), ship_days=[day] if day else [], ship_due=day, build_day=day,
               day_label=head["label"], day_sub=head["sub"], day_is_today=head["is_today"])
    row["pc_due"] = pc_due(row, today) if day else {**row["pc_due"], "md": row["due_none"], "state": "none"}
    return row


def _delivery_rows(orders: Iterable[Order], handed: dict[int, Handed], stood: dict[int, set[datetime.date]],
                   today: datetime.date, lang: str) -> list[dict[str, Any]]:
    """영업/택배 줄. 전달하는 날 순이고 날이 없는 줄은 뒤에 최근 주문부터다. 날마다 보이는 줄은 [AS 생산 완료]를 누른 다음 날 빠진다."""
    rows = [_delivery_row(o, handed.get(o.id), today, lang) for o in sorted(orders, key=lambda o: o.id, reverse=True) if is_delivery_as(o)]
    gone = {o.id for o in orders if done_and_gone(o.structured_data, today)}
    rows = [r for r in rows if r["build_day"] not in stood.get(r["id"], ()) and not (r["as_every_day"] and r["id"] in gone)]
    return sorted(rows, key=lambda r: r["build_day"] or datetime.date.max)


def build_revisit_rows(orders: Iterable[Order], today: datetime.date, *, sep_map: dict[str, str] | None = None,
                       lang: str = KO, handed: dict[int, Handed] | None = None) -> list[dict[str, Any]]:
    """후보 주문에서 줄 만들기. 재시공, AS, '날짜 미정', 영업/택배 차례로 낸다. '날짜 미정'은 최근 주문부터, 나머지는 날 순이다.

    Args:
        orders: :func:`revisit_candidates` 결과(일정 줄을 읽어 둔 주문).
        today: KST 오늘.
        sep_map: 별도 시공 지도. 없으면 AS 시공일 줄이 처음 나올 때 요청 설정을 읽는다.
        lang: ``'ko'`` · ``'en'``. 까닭과 상태 낱말에 쓴다.
        handed: 영업에게 배정한 주문의 전달하는 날과 사람.

    Returns:
        줄 목록(``home_view`` = ``'remake'`` · ``'asvisit'``, ``build_day`` = 그 줄의 날). '날짜 미정' 줄은 ``as_nodate``,
        영업/택배 줄은 ``as_delivery`` 가 켜진다.
    """
    remakes: list[_Dated] = []
    asses: list[_Dated] = []
    stood: dict[int, set[datetime.date]] = {}  # 주문마다 AS 줄로 선 날
    remake_on = rs.enabled()
    read_sep_map = cache(lambda: current_sep_map() if sep_map is None else sep_map)
    orders = list(orders)  # 아래에서 두 번 돈다
    for order in orders:
        as_rows = _as_visit_rows(order, today, lang) if is_as_status(order) else []
        main_flow = not as_hides_main_flow(order, SHIPMENT_OPEN_STAGE_CODES)  # 출고 탭이 건너뛰는 주문은 여기서도 빼야 숫자가 맞는다
        if main_flow and is_as_status(order) and not _in_production(order):
            as_rows += _as_build_rows(order, today, lang, {day for day, *_ in as_rows}, read_sep_map)
        days = {day for day, *_ in as_rows}
        if main_flow and remake_on:
            remakes += _remake_rows(order, today, lang, days)
        asses += as_rows
        stood.setdefault(order.id, set()).update(days)
    nodates = [_nodate_row(o, today, lang) for o in sorted(orders, key=lambda o: o.id, reverse=True) if is_nodate_as(o, today, stood[o.id])]
    return _rows_by_day(remakes) + _rows_by_day(asses) + nodates + _delivery_rows(orders, handed or {}, stood, today, lang)


def read_revisit_rows(db: Any, user: Any, today: datetime.date, *, partner_org: str = "", lang: str = KO) -> list[dict[str, Any]]:
    """후보를 읽어 줄을 만든다. AS 줄이 있으면 사무실이 올린 AS 도면도 한 번에 읽어 채운다."""
    orders = revisit_candidates(db, user, today, partner_org=partner_org)
    rows = build_revisit_rows(orders, today, lang=lang, handed=read_handed(db, user, orders))
    as_ids = sorted({r["id"] for r in rows if r["home_view"] == AS_VIEW})
    if as_ids:
        office = office_as_drawings(db, as_ids)
        sd_by_id = {o.id: o.structured_data for o in orders}
        for r in rows:
            if r["home_view"] == AS_VIEW:
                r["dw"] = as_drawing(sd_by_id.get(r["id"]), office.get(r["id"]))
    return rows
