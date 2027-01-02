"""제품마다 '시공 끝' — 화면 쪽 판정(한 주문 여러 시공일 2단계, 설계서 6절).

설계: ``docs/specs/2026-11-21-item-construction-done_SPEC.md`` 6절 · 결정 N2 · N3 · N9.

자료 판정은 ``item_construction_done``(순수 함수)이 하고, 여기서는 그 결과를 화면 글 · 줄 표시로 바꾼다.
스위치(``is_item_construction_done_enabled``)가 꺼져 있거나 나눠 시공하는 주문이 아니면 모든 함수가
"바꿀 것 없음"(None · 빈 값 · 그대로)을 돌려준다 — 화면이 지금과 같다.

방문이 열려 있는지는 ``workflow.history`` 로 가른다: 마지막 "시공 시작" 줄 뒤에 방문을 닫는 줄 — "부분 시공 끝 …"
(``PARTIAL_VISIT_NOTE_PREFIX`` — [오늘 시공 끝], 설계서 4.2 ③) 또는 "시공 불가 …"(``FAIL_NOTE_PREFIX`` — 생산 단계
[시공 불가]가 방문만 닫는 "시공 불가 (단계 그대로) → …" 포함) — 이 있으면 방문은 닫혔다.
"""
from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Query

from foms.services.datetime_kst import get_today_kst
from foms.services.feature_flags import is_item_construction_done_enabled
from foms.services.orders.construction_dates import short_date_label
from foms.services.orders.item_construction_done import (
    DONE_KEY,
    done_map,
    is_partial_open,
    is_split_order,
    item_lines,
    remaining_lines,
)
# [오늘 시공 끝] 줄 머리말은 서버가 쓰는 곳 한 군데에서 가져온다(설계서 4.2 ③).
from foms.services.orders.construction_visit import PARTIAL_VISIT_NOTE_PREFIX
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy, team_has_capability
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.date_groups import date_done_map

__all__ = [
    "FAIL_NOTE_PREFIX",
    "PARTIAL_VISIT_NOTE_PREFIX",
    "SPLIT_PRODUCTION_NOTE",
    "SPLIT_PRODUCTION_STAGE_TEXT",
    "annotate_split_rows",
    "done_item_uids",
    "order_item_done_view",
    "partial_board_label",
    "partial_visit_closed",
    "production_split_listed",
    "split_production_candidate_ids",
    "is_started",
    "visit_day",
    "visit_open",
]

#: [시공 불가] 줄의 머리말 — 시공 단계 "시공 불가 → …", 생산 단계(방문만 닫음) "시공 불가 (단계 그대로) → …".
FAIL_NOTE_PREFIX = "시공 불가"
_START_NOTE = "시공 시작"
#: 취소 단추가 남기는 줄. 맨 뒤 처리부터 취소하므로 앞의 같은 줄 하나를 없던 일로 친다.
_START_UNDONE_NOTE = "시공 시작 취소"
_CLOSE_UNDONE_NOTES = frozenset({"오늘 시공 끝 취소", "시공 불가 취소"})
PRODUCTION_STAGE_CODES = ("PRODUCTION", "생산")
#: [되돌리기]가 열리는 주 단계(``read_main_stage`` 값) — 서버 되돌리기와 같은 조건(결정 N9).
_UNDO_MAIN_STAGES = ("PRODUCTION", "CONSTRUCTION")
#: 되돌리기 권한 정책 칸 이름(E1 이 ``POLICY_REGISTRY`` 에 둔다). 칸이 없으면 손 판정으로 떨어진다.
UNDO_POLICY_NAME = "ITEM_CONSTRUCTION_DONE_UNDO"
SPLIT_PRODUCTION_STAGE_TEXT = "생산 · 부분 시공"
SPLIT_PRODUCTION_NOTE = "생산 중 — 먼저 시공하는 제품만 기록해요"


