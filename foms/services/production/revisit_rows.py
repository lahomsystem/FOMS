"""생산 첫 화면 날짜 탭 — 출고 탭이 그날 시공으로 세는데 생산 줄이 아닌 두 가지('재시공' · 'AS') 묶음 줄.

운영 실측(2026-12-21, 12/22 장): 출고 탭 날짜 단추 17 · 생산 장 머리 '출고 15 · 별도 1' — 차이 둘이 재시공 재방문일(시공일이 아니라
``order_schedule_dates.kind='remake_visit'`` 날)과 생산 단계 밖의 AS 다시 시공이었다. 사장님 2026-12-21 "다 넣는데, 사유를 다 넣어 줘야지
재시공, As 는 별도 섹션으로 나눠 줘" — 두 가지를 그날 장에 각각 '재시공 N' · 'AS N' 묶음으로 세우고 줄마다 사유를 단다.

- :func:`revisit_candidates` — 후보 주문 읽기(쿼리 1 — 일정 줄은 같은 쿼리에 붙여 읽는다). 생산 첫 화면과 같은 범위 거르기(켜진 프리랜서 '내 주문만' ·
  협력사)에 단계 목록만 넓혔다. 재시공 · AS 모두 지난 7일부터 그 뒤까지 읽는다(사장님 "다 넣는데 · 다른날도 다" — 12-22).
- :func:`build_revisit_rows` — 이미 읽은 주문에서 줄 만들기(쿼리 0). 출고 탭(``shipment_read_model.compute_shipment_panel_aggregates``)과
  같은 판정: 재시공 = 스위치가 켜졌고 그날이 재방문일 · AS = AS 상태 주문이 ``as_hides_main_flow`` 가 아니고 그날 시공일 줄이 있음.
  시공을 마친 뒤 AS 로 다시 가는 날은 AS 방문 줄이다(2026-12-23). 지난 7일 장에는 AS 방문 줄만 세운다 — 이미 시공한 날을 AS 로
  또 세우지 않는다(사장님 2026-12-23 "지난 7일 장에서 빼기").
  생산 단계 주문의 시공일은 이미 생산 줄이라 AS 묶음에서 뺀다. 같은 날 같은 주문이 이미 장에 서 있으면(생산 줄 · 알림 줄) 장을 놓는
  ``production_home_days`` 가 한 번만 세려고 뺀다.
- 도면(사장님 2026-12-21 "재시공 및 as는 각 각 재시공, as 도면이 따로 들어가야 돼 · 재시공은 도면을 수정 해야 되는게 있고, 수정 필요 없는게 있어"):
  줄마다 ``dw = {state, label, files}``. 재시공은 도면팀 두 단추(``cycle.route`` — ``fix`` 이 장 도면 고치기 · ``factory`` 도면 그대로 공장으로)로
  '도면팀 확인 전' · '도면 수정 필요'(고치는 중 — 옛 도면은 안 건다) · '고친 도면' · '도면 수정 없음'을 가르고, 건 도면은 지금 확정 도면(고친 장이 들어간 것).
  AS 는 사무실이 올린 AS 도면 + 도면팀 차수 AS 도면 가운데 이번 차수 것(``as_shown_drawings`` — 2027-01-02 사장님 "이미 나간 as도면도 같이 뜸"), 없으면 'AS 도면 없음'.
  사무실 AS 도면 첨부는 AS 줄이 있을 때만 한 번에 읽는다(쿼리 +1, 없으면 0).
- AS 줄마다 ``as_done``(생산 탭 [AS 생산 완료] — :mod:`foms.services.production.as_production_done`, 2026-12-22 사장님 "AS도 생산에서
  만들거나 자재를 챙겨야 되니깐 완료 버튼 하나는 만들어"). 아직이면 None.
- AS 줄마다 ``as_workers``(배정된 AS 기사 — 사장님 2026-12-23 "as 섹션에는 배정 된 기사도 표기 해 줘"). 비면 화면이 '미정'.
- AS 도면을 보냈는데 방문일이 없는 주문은 날 없는 줄(``as_nodate`` 켬 · ``build_day`` None)로 맨 뒤에 낸다 — 날짜 장마다 'AS · 날짜 미정' 묶음
  (:mod:`foms.services.production.as_nodate_rows`, 2026-12-24). 후보는 같은 쿼리에 조건만 더해 읽는다.
- 영업/택배 전달 AS 는 출고 표에 없어 위 규칙으로는 안 선다 — ``as_delivery`` 줄로 따로 내 'AS · 영업/택배' 묶음에 세운다
  (:mod:`foms.services.production.as_delivery_rows`, 2026-12-28). 영업에게 배정한 건이 있으면 전달하는 날을 읽는 쿼리 +1.
- AS 가 별도 시공(출고 설정의 별도 상자)이면 출고 건수가 아니라 '별도'로 센다(출고 탭도 별도 시공 묶음 줄 수로 센다) — 줄 ``sep_count`` 켬.
"""
from __future__ import annotations

import datetime
from typing import Any, Iterable

from sqlalchemy import and_, or_
from sqlalchemy.orm import joinedload

