"""폰 시공 탭 첫 화면 읽기 모델 — 주간 띠 · 오늘 진행 고리 · 고른 날 시간순 카드 · 다음 일정.

설계서: 2026-12-09 시공팀 모바일 "시공" 화면 새 디자인 §1 · §3 S1 · S4 · §6. 읽기만 한다(쓰기 없음).

태블릿 첫 화면(``tablet_first``)과 같은 범위 · 같은 줄을 쓴다 — 주문 조건 ``scope_conditions``, 그날 줄
``fetch_day_orders``, 시간 글 ``_time_fields``, 줄 칸 ``build_row_view``. 시공일이 잡힌 집은 단계와 상관없이 들고
단계 ``production``(생산중)으로 보인다(시공 시작을 못 누르게 하는 표시용).

쿼리는 많아야 넷이다.

* **주간 수(늘 1번)**: 고른 날이 든 주(월 ~ 일) 7일의 날짜마다 집 수와 그 가운데 끝난 집 수. 구조 자료(JSONB)를
  읽지 않는다. 끝남 = 시공 줄이고 주문 단계가 완료 쪽(``CONSTRUCTION_DONE_STAGE_CODES``).
* **고른 날 줄(그날 집이 있을 때만 1번)**: ``fetch_day_orders`` 로 ``DAY_ROWS_LIMIT`` 까지.
* **다음 일정(고른 날 뒤 그 주 안에 집이 없을 때만 1번)**: 그 주 일요일 뒤 가장 가까운 날과 그날 집 수.
* **'내 일정'에서 안 가는 날 빼기(시공팀 · mine 이고 그 주에 집이 있을 때만 1번)**: ``_drop_other_days``.

끝남을 세는 법이 둘이다. 주간 띠는 주문 단계만 본다(SQL). 고른 날은 줄을 읽었으니 나눠 시공 집의
"그날 몫 끝남"(그날 제품이 모두 '시공 끝')까지 끝남으로 센다 — 고른 날 띠 칸도 이 값으로 맞춘다.
"""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import and_, case, distinct, func, select, union_all

from foms.services.common.business_calendar import get_holidays_kr
from foms.services.orders.as_late_day import is_as_day_after_construction
from foms.areas.construction_home.service.split_visit import attach_split
from foms.services.install_checklist.views import attach_lists
from foms.services.construction.as_visit_drawings import attach_as_drawings
from foms.services.construction.undo_screen import attach_undo
from foms.services.production.inspect_photo_field import attach_card_photos
from foms.services.orders.remake_state import card_view as remake_card_view, enabled as remake_enabled
from foms.services.construction.tablet_first import (
    _day_pairs,
    _time_fields,
    build_row_view,
    DAY_ROWS_CAP,
    WAIT_LABELS,
    fetch_day_orders,
    parse_day,
    row_is_wish,
    schedule_kinds,
    scope_conditions,
)
from foms.services.construction_read_model import CONSTRUCTION_DONE_STAGE_CODES
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.as_cycle_service import AS_COMPLETED, current_cycle, cycle_status
from foms.services.orders.as_open_label import open_as_label
from foms.services.orders.construction_dates import attach_remaining_construction_notes
from foms.services.orders.item_construction_view import annotate_split_rows, done_item_uids
from foms.services.orders.schedule_row_kind import kind_pair_case
from foms.services.partners.schedule_request import REQUEST_DATE_EXPR, partner_request_after
from foms.services.orders.structured_item_uid import item_uid_of
from foms.services.shipment.packing_factory import packing_glance
from foms.services.shipment.item_workers import split_outsource
from foms.services.erp_shipment_settings import current_separate_map
from foms.services.shipment.phone_rows import day_worker_names
from foms.services.construction.day_absent import absent_pairs
from models import Order, OrderScheduleDate