def _sd(structured_data: Any) -> dict:
    return structured_data if isinstance(structured_data, dict) else {}


def _label(day: Any) -> str:
    try:
        return short_date_label(str(day)[:10])
    except (TypeError, ValueError):
        return ""


def _last_note_indexes(sd: dict) -> tuple[int, int]:
    """(마지막 "시공 시작" 줄 위치, 마지막 방문 닫는 줄["부분 시공 끝" · "시공 불가"] 위치). 취소한 줄은 세지 않는다. 없으면 -1."""
    workflow = sd.get("workflow")
    history = workflow.get("history") if isinstance(workflow, dict) else None
    starts: list[int] = []
    closes: list[int] = []
    for index, entry in enumerate(history if isinstance(history, list) else []):
        if not isinstance(entry, dict):
            continue
        note = str(entry.get("note") or "").strip()
        if note == _START_UNDONE_NOTE:
            del starts[-1:]
        elif note in _CLOSE_UNDONE_NOTES:
            del closes[-1:]
        elif note == _START_NOTE:
            starts.append(index)
        elif note.startswith((PARTIAL_VISIT_NOTE_PREFIX, FAIL_NOTE_PREFIX)):
            closes.append(index)
    return starts[-1] if starts else -1, closes[-1] if closes else -1


def is_started(structured_data: Any) -> bool:
    """취소하지 않은 "시공 시작" 줄이 있다."""
    return _last_note_indexes(_sd(structured_data))[0] >= 0


def partial_visit_closed(structured_data: Any) -> bool:
    """나눠 시공 주문에서 마지막 "시공 시작" 뒤에 방문 닫는 줄이 있다 — 다음 방문은 [시공 시작]부터다.

    스위치가 꺼져 있거나 나눠 시공이 아니면 늘 False(지금과 같다 — 시공 단계 보통 주문의 [시공 불가]
    "현장 문제"는 단계가 시공에 남지만 지금 표시 그대로 둔다).
    """
    sd = _sd(structured_data)
    start, partial = _last_note_indexes(sd)
    return partial > start and is_item_construction_done_enabled() and is_split_order(sd)


def visit_open(structured_data: Any) -> bool:
    """"시공 시작" 줄이 있고, 그 뒤에 [오늘 시공 끝] 줄이 없다."""
    start, partial = _last_note_indexes(_sd(structured_data))
    return start >= 0 and start > partial


def _remaining_dates_text(sd: dict) -> str:
    days = sorted({line.last_date for line in remaining_lines(sd) if line.last_date})
    return " · ".join(label for label in (_label(d) for d in days) if label)


def partial_board_label(structured_data: Any) -> Optional[str]:
    """상태 글 — 방문이 열려 있지 않고 부분 시공 중이면 "부분 시공 · 남은 11/17". 아니면 None(지금 글 그대로)."""
    sd = _sd(structured_data)
    if not is_item_construction_done_enabled() or not is_partial_open(sd) or visit_open(sd):
        return None
    dates = _remaining_dates_text(sd)
    return f"부분 시공 · 남은 {dates}" if dates else "부분 시공"


def done_item_uids(structured_data: Any) -> set[str]:
    """'시공 끝' 기록이 있는 (취소 안 된) 제품 uid. 스위치가 꺼져 있으면 빈 집합."""
    if not is_item_construction_done_enabled():
        return set()
    return {line.uid for line in item_lines(structured_data) if line.is_done and line.uid}


def _is_production(order: Any) -> bool:
    return str(getattr(order, "erp_stage_code", "") or "").strip().upper() in PRODUCTION_STAGE_CODES


def production_split_listed(order: Any, structured_data: Any, today_iso: Optional[str] = None) -> bool:
    """PC · 폰 시공 목록에 생산 단계 주문을 넣을지 — 나눠 시공 · 남은 제품 있음 · 남은 제품 시공일이 오늘 이후."""
    if not _is_production(order) or not is_item_construction_done_enabled():
        return False
    sd = _sd(structured_data)
    if not is_split_order(sd):
        return False
    today = today_iso or get_today_kst().isoformat()
    return any(line.last_date and line.last_date >= today for line in remaining_lines(sd))


