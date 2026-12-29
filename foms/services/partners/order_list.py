"""PARTNER-FOMS 3-2: 협력사 주문 목록 — 우리 ERP 대시보드 모양(프로세스 맵 · 필터 줄 · 작업 큐).

스펙 docs/specs/2026-10-19-partner-foms-mode_SPEC.md §3.2.

* 프로세스 맵은 협력사 쉬운 단계 7칸이다(:data:`PARTNER_PIPELINE`). "도면 확인 대기"가 협력사 차례다.
* 필터: 검색(고객 · 연락처 · 주소 · 주문 번호) · 단계 · 담당 · 내 차례만 · 내 담당.
* 자기 회사의 운영 주문만 읽는다(삭제 · 초안 제외). structured_data 는 두 곳만 읽는다.
  고객컨펌 단계의 도면 확정 여부(PARTNER-FOMS 6 §1-9), 그리고 화면에 그리는 "도면 작업 중"
  주문의 저장·전달 도면 그림(시트 JSON 전체는 싣지 않는다). 나머지는 평면 칸.
"""
from __future__ import annotations

import re
from typing import Any

from sqlalchemy import or_

from foms.services.auth.partner_scope import partner_drawing_status
from foms.services.datetime_kst import get_today_kst
from foms.services.order_hold.partner_listing import (
    CHECK_SORT,
    count_holds,
    hold_columns,
    hold_filter,
    in_check_order,
    is_shown,
    partner_hold_row,
    product_names,
)
from foms.services.partners.drawing_list_thumbs import attach_saved_drawing_thumbs
from foms.services.partners.list_view import DEFAULT_SORT, decorate_rows, sort_rows
from foms.services.partners.turn_board import build_turn_board
from foms.services.partners.orders import partner_stage_label
from foms.services.partners.schedule_request import pending_request_texts
from models import Order, OrderAssignment

PARTNER_PIPELINE = ("실측 예정", "도면 작업 중", "도면 확인 대기", "생산 중", "시공 예정", "완료", "AS 진행 중")
TURN_LABEL = "도면 확인 대기"
AFTERCARE_LABELS = ("완료", "AS 진행 중")
# 진행 막대 칸(주문 화면 진행 단계 6칸과 같은 순서). AS 는 끝 칸.
_STEP_OF_LABEL = {label: min(i, 5) for i, label in enumerate(PARTNER_PIPELINE)}
_WORK = {
    "실측 예정": "실측을 마치면 주문 화면에서 \"실측 끝 · 도면 요청\"을 눌러 주세요",
    "도면 작업 중": "저희 도면팀이 도면을 그리고 있습니다",
    "도면 확인 대기": "고객과 도면을 확인한 뒤 승인 또는 수정 요청",
    "생산 중": "공장에서 만들고 있습니다",
    # 눌러서 들어가면 완공 · AS 탭이 바로 열린다(order_rows.html #completion — 사용자 2026-11-13 "어디서 보냐").
    "완료": "끝났습니다 · 눌러서 완공 사진 · AS 접수",
    "AS 진행 중": "저희 AS 팀이 처리하고 있습니다 · 눌러서 AS 내역",
}
# 수정 요청 뒤(RETURNED) — 협력사 버튼이 없는 동안 무엇을 기다리는지(운영 #5888, 2026-10-30).
REVISION_WORK = "수정 요청을 받아 저희 도면팀이 도면을 고치고 있습니다"
REVISION_BADGE = "도면 수정 중"
# 제작을 요청한 뒤(APPROVED) — 저희 도면팀이 최종 도면을 올리고 생산으로 넘길 때까지.
FINAL_WORK = "제작 요청을 받아 저희 도면팀이 최종 도면을 올리고 있습니다"
FINAL_BADGE = "최종 도면 작업 중"
_WAIT_BADGE = {"RETURNED": REVISION_BADGE, "APPROVED": FINAL_BADGE}
_WAIT_WORK = {"RETURNED": REVISION_WORK, "APPROVED": FINAL_WORK}


AS_DONE_BADGE = "AS 완료"


def as_finished(stage_code: Any, as_axis_status: Any, as_completed_date: Any) -> bool:
    """AS 를 한 번 이상 끝낸 주문인가 — AS 축 완료 · AS 완료 단계 · AS 완료일 중 하나(옛 주문은 칸마다 남은 곳이 달라 셋 다 본다)."""
    return (str(as_axis_status or "").upper() == "COMPLETED" or str(stage_code or "").upper() == "AS_COMPLETED"
            or bool(str(as_completed_date or "").strip()))