__all__ = [
    "AFTER_PHOTOS_REQUIRED",
    "COMPACT_OVER",
    "DAY_ROWS_LIMIT",
    "PHASE_LABELS",
    "build_day_cards",
    "build_phone_home",
    "count_week",
    "date_label",
    "find_next_day",
    "week_dates",
]

#: 하루 집이 이보다 많으면 작은 줄로 그린다(관리자 · 영업이 폰으로 열 때).
COMPACT_OVER = 7
#: 고른 날 카드 상한 — 넘으면 ``more`` 를 켜고 남은 수를 ``hidden`` 에 싣는다.
DAY_ROWS_LIMIT = 60
#: 완료 창 문지기와 같은 조건(시공 후 사진 2장 + 서명 — ``api/construction/orders.py`` ``_evidence_gate_missing``).
AFTER_PHOTOS_REQUIRED = 2
#: 카드 단계 열쇠 → 배지 글. 열쇠는 CSS 배지(.fld-badge--wait/--doing/--done)와 고리 조각 이름에 그대로 쓴다.
PHASE_LABELS: dict[str, str] = {"wait": "시공대기", "doing": "시공중", "done": "시공완료", "production": "생산중"}
_STAGE_TO_PHASE = {"시공중": "doing", "시공완료": "done", "생산중": "production"}
_WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")
#: 고리 조각 사이 틈(pathLength 100 기준).
_RING_GAP = 4


def date_label(day: str) -> str:
    """``2026-12-09`` → ``12월 9일(수)``."""
    d = datetime.date.fromisoformat(day)
    return f"{d.month}월 {d.day}일({_WEEKDAYS[d.weekday()]})"


def week_dates(day: datetime.date) -> list[str]:
    """그 날이 든 주의 월요일부터 일요일까지 7일."""
    monday = day - datetime.timedelta(days=day.weekday())
    return [(monday + datetime.timedelta(days=i)).isoformat() for i in range(7)]


def count_week(db: Any, conds: list[Any], days: list[str]) -> dict[str, dict[str, int]]:
    """날짜마다 ``{'total', 'done'}`` — 쿼리 1번(구조 자료를 읽지 않는다).

    집 세기는 ``count_houses_by_date`` 와 같은 (주문, 날짜) 묶음이다. 끝남은 시공 줄(AS 방문 줄만인 집은 늘 남음)이고
    주문 단계가 완료 쪽일 때.
    """
    if not days:
        return {}
    pairs = _day_pairs(sorted(set(days)), with_kinds=True)
    done_id = case((and_(Order.erp_stage_code.in_(CONSTRUCTION_DONE_STAGE_CODES), pairs.c.has_cons == 1), Order.id))
    stmt = (
        select(pairs.c.day, func.count(distinct(Order.id)), func.count(distinct(done_id)))
        .select_from(pairs)
        .join(Order, Order.id == pairs.c.oid)
        .where(*conds)
        .group_by(pairs.c.day)
    )
    return {str(d): {"total": int(n), "done": int(k)} for d, n, k in db.execute(stmt).all()}


def find_next_day(db: Any, conds: list[Any], after: str) -> tuple[str | None, int]:
    """``after`` 뒤 집이 있는 가장 가까운 날과 그날 집 수 — 쿼리 1번. 없으면 ``(None, 0)``.

    일정 줄이 있는 날과 협력사 희망일(우리 시공일이 아직 없는 주문)을 한데 묶어 가장 가까운 날을 고른다."""
    dated = (
        select(OrderScheduleDate.date.label("day"), Order.id.label("oid"))
        .join(Order, Order.id == OrderScheduleDate.order_id)
        .where(OrderScheduleDate.kind.in_(schedule_kinds()), OrderScheduleDate.date > after,
               kind_pair_case(OrderScheduleDate.kind, Order, remake=remake_enabled()), *conds)
    )
    wish = select(REQUEST_DATE_EXPR.label("day"), Order.id.label("oid")).where(partner_request_after(after), *conds)
    both = union_all(dated, wish).subquery()
    stmt = (
        select(both.c.day, func.count(distinct(both.c.oid)))
        .group_by(both.c.day)
        .order_by(both.c.day.asc())
        .limit(1)
    )
    row = db.execute(stmt).first()
    return (str(row[0]), int(row[1])) if row else (None, 0)