def split_production_candidate_ids(base_query: Query, today_iso: Optional[str] = None) -> list[int]:
    """시공 목록에 더할 생산 단계 주문 번호(쿼리 1번). 스위치가 꺼져 있으면 쿼리 없이 빈 목록.

    SQL 로 먼저 좁힌다: 생산 단계 + 시공일 줄(``order_schedule_dates``)이 두 날 이상이고 가장 늦은 날이 오늘 이후
    (나눠 시공하는 주문은 제품마다 마지막 날이 달라 시공일이 늘 둘 이상이다). 그 뒤 실은 줄(제품 · 일정 · 기록 칸만)에
    ``production_split_listed`` 를 건다 — 목록 쪽 수 세기 · 쪽 나누기가 그대로 맞는다.
    """
    if not is_item_construction_done_enabled():
        return []
    from models import Order, OrderScheduleDate  # 순환 import 피함(모델 → 서비스)

    today = today_iso or get_today_kst().isoformat()
    multi_day = (
        select(OrderScheduleDate.order_id)
        .where(OrderScheduleDate.kind == "construction")
        .group_by(OrderScheduleDate.order_id)
        .having(func.count(func.distinct(OrderScheduleDate.date)) >= 2, func.max(OrderScheduleDate.date) >= today)
    )
    sd_json = Order.structured_data
    rows = (
        base_query.order_by(None)
        .filter(Order.erp_stage_code.in_(PRODUCTION_STAGE_CODES), Order.id.in_(multi_day))
        .with_entities(Order.id, Order.erp_stage_code, sd_json["items"].label("items"),
                       sd_json["schedule"].label("schedule"), sd_json[DONE_KEY].label("done"))
        .all()
    )
    out = []
    for row in rows:
        sd = {"items": row.items, "schedule": row.schedule, DONE_KEY: row.done}
        if production_split_listed(row, sd, today):
            out.append(int(row.id))
    return out


#: 고른 날이 이보다 더 지난 날이면 오늘로 본다(지난 화면을 열어 둔 채 옛 날로 찍지 않게).
VISIT_DAY_LOOKBACK_DAYS = 13


def visit_day(chosen: Optional[str], today: Optional[datetime.date] = None) -> str:
    """완료 창이 쓸 그날 — min(고른 날, 오늘 KST). 못 읽거나 오늘-13일보다 이전이면 오늘.

    방문 날(visit_date)과 미리 체크 기준이 모두 이 날이다(앞날 줄을 열어 미리 끝으로 찍지 않는다).
    """
    base = today or get_today_kst()
    try:
        day = datetime.date.fromisoformat(str(chosen or "")[:10])
    except ValueError:
        return base.isoformat()
    if day > base or day < base - datetime.timedelta(days=VISIT_DAY_LOOKBACK_DAYS):
        return base.isoformat()
    return day.isoformat()


def split_production_note(sd: dict) -> str:
    """"생산 · 부분 시공" 줄의 안내 한 줄 — 생산 탭에서 그 날 제품 제작을 끝냈으면 "12/16 제품은 제작이 끝났어요"
    (나눠 시공 생산 설계서 2026-12-17 §4 '시공 쪽이 읽는 법'). 끝낸 날이 없으면 지금 글(``SPLIT_PRODUCTION_NOTE``) 그대로."""

    days = sorted(day for day, entry in date_done_map(sd).items() if entry)
    if not days:
        return SPLIT_PRODUCTION_NOTE
    labels = " · ".join(f"{int(day[5:7])}/{int(day[8:10])}" for day in days)
    return f"{labels} 제품은 제작이 끝났어요"