from foms.services.construction.as_visit_drawings import as_drawing_items, office_as_drawings
from foms.services.construction.as_board import as_worker_names
from foms.services.construction_read_model import CONSTRUCTION_ALL_STAGE_CODES
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.orders import remake_state as rs
from foms.services.orders.as_content_text import as_factory_text, without_money
from foms.services.production.as_delivery_rows import (
    Handed, delivery_candidate_clause, delivery_day, delivery_fields, is_delivery_as, read_handed,
)
from foms.services.production.as_nodate_rows import NODATE_WORD, done_and_gone, is_nodate_as, nodate_candidate_clause
from foms.services.production.as_production_done import as_production_state
from foms.services.production.as_shown_drawings import shown_as_drawings
from foms.services.orders.schedule_row_kind import (
    AS_ORDER_STATUSES, SHIPMENT_OPEN_STAGE_CODES, as_hides_main_flow, is_as_status,
)
from foms.services.production.home_scope import production_home_mine_only
from foms.services.production.lang import KO, t
from foms.services.production.pc_view import pc_due
from foms.services.production.remake_rows import REASON_WORDS
from foms.services.production.separate_rows import current_sep_map
from foms.services.production.ship_dates import PANE_LATER, PANE_RECENT, PAST_DAYS, pane_key
from foms.services.production_dashboard_display import _production_product_label
from foms.services.production_home_read_model import PRE_MEASURE_STAGES, PRODUCTION_HOME_STAGE_CODES, production_home_day
from foms.services.production_read_model import build_production_orders_query
from foms.services.shipment.remake_board import _STATUS_WORDS
from foms.services.shipment.separate_install import judge_order
from foms.services.shipment_dashboard_helpers import extract_all_construction_dates, extract_as_visit_dates, visible_items_for_dates
from foms.services.shipment_read_model import as_row_days
from models import Order, OrderScheduleDate

__all__ = ["AS_VIEW", "REMAKE_VIEW", "build_revisit_rows", "read_revisit_rows", "revisit_candidates"]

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

    conds = [and_(Order.status.in_(AS_ORDER_STATUSES), _on("construction", "as_visit")), nodate_candidate_clause(),
             delivery_candidate_clause()]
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
    """AS 도면 칸 — 사무실이 올린 것 + 도면팀 차수 가운데 이번 차수 것만(``as_shown_drawings``). 없으면 'AS 도면 없음'."""
    files = [{"url": i["url"], "title": i["title"]} for i in as_drawing_items(*shown_as_drawings(sd, office_atts))]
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
    """후보 주문에서 줄 만들기(쿼리 0). 재시공 · AS 모두 그날 장 · 지난 7일 장 · 그 뒤 장에
    (사장님 2026-12-21 "다 넣는데" · 2026-12-22 시안 ② · ③). 날 순 · 재시공 → AS 순으로 낸다. AS 방문 줄(``as_visit`` 켬)은 출고 탭 'AS n' 과 같은 판정.

    Args:
        orders: :func:`revisit_candidates` 결과(일정 줄을 읽어 둔 주문).
        today: KST 오늘.
        sep_map: 출고 설정 별도 시공 지도(AS 줄의 별도 판정용 — 없으면 요청 설정을 읽는다. AS 후보가 없으면 안 읽는다).
        lang: ``'ko'`` · ``'en'`` — 까닭 · 상태 낱말.
        handed: 영업에게 배정한 주문의 전달하는 날과 사람(:func:`as_delivery_rows.read_handed`).

    Returns:
        줄 목록(``home_view`` = ``'remake'`` · ``'asvisit'``, ``build_day`` = 그 줄의 날). 그 뒤는 '날짜 미정' 줄(``as_nodate``, 최근 주문부터) · 영업/택배 줄(``as_delivery``).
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
            + [row for _d, _i, row in sorted(asses, key=lambda x: x[:2])] + nodates
            + _delivery_rows(orders, handed or {}, stood, today, lang))


def read_revisit_rows(db: Any, user: Any, today: datetime.date, *, partner_org: str = "", lang: str = KO) -> list[dict[str, Any]]:
    """후보 읽기 + 줄 만들기 — 첫 화면 라우트가 날짜 · 도면 카드 탭에서만 부른다(쿼리 +1 — 일정 줄은 같은 쿼리에 붙여 읽는다; AS 줄이 있으면 사무실 AS 도면 +1)."""
    orders = revisit_candidates(db, user, today, partner_org=partner_org)
    rows = build_revisit_rows(orders, today, lang=lang, handed=read_handed(db, user, orders))
    as_ids = sorted({r["id"] for r in rows if r["home_view"] == AS_VIEW})
    if as_ids:  # 사무실이 올린 AS 도면 — AS 줄이 있을 때만 한 번(쿼리 +1)
        office = office_as_drawings(db, as_ids)
        sd_by_id = {o.id: o.structured_data for o in orders}
        for r in rows:
            if r["home_view"] == AS_VIEW:
                r["dw"] = as_drawing(sd_by_id.get(r["id"]), office.get(r["id"]))
    return rows