def _evidence(sd: dict) -> dict:
    cons = sd.get("construction") if isinstance(sd.get("construction"), dict) else {}
    ev = cons.get("evidence")
    return ev if isinstance(ev, dict) else {}


def _day_items_done(row: Any, sd: dict) -> bool:
    """나눠 시공 집의 그날 몫이 끝났나 — 그날 제품이 하나 이상이고 모두 '시공 끝' 기록이 있다."""
    done = done_item_uids(sd)
    if not done:
        return False
    items = [it for it in (getattr(row, "shipment_visible_items", None) or []) if isinstance(it, dict)]
    return bool(items) and all(item_uid_of(it) in done for it in items)


def as_cycle_completed(sd: dict) -> bool:
    """지금 AS 건이 끝났나(COMPLETED). AS 건이 없거나 열려 있으면 거짓."""
    return cycle_status(current_cycle(sd or {})) == AS_COMPLETED


def _raw_card(row: Any) -> dict:
    """카드 하나의 값 — ``build_row_view`` 칸 전부 + 폰 카드 칸. 단계는 ``build_day_cards`` 가 마저 정한다.

    AS 접수 여부는 그날 줄을 읽을 때 함께 온 주문 칸(``as_received_date``)에서 꺼낸다(쿼리를 더 내지 않는다).
    ``packing_split`` = 공장 꼴 주문(2공장 장이 섞임 — ``packing_glance``)이라 포장 단추가 공장마다 시트를 연다.
    """
    sd = row.structured_data if isinstance(getattr(row, "structured_data", None), dict) else {}
    view = build_row_view(row)
    ev = _evidence(sd)
    after = len(ev.get("after") or [])
    signed = bool(ev.get("signature_att_id"))
    missing = (["after"] if after < AFTER_PHOTOS_REQUIRED else []) + ([] if signed else ["signature"])
    # 외주 시공 이름은 우리 인원으로 세지 않고 끝에 따로 적는다(사장님 2026-12-11 '따로 표시').
    # 이틀 시공 집은 그날 품목 시공자만 적는다(사장님 2026-12-11 '그날 사람만' — 출고 목록 줄과 같은 규칙).
    sep_map = current_separate_map()
    day_names = day_worker_names(row, getattr(row, "shipment_visible_items", None), sep_map)
    workers, outsource = split_outsource(day_names, sep_map)
    customer = (sd.get("parties") or {}).get("customer") or {}
    phone = str(customer.get("phone") or getattr(row, "phone", "") or "").strip()
    as_label = open_as_label(sd)
    return {
        **view,
        "phone": phone if phone and phone != "-" else "",
        "workers": workers,
        "worker_count": len(workers),
        "outsource_workers": outsource,
        "photos_after": after,
        "photos_before": len(ev.get("before") or []),
        "photos_after_left": max(0, AFTER_PHOTOS_REQUIRED - after),
        "signed": signed,
        "evidence_missing": missing,
        "evidence_ready": not missing,
        "map_query": view["address"].strip(),
        "day_label": date_label(row.day) if getattr(row, "day", "") else "",
        "as_received_done": bool(str(getattr(row, "as_received_date", None) or "").strip()),
        # 지금 AS 건이 열려 있나(접수 · 진행) — 열린 AS 에는 다시 접수할 수 없다(서버 409). 단추가 창을 열기 전에 알린다.
        "as_open": as_label != "",
        # 열린 AS 를 카드 띠로 따로 적는다(사장님 2026-12-21 "as접수인데 따로 표기해줘야지").
        "as_label": as_label,
        # AS 건이 끝났나 — AS 방문 카드는 [AS 처리 완료] 대신 'AS 완료' 배지를 단다(사장님 2026-12-22 "AS 건도 시공탭에서 완료").
        # AS 건이 아예 없는 AS 방문은 열린 것으로 본다(현장 상세 build_as_done_view 와 같은 기준).
        "as_completed": as_cycle_completed(sd),
        "packing_split": bool(packing_glance(sd)),
        "remake": remake_card_view(sd),   # 열린 재시공 건(회차 · 상태 · 재방문 날 · 장 이름), 없으면 None
        "day_done": False,
        "structured_data": sd,
        "_day_items_done": _day_items_done(row, sd),
    }