def stage_badge_text(label: str, drawing_status: Any, as_done: bool = False) -> str:
    """배지 글자 — 수정 요청 뒤(RETURNED) 도면 작업 중은 "도면 수정 중"(사용자 2026-10-30), AS 끝난 완료 주문은 "AS 완료"
    (사용자 2026-11-13 "AS 완료 건인지 알아야"). 칸 셈 · 색은 label 그대로."""
    if label == "완료" and as_done:
        return AS_DONE_BADGE
    return _WAIT_BADGE.get(str(drawing_status), label) if label == "도면 작업 중" else label
MAX_ROWS = 200
_PHONE_DIGITS_MIN = 4
_SCAN_LIMIT = 2000


def partner_list_filters(args: Any) -> dict[str, str]:
    """요청 인자에서 쓸 수 있는 필터만 고른다(모르는 값은 버린다)."""
    stage = str(args.get("stage") or "").strip()
    manager = str(args.get("manager") or "").strip()
    return {
        "q": str(args.get("q") or "").strip()[:50],
        "stage": stage if stage in PARTNER_PIPELINE else "",
        "manager": manager if manager.isdigit() else "",
        "turn": "1" if args.get("turn") == "1" else "",
        "mine": "1" if args.get("mine") == "1" else "",
        # 메뉴 "완공 사진 · AS" = 완료 + AS 진행 중 한 목록(사용자 2026-11-13).
        "aftercare": "1" if args.get("aftercare") == "1" else "",
        **hold_filter(args),
    }


def _as_action(label: str, as_done: bool) -> str:
    """목록 "현재 작업" 칸의 AS 단추 글(PC). 할 일 판정의 정본은 접수 창을 열 때 서버가 다시 본다(as_intake.as_mode)."""
    if label == "AS 진행 중":
        return "AS 접수 수정"
    if label == "완료":
        return "AS 재접수" if as_done else "AS 접수"
    return ""


def _done_work(as_completed_date: Any) -> str:
    """AS 끝난 완료 주문의 "현재 작업" 글 — AS 완료일(있으면 MM-DD)과 내역 보는 길."""
    date = str(as_completed_date or "").strip()[:10]
    return f"AS 완료 {date[5:]} · 눌러서 AS 내역" if len(date) == 10 else "AS 완료 · 눌러서 AS 내역"


def _work_text(label: str, construction_date: Any) -> str:
    if label == "시공 예정":
        return f"시공 {construction_date}" if construction_date else "저희가 시공일을 잡고 있습니다"
    return _WORK.get(label, "")


def _matches_query(row: dict[str, Any], q: str) -> bool:
    if not q:
        return True
    digits = re.sub(r"\D", "", q)
    if digits and digits == str(row["id"]):
        return True
    # 연락처는 4자리 이상일 때만 — 짧은 숫자(주문 번호)가 모든 연락처에 걸리지 않게.
    if len(digits) >= _PHONE_DIGITS_MIN and digits in re.sub(r"\D", "", row["phone"] or ""):
        return True
    needle = q.lower()
    return any(needle in str(row[key] or "").lower() for key in ("customer_name", "address", "product"))


def _drawing_status(db, order_ids: set[int]) -> dict[int, str]:
    """도면 · 고객컨펌 단계 주문만 도면 상태를 읽는다(주문 데이터 JSONB — 그 단계 주문 몇 건뿐)."""
    if not order_ids:
        return {}
    rows = db.query(Order.id, Order.structured_data).filter(Order.id.in_(order_ids)).all()
    return {r.id: partner_drawing_status(r.structured_data) for r in rows}


