"""휴대폰 홈(오늘 갈 집 카드 · 이번 주 띠 · 고리 그림)을 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.construction_home.queries.phone_days import count_week, find_next_day
from foms.areas.construction_home.queries.tablet_days import fetch_day_orders, scope_conditions
from foms.areas.construction_home.schemas.days import DAY_ROWS_CAP, WEEKDAYS, parse_day
from foms.areas.construction_home.schemas.stages import CONSTRUCTION_DONE_STAGE_CODES, WAIT_LABELS
from foms.areas.construction_home.service.as_open_label import open_as_label
from foms.areas.construction_home.service.day_absent import absent_pairs
from foms.areas.construction_home.service.split_visit import attach_split
from foms.areas.construction_home.service.tablet_cells import time_fields
from foms.areas.construction_home.service.tablet_first import build_row_view, holidays_in, row_is_wish
from foms.areas.construction_home.service.undo_screen import attach_undo
from foms.services.install_checklist.views import attach_lists
from foms.services.construction.as_visit_drawings import attach_as_drawings
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import current_separate_map
from foms.services.orders.as_cycle_service import AS_COMPLETED, current_cycle, cycle_status
from foms.services.orders.as_late_day import is_as_day_after_construction
from foms.services.orders.construction_dates import attach_remaining_construction_notes
from foms.services.orders.item_construction_view import annotate_split_rows, done_item_uids
from foms.services.orders.remake_state import card_view as remake_card_view
from foms.services.orders.structured_item_uid import item_uid_of
from foms.services.production.inspect_photo_field import attach_card_photos
from foms.services.shipment.item_workers import split_outsource
from foms.services.shipment.packing_factory import packing_glance
from foms.services.shipment.phone_rows import day_worker_names

#: 하루 집이 이보다 많으면 작은 줄로 그린다(관리자 · 영업이 폰으로 열 때).
COMPACT_OVER = 7

#: 고른 날 카드 상한 — 넘으면 ``more`` 를 켜고 남은 수를 ``hidden`` 에 싣는다.
DAY_ROWS_LIMIT = 60

#: 완료 창 문지기와 같은 조건(시공 후 사진 2장 + 서명).
AFTER_PHOTOS_REQUIRED = 2

#: 카드 단계 열쇠 → 배지 글. 열쇠는 CSS 배지(.fld-badge--wait/--doing/--done)와 고리 조각 이름에 그대로 쓴다.
PHASE_LABELS: dict[str, str] = {"wait": "시공대기", "doing": "시공중", "done": "시공완료", "production": "생산중"}
_STAGE_TO_PHASE = {"시공중": "doing", "시공완료": "done", "생산중": "production"}

#: 고리 조각 사이 틈(pathLength 100 기준).
_RING_GAP = 4


def date_label(day: str) -> str:
    """``YYYY-MM-DD`` → ``몇 월 며칠(요일)`` 꼴."""
    d = datetime.date.fromisoformat(day)
    return f"{d.month}월 {d.day}일({WEEKDAYS[d.weekday()]})"


def week_dates(day: datetime.date) -> list[str]:
    """그 날이 든 주의 월요일부터 일요일까지 7일."""
    monday = day - datetime.timedelta(days=day.weekday())
    return [(monday + datetime.timedelta(days=i)).isoformat() for i in range(7)]


def _evidence(sd: dict) -> dict:
    """지금 시공 증빙(사진 · 서명 번호). 없으면 빈 사전."""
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
    # 외주 시공 이름은 우리 인원으로 세지 않고 끝에 따로 적는다.
    # 이틀 시공 집은 그날 품목 시공자만 적는다(출고 목록 줄과 같은 규칙).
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
        # 열린 AS 를 카드 띠로 따로 적는다.
        "as_label": as_label,
        # AS 건이 끝났나 — AS 방문 카드는 [AS 처리 완료] 대신 'AS 완료' 배지를 단다.
        # AS 건이 아예 없는 AS 방문은 열린 것으로 본다(현장 상세 build_as_done_view 와 같은 기준).
        "as_completed": as_cycle_completed(sd),
        "packing_split": bool(packing_glance(sd)),
        "remake": remake_card_view(sd),   # 열린 재시공 건(회차 · 상태 · 재방문 날 · 장 이름), 없으면 None
        "day_done": False,
        "structured_data": sd,
        "_day_items_done": _day_items_done(row, sd),
    }


def _mark_as_day(card: dict, day: str) -> None:
    """시공을 마친 뒤 AS 로 다시 가는 날 카드를 'AS 방문'으로 바꾼다.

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
    ordered = sorted(rows, key=lambda r: (time_fields(r.structured_data if isinstance(r.structured_data, dict) else {}, row_is_wish(r))[2], r.id))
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
    """'내 일정'에서 그 사람이 안 가는 날의 집을 뺀다(이틀 시공 주문, ``absent_pairs``).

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


def _shift(day: datetime.date, days: int) -> datetime.date:
    """``day`` 에서 ``days`` 일 옮긴 날."""
    return day + datetime.timedelta(days=days)


def _day_cards(db: Any, conds: list[Any], day: str, drop: set[tuple[int, str]], *, user: Any,
               today: datetime.date) -> list[dict]:
    """고른 날 카드(쿼리 1 ~ 3번) — 안 가는 집(``drop``)을 뺀 상한까지. 취소 단추 · AS 도면 · 검수 사진 단추를 붙인다."""
    rows = [r for r in fetch_day_orders(db, conds, [day], cap=DAY_ROWS_LIMIT + len(drop))
            if (r.order.id, r.day) not in drop][:DAY_ROWS_LIMIT]
    cards = build_day_cards(rows, day=day, today=today)
    attach_split(db, cards, rows, user=user, day=day, today=today, photos_needed=AFTER_PHOTOS_REQUIRED)
    attach_undo(cards, [r.order for r in rows], user, today)
    attach_as_drawings(db, cards, rows)
    attach_card_photos(db, cards, rows, user)
    attach_lists(cards, [r.order for r in rows], user, day)
    return cards


def _phase_counts(cards: list[dict]) -> dict[str, int]:
    """단계마다 카드 수와, 그날 몫이 끝난 나눠 시공 집 수(``split_done``)."""
    counts = {k: sum(1 for c in cards if c["phase"] == k) for k in PHASE_LABELS}
    counts["split_done"] = sum(1 for c in cards if c["day_done"])
    return counts


def _week_cells(span: list[str], week: dict, *, today: str, selected: str) -> list[dict]:
    """띠의 날짜 칸 — 그날 집 수 · 끝난 수 · 남은 수와 오늘 · 고른 날 · 주말 · 공휴일 표시."""
    holidays = holidays_in({int(span[0][:4]), int(span[-1][:4])})
    cells = []
    for d in span:
        c = week.get(d, {"total": 0, "done": 0})
        dd = datetime.date.fromisoformat(d)
        cells.append({"date": d, "day_num": dd.day, "weekday_label": WEEKDAYS[dd.weekday()],
                      "total": c["total"], "done": c["done"], "remaining": c["total"] - c["done"],
                      "is_today": d == today, "is_selected": d == selected,
                      "is_weekend": dd.weekday() >= 5, "is_holiday": d in holidays})
    return cells


def _week_view(cells: list[dict], sel_date: datetime.date, base: datetime.date) -> dict:
    """주간 띠의 값 — 칸(지난 주 · 고른 주 · 다음 주), 기간 글, '이번 주' 같은 이름, 앞뒤 주로 넘길 날(같은 요일)."""
    monday = _shift(sel_date, -sel_date.weekday())
    sunday = _shift(monday, 6)
    label = {0: "이번 주", -7: "지난 주", 7: "다음 주"}.get((monday - _shift(base, -base.weekday())).days, "")
    end = f"{sunday.day}일" if monday.month == sunday.month else f"{sunday.month}월 {sunday.day}일"
    return {"days": cells[7:14], "pages": [cells[:7], cells[7:14], cells[14:]],
            "range_text": f"{monday.month}월 {monday.day}일 ~ {end}", "label": label,
            "prev": _shift(sel_date, -7).isoformat(), "next": _shift(sel_date, 7).isoformat()}


def _next_day(db: Any, conds: list[Any], days: list[str], selected: str, week: dict) -> dict | None:
    """고른 날 뒤 집이 있는 가장 가까운 날 — 그 주(``days``) 안에서 찾고, 없을 때만 그 뒤를 읽는다(쿼리 1번)."""
    day = next((d for d in days if d > selected and week.get(d, {}).get("total", 0) > 0), None)
    count = week[day]["total"] if day else 0
    if day is None:
        day, count = find_next_day(db, conds, days[-1])
    return {"date": day, "label": date_label(day), "count": count} if day else None


def build_phone_home(db: Any, *, user: Any, mine_only: bool, partner_org: str = "", worker: str = "",
                     selected: str | None = None, today: datetime.date | None = None) -> dict:
    """폰 첫 화면 자료 한 묶음.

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
    # 띠를 밀 때 옆 주가 따라 들어오게 지난 주 · 다음 주 날짜까지 한 쿼리로 센다.
    span = week_dates(_shift(sel_date, -7)) + days + week_dates(_shift(sel_date, 7))
    conds = scope_conditions(user=user, mine_only=mine_only, partner_org=partner_org, worker=worker)
    week = count_week(db, conds, span)
    drop: set[tuple[int, str]] = set()
    if mine_only and user is not None and any(c["total"] for c in week.values()):
        drop = _drop_other_days(db, conds, span, week, user)
    total = week.get(sel, {}).get("total", 0)

    cards = _day_cards(db, conds, sel, drop, user=user, today=base) if total else []
    more = total > len(cards)
    counts = _phase_counts(cards)
    if more:  # 줄을 다 읽지 않았으면 고리는 SQL 수로(나눠 시공 몫은 셀 수 없다)
        done = week[sel]["done"]
        counts = {"done": done, "wait": total - done}
    elif total:
        week[sel] = {"total": total, "done": counts["done"]}  # 고른 날 띠 칸을 카드와 같은 수로

    cells = _week_cells(span, week, today=today_iso, selected=sel)
    return {
        "today": today_iso, "selected": sel, "selected_label": date_label(sel), "is_today": sel == today_iso,
        "week": _week_view(cells, sel_date, base),
        "count": total, "cards": cards, "compact": total > COMPACT_OVER,
        "has_packing_split": any(c["packing_split"] for c in cards),  # 포장 공장 시트 자산을 실을지
        "more": more, "hidden": max(0, total - len(cards)), "limit": DAY_ROWS_LIMIT,
        "ring": _ring(counts, total) if sel == today_iso and total else None,
        "next": _next_day(db, conds, days, sel, week),
    }