def _mark_as_day(card: dict, day: str) -> None:
    """시공을 마친 뒤 AS 로 다시 가는 날 카드를 'AS 방문'으로 바꾼다(운영 #6187, 사장님 2026-12-22).

    시공 줄로 잡힌 날이라 '시공완료' 카드로 뜨면 AS 를 끝낼 단추가 없다. 재시공 재방문 날은 재방문 카드가 맡는다.
    """
    remake = card.get("remake") or {}
    if card.get("stage") != "시공완료" or str(remake.get("visit_date") or "")[:10] == day:
        return
    if is_as_day_after_construction(card.get("structured_data"), day):
        card.update(stage="AS 방문", as_visit=True, done=False, units=0.0)


def _settle_phase(card: dict) -> None:
    """``annotate_split_rows`` 뒤 표시 단계를 단계 열쇠로 — 그날 몫이 끝난 나눠 시공 집은 완료로 센다."""
    stage = card.get("stage") or ""
    if stage == "AS 방문":
        phase = "wait"
    elif stage in WAIT_LABELS:
        phase = "production"  # 도면이 아직 공장에 안 넘어간 집 — 생산 집처럼 시작을 막는다(새 단계 열쇠는 만들지 않는다)
    else:
        phase = _STAGE_TO_PHASE.get(stage, "wait")
    day_done = card.pop("_day_items_done", False) and phase != "done" and stage != "AS 방문"
    if day_done:
        phase = "done"
    card["day_done"] = bool(day_done)
    card["phase"] = phase
    card["phase_label"] = stage if stage == "AS 방문" or stage in WAIT_LABELS else PHASE_LABELS[phase]
    card["start_blocked"] = phase == "production"
    card["is_now"] = phase == "doing"
    card.pop("structured_data", None)


def build_day_cards(rows: list[Any], *, day: str, today: datetime.date | None = None) -> list[dict]:
    """그날 줄(``fetch_day_orders`` 결과) → 시간순 카드 목록. 쿼리 없음.

    시간순 = 시각 글 → 오전 → 오후 → 종일 → 미정, 같으면 주문 번호. 나눠 시공 표시(``annotate_split_rows`` —
    생산 단계 집의 표시 단계 · ``stage_text`` · 완료 창이 고를 날 ``item_done_visit_date``)와 [시공 완료] 확인 창의
    "남은 시공" 한 줄(``remaining_construction_note``)을 단 뒤 단계 열쇠를 정한다. 두 값은 옛 목록 카드와 같은 이름이다
    (완료 준비 시트가 카드 뿌리의 ``data-visit-date`` · ``data-remaining-construction`` 으로 읽는다). 단계를 정하면서
    구조 자료를 지우므로 그 앞에서 단다. ``today`` 는 시험용(기본 ``get_today_kst()``).
    """
    ordered = sorted(rows, key=lambda r: (_time_fields(r.structured_data if isinstance(r.structured_data, dict) else {}, row_is_wish(r))[2], r.id))
    cards = [_raw_card(r) for r in ordered]
    annotate_split_rows(cards, visit_date=day)
    attach_remaining_construction_notes(cards, today=today)
    for card in cards:
        _mark_as_day(card, day)
        _settle_phase(card)
    return cards