def annotate_split_rows(rows: list[dict], *, visit_date: Optional[str] = None) -> None:
    """시공 목록 · 태블릿 줄 DTO 에 나눠 시공 표시를 단다(나눠 시공하는 주문 줄만 — 그 밖 줄은 손대지 않는다).

    * 생산 단계 줄(``stage == '생산중'``)에 남은 제품이 있으면 시공 단계처럼 단추가 그려지게 ``stage`` 를
      '시공중'(방문 열림) · '시공대기'(닫힘)로 바꾸고, 글은 ``stage_text`` "생산 · 부분 시공", 상세 한 줄
      ``split_production_note``. 생산 안내(``tablet_note``)는 뺀다(같은 말 한 번).
    * 시공 단계 줄은 상태 글만 ``partial_board_label`` 로(방문이 닫힌 부분 시공 중).
    * 완료 창이 "오늘 끝낸 제품"을 고를 날(``visit_day`` — 고른 날과 오늘 중 이른 날)을 줄에 싣는다.
    """
    if not rows or not is_item_construction_done_enabled():
        return
    day = visit_day(visit_date)
    for row in rows:
        sd = _sd(row.get("structured_data"))
        if not is_split_order(sd):
            continue
        row["item_done_visit_date"] = day
        if row.get("stage") == "생산중":
            if not remaining_lines(sd):
                continue
            # 화면 줄 DTO 의 표시 단계(단추를 고르는 열쇠)일 뿐 — 주문 단계(workflow.stage)는 그대로다(결정 N3).
            row.update({"stage": "시공중" if visit_open(sd) else "시공대기",
                        "stage_text": SPLIT_PRODUCTION_STAGE_TEXT, "split_production_note": split_production_note(sd)})
            row.pop("tablet_note", None)
            continue
        label = partial_board_label(sd) if row.get("stage") in ("시공대기", "시공중") else None
        if label:
            row["stage_text"] = label


def user_may_undo_item_done(user: Any) -> bool:
    """[되돌리기]를 그릴 사람 — 서버 문지기와 같은 정책(``UNDO_POLICY_NAME``)으로 판정한다.

    정책 칸이 아직 없으면(통합 전) 같은 뜻의 손 판정: 관리자 · 매니저, 또는 CS 능력 팀(회계팀 별칭 포함) 직원.
    """
    if user is None:
        return False
    policy = POLICY_REGISTRY.get(UNDO_POLICY_NAME)
    if policy is not None:
        return bool(evaluate_policy(policy, user).allowed)
    role = str(getattr(user, "role", "") or "").upper()
    if role in ("ADMIN", "MANAGER"):
        return True
    return role == "STAFF" and team_has_capability(getattr(user, "team", None), ("CS",))


def order_item_done_view(order: Any, user: Any = None) -> Optional[dict]:
    """주문 화면 제품 줄 표시 — ``{'order_id', 'records': [{uid, name, label}], 'can_undo'}``. 표시할 것이 없으면 None.

    스위치 꺼짐 · 나눠 시공 아님 · '시공 끝' 기록 없음이면 None(화면이 지금과 같다). [되돌리기]는
    관리자 · 매니저 · CS 이고 주문이 생산 · 시공 단계일 때만(결정 N9 — 서버도 같은 조건으로 막는다).
    """
    if order is None or not is_item_construction_done_enabled():
        return None
    sd = _sd(getattr(order, "structured_data", None))
    if not done_map(sd) or not is_split_order(sd):
        return None
    records = []
    for line in item_lines(sd):
        if not line.is_done or not line.uid:
            continue
        label = _label((line.done or {}).get("date"))
        records.append({"uid": line.uid, "name": line.name, "label": f"{label} 시공 끝" if label else "시공 끝"})
    if not records:
        return None
    return {"order_id": int(order.id), "records": records,
            "can_undo": read_main_stage(order) in _UNDO_MAIN_STAGES and user_may_undo_item_done(user)}