def _rows(db, org_id: int, names: dict[int, str]) -> list[dict[str, Any]]:
    result = (
        db.query(
            Order.id, Order.customer_name, Order.phone, Order.address, Order.product, Order.received_date,
            Order.erp_stage_code, Order.erp_construction_date, Order.as_axis_status, Order.as_completed_date,
            OrderAssignment.user_id, *hold_columns(),
        )
        .outerjoin(OrderAssignment, (OrderAssignment.order_id == Order.id) & (OrderAssignment.domain == "SALES")
                   & OrderAssignment.active.is_(True))
        .filter(Order.partner_org_id == org_id, Order.active_filter())
        .order_by(Order.id.desc())
        .limit(_SCAN_LIMIT)
        .all()
    )
    drawing = _drawing_status(db, {r.id for r in result if (r.erp_stage_code or "").upper() in ("CONFIRM", "DRAWING")})
    # 시공일 칸: 우리 시공일이 없으면 보낸 희망 시공일을 "(희망)"으로(사용자 2026-10-28).
    requested = pending_request_texts(db, {r.id for r in result if not r.erp_construction_date})
    rows: dict[int, dict[str, Any]] = {}
    for r in result:
        if r.id in rows:
            continue
        status = drawing.get(r.id)
        label = partner_stage_label(r.erp_stage_code, r.as_axis_status,
                                    None if status is None else status == "CONFIRMED",
                                    status == "TRANSFERRED")
        as_done = label == "완료" and as_finished(r.erp_stage_code, r.as_axis_status, r.as_completed_date)
        rows[r.id] = {
            "id": r.id, "customer_name": r.customer_name, "phone": r.phone, "address": r.address,
            "product": product_names(r), "received_date": r.received_date, "construction_date": r.erp_construction_date,
            "requested_construction": requested.get(r.id, ""),
            "stage_label": label, "turn": label == TURN_LABEL,
            "badge": stage_badge_text(label, status, as_done), "drawing_status": status or "",
            "work": _WAIT_WORK.get(status or "") or (_done_work(r.as_completed_date) if as_done
                                                     else _work_text(label, r.erp_construction_date)),
            "step": _STEP_OF_LABEL.get(label, 0), "manager_id": r.user_id, "manager_name": names.get(r.user_id, ""),
            "as_action": _as_action(label, as_done),
            "hold": partner_hold_row(r, label, org_id),
        }
    return list(rows.values())


def partner_order_board(db, org_id: int, user_id: int, filters: dict[str, str],
                        names: dict[int, str], sort: str = DEFAULT_SORT) -> dict[str, Any]:
    """목록 화면 값 — 프로세스 맵 칸별 수(필터 전), 내 차례 수, 거른 작업 큐(최근 200건).

    sort: 시공일 빠른 순 · 도면 나온 순 · 최근 등록 순(list_view.py). "도면 확인" 탭(turn)이면 작업대 카드도.
    """
    rows = _rows(db, org_id, names)
    counts = {label: 0 for label in PARTNER_PIPELINE}
    for row in rows:
        counts[row["stage_label"]] = counts.get(row["stage_label"], 0) + 1
    picked = [
        row for row in rows
        if (not filters["stage"] or row["stage_label"] == filters["stage"])
        and (not filters["turn"] or row["turn"])
        and (not filters.get("aftercare") or row["stage_label"] in AFTERCARE_LABELS)
        and (not filters["mine"] or row["manager_id"] == user_id)
        and (not filters["manager"] or str(row["manager_id"]) == filters["manager"])
        and is_shown(row, filters)
        and _matches_query(row, filters["q"])
    ]
    decorate_rows(db, picked, get_today_kst())
    # 내 차례는 늘 위. '보류만'은 다시 확인할 날이 이른 것부터.
    picked = in_check_order(sort_rows(picked, DEFAULT_SORT)) if sort == CHECK_SORT else sort_rows(picked, sort)
    shown = picked[:MAX_ROWS]
    attach_saved_drawing_thumbs(db, shown)
    if filters["turn"]:
        # 작업대 카드 = 내 차례, 아래 줄 = 내가 수정 요청을 보낸 건(turn 거르기 전 줄에서 고른다).
        fixing = [r for r in rows if r.get("drawing_status") == "RETURNED"]
        decorate_rows(db, fixing, get_today_kst())
        board = build_turn_board(db, shown + fixing, sort)
    else:
        board = None
    return {
        "pipeline": [{"label": label, "count": counts[label], "turn": label == TURN_LABEL,
                      **count_holds(rows, label)} for label in PARTNER_PIPELINE],
        "turn_count": counts[TURN_LABEL],
        "orders": shown,
        "total": len(picked),
        "turn_board": board,
    }


def partner_turn_count(db, org_id: int) -> int:
    """머리 메뉴 "도면 확인 N" — 협력사 차례(보낸 도면 확인 · 고객컨펌 도면 확정, AS 건 열림 제외)."""
    stages = {
        r.id: (r.erp_stage_code or "").upper() for r in db.query(Order.id, Order.erp_stage_code).filter(
            Order.partner_org_id == org_id, Order.active_filter(), Order.erp_stage_code.in_(("CONFIRM", "DRAWING")),
            or_(Order.as_axis_status.is_(None), ~Order.as_axis_status.in_(("RECEIVED", "IN_PROGRESS"))),
        )
    }
    # 고객컨펌 단계에서 다시 보낸 도면(TRANSFERRED)도 협력사 차례 — partner_stage_label 과 같은 규칙.
    wanted = {"CONFIRM": ("CONFIRMED", "TRANSFERRED"), "DRAWING": ("TRANSFERRED",)}
    return sum(1 for oid, status in _drawing_status(db, set(stages)).items() if status in wanted[stages[oid]])