def _ring(counts: dict[str, int], total: int) -> dict:
    """고리 숫자와 SVG 조각(pathLength 100) — 조각은 끝남 · 시공중 · 대기 · 생산중 순, 수가 0 인 조각은 뺀다."""
    order = ("done", "doing", "wait", "production")
    live = [(k, counts.get(k, 0)) for k in order if counts.get(k, 0) > 0]
    gap = _RING_GAP if len(live) > 1 else 0
    segments, start = [], 0.0
    for key, n in live:
        share = 100.0 * n / total if total else 0.0
        length = max(share - gap, 0.5)
        segments.append({"phase": key, "dash": f"{length:g} {100 - length:g}", "offset": f"{-(start + gap / 2):g}"})
        start += share
    return {"total": total, "done": counts.get("done", 0), "doing": counts.get("doing", 0),
            "wait": counts.get("wait", 0), "production": counts.get("production", 0),
            "split_done": counts.get("split_done", 0),
            "percent": round(100 * counts.get("done", 0) / total) if total else 0, "segments": segments}


def _drop_other_days(db: Any, conds: list[Any], days: list[str], week: dict, user: Any) -> set[tuple[int, str]]:
    """'내 일정'에서 그 사람이 안 가는 날의 집을 뺀다(이틀 시공 주문 — 사장님 2026-12-11, ``absent_pairs``).

    그 주 줄을 한 번 읽어(쿼리 1번 — 고른 날 줄 읽기와 같은 꼴) 뺄 (주문, 날짜) 짝을 모으고 주간 수에서 덜어 낸다.
    줄이 상한에 닿으면 수는 건드리지 않고 고른 날 카드만 거른다.
    """
    rows = fetch_day_orders(db, conds, days, cap=DAY_ROWS_CAP)
    drop = absent_pairs(rows, user=user, mine_only=True)
    if len(rows) >= DAY_ROWS_CAP:
        return drop
    for r in rows:
        if (r.order.id, r.day) not in drop or r.day not in week:
            continue
        c = week[r.day]
        c["total"] = max(0, c["total"] - 1)
        if r.order.erp_stage_code in CONSTRUCTION_DONE_STAGE_CODES and r.has_cons:  # count_week 과 같은 셈
            c["done"] = max(0, c["done"] - 1)
    return drop


def build_phone_home(db: Any, *, user: Any, mine_only: bool, partner_org: str = "", worker: str = "",
                     selected: str | None = None, today: datetime.date | None = None) -> dict:
    """폰 첫 화면 자료 한 묶음(쿼리 1 ~ 3번).

    Args:
        db: 세션. user: 로그인 사용자. mine_only: 라우트 판정(시공팀은 늘 True).
        partner_org: 협력사 칸('' = 전부). worker: 시공자 이름('' = 전체).
        selected: ``?date=``(틀리면 오늘). today: 시험용(기본 ``get_today_kst()``).
    """
    base = today or get_today_kst()
    today_iso = base.isoformat()
    sel = parse_day(selected) or today_iso
    sel_date = datetime.date.fromisoformat(sel)
    days = week_dates(sel_date)
    # 띠를 밀 때 옆 주가 따라 들어오게(시안 weekcal 가) 지난 주 · 다음 주 날짜까지 한 쿼리로 센다.
    span = (week_dates(sel_date - datetime.timedelta(days=7)) + days
            + week_dates(sel_date + datetime.timedelta(days=7)))
    conds = scope_conditions(user=user, mine_only=mine_only, partner_org=partner_org, worker=worker)
    week = count_week(db, conds, span)
    drop: set[tuple[int, str]] = set()
    if mine_only and user is not None and any(c["total"] for c in week.values()):
        drop = _drop_other_days(db, conds, span, week, user)
    total = week.get(sel, {}).get("total", 0)

    cards: list[dict] = []
    if total:
        rows = [r for r in fetch_day_orders(db, conds, [sel], cap=DAY_ROWS_LIMIT + len(drop))
                if (r.order.id, r.day) not in drop][:DAY_ROWS_LIMIT]
        cards = build_day_cards(rows, day=sel, today=base)
        attach_split(db, cards, rows, user=user, day=sel, today=base, photos_needed=AFTER_PHOTOS_REQUIRED)  # 분할시공 차수(쿼리 많아야 1번)
        attach_undo(cards, [r.order for r in rows], user, base)  # 마지막에 누른 처리의 취소 단추(쿼리 없음)
        attach_as_drawings(db, cards, rows)  # AS 방문 카드의 도면 단추 — AS 도면 장수(쿼리 많아야 1번)
        attach_card_photos(db, cards, rows, user)  # 공장 검수 사진 단추(쿼리 1번)
        attach_lists(cards, [r.order for r in rows], user, sel)  # 시공 체크리스트(쿼리 없음)
    more = total > len(cards)

    counts = {k: sum(1 for c in cards if c["phase"] == k) for k in PHASE_LABELS}
    counts["split_done"] = sum(1 for c in cards if c["day_done"])
    if more:  # 줄을 다 읽지 않았으면 고리는 SQL 수로(나눠 시공 몫은 셀 수 없다)
        done = week.get(sel, {}).get("done", 0)
        counts = {"done": done, "wait": total - done}
    elif total:
        week[sel] = {"total": total, "done": counts["done"]}  # 고른 날 띠 칸을 카드와 같은 수로

    holidays: set[str] = set()
    for year in {int(span[0][:4]), int(span[-1][:4])}:
        holidays |= get_holidays_kr(year)
    cells = []
    for d in span:
        c = week.get(d, {"total": 0, "done": 0})
        dd = datetime.date.fromisoformat(d)
        cells.append({"date": d, "day_num": dd.day, "weekday_label": _WEEKDAYS[dd.weekday()],
                      "total": c["total"], "done": c["done"], "remaining": c["total"] - c["done"],
                      "is_today": d == today_iso, "is_selected": d == sel,
                      "is_weekend": dd.weekday() >= 5, "is_holiday": d in holidays})
    strip = cells[7:14]

    next_date = next((d for d in days if d > sel and week.get(d, {}).get("total", 0) > 0), None)
    next_count = week.get(next_date, {}).get("total", 0) if next_date else 0
    if next_date is None:
        next_date, next_count = find_next_day(db, conds, days[-1])

    monday, sunday = datetime.date.fromisoformat(days[0]), datetime.date.fromisoformat(days[-1])
    this_monday = base - datetime.timedelta(days=base.weekday())
    week_label = {0: "이번 주", -7: "지난 주", 7: "다음 주"}.get((monday - this_monday).days, "")
    range_text = (f"{monday.month}월 {monday.day}일 ~ {sunday.day}일" if monday.month == sunday.month
                  else f"{monday.month}월 {monday.day}일 ~ {sunday.month}월 {sunday.day}일")
    return {
        "today": today_iso, "selected": sel, "selected_label": date_label(sel), "is_today": sel == today_iso,
        "week": {"days": strip, "pages": [cells[:7], strip, cells[14:]], "range_text": range_text,
                 "label": week_label,
                 # 주를 넘기면 같은 요일이 골라진다(시안 weekcal 가 — 고른 날 ± 7일).
                 "prev": (sel_date - datetime.timedelta(days=7)).isoformat(),
                 "next": (sel_date + datetime.timedelta(days=7)).isoformat()},
        "count": total, "cards": cards, "compact": total > COMPACT_OVER,
        "has_packing_split": any(c["packing_split"] for c in cards),  # 포장 공장 시트 자산을 실을지
        "more": more, "hidden": max(0, total - len(cards)), "limit": DAY_ROWS_LIMIT,
        "ring": _ring(counts, total) if sel == today_iso and total else None,
        "next": {"date": next_date, "label": date_label(next_date), "count": next_count} if next_date else None,
    }
