"""고객컨펌 뒤 '생산으로 넘기기' 화면값(읽기 전용) — 2026-12-15 주문 6385 · 시안 Workbench · Handover · Sales.

영업이 [고객 컨펌 완료]를 누르면 단계는 고객컨펌에 머물고 도면 상태만 CONFIRMED 가 된다. 도면팀이 최종 도면을
올린 뒤 [생산으로 넘기기]를 누른다. 이 모듈은 그 사이 화면 세 곳이 함께 읽는 값을 한 번 만든다.

* 도면팀 작업실 칸: 기다림(보라) · 준비됨(초록), 컨펌한 영업 · 시각 · 메모, 남은 장 수.
* 생산으로 넘기기 확인 창: 컨펌 · 최종 도면 올린 사람과 날짜, 작은 그림 최대 4장 + 나머지 수.
* 영업 화면 진행 칸: ① 고객컨펌 완료 ② 최종 도면 올리기 ③ 생산으로 넘기기.

넘겨도 되는가는 :func:`final_drawing_block` 과 같은 함수로 판정한다(화면 == 서버). 고객이 어떻게 확인했는지(경로)는
화면에 내지 않는다(2026-12-15 사장님 — 경로 칸은 전부 뺀다).
"""
from __future__ import annotations

import datetime
from typing import Any, Mapping

from foms.services.auth.partner_scope import awaiting_partner_approval, is_partner_order
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.orders.confirm_drawing_gate import is_confirm_stage
from foms.services.orders.final_drawing_gate import (
    final_drawing_block,
    final_drawing_progress,
    is_final_upload_entry,
)
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.drawing_arrival import drawing_deadline
from foms.services.production.ship_dates import due_day

__all__ = ["HANDOVER_THUMB_LIMIT", "apply_handover_to_bar", "build_handover_view", "empty_handover_view"]

#: 확인 창에 보이는 작은 그림 수(시안 Handover — 네 장 + "+N" 칸).
HANDOVER_THUMB_LIMIT = 4

#: 다 안 올렸을 때 [생산으로 넘기기] 단추 톤 — 표면은 이 톤이면 꺼진 단추로 그린다.
DISABLED_TONE = "disabled"


def empty_handover_view() -> dict[str, Any]:
    """빈 값 — ``show`` 가 False 면 화면은 새 칸을 하나도 그리지 않는다. 부를 때마다 새 객체."""
    return {
        "show": False,
        "waiting_partner": False,
        "state": "",
        "ready": False,
        "total": 0,
        "uploaded": 0,
        "missing": 0,
        "more": 0,
        "message": "",
        "confirmed_by": "",
        "confirmed_at": "",
        "confirmed_day": "",
        "note": "",
        "uploaded_by": "",
        "uploaded_day": "",
        "deadline_md": "",
    }


def _history(sd: Mapping[str, Any]) -> list[dict[str, Any]]:
    rows = sd.get("drawing_transfer_history")
    return [h for h in rows if isinstance(h, dict)] if isinstance(rows, list) else []


def _kst(value: Any, fmt: str) -> str:
    return (format_datetime_kst(value, fmt) or "") if value else ""


def _confirm_row(history: list[dict[str, Any]]) -> dict[str, Any]:
    return next((h for h in reversed(history) if h.get("action") == "CONFIRM_RECEIPT"), {})


def _partner_row(sd: Mapping[str, Any]) -> dict[str, Any]:
    """협력사 주문은 도면을 받은 때가 아니라 제작을 요청한 때와 사람을 보인다."""
    return {"by_user_name": sd["blueprint"].get("confirmed_by"), "at": sd["blueprint"].get("confirmed_at")}


def _upload_row(history: list[dict[str, Any]]) -> dict[str, Any]:
    return next((h for h in reversed(history) if is_final_upload_entry(h)), {})


def _deadline_md(sd: Mapping[str, Any]) -> str:
    """도면 마감 날 'M/D' — 시공일 앞 영업일 둘째 날(도면 작업실 마감 칸과 같은 함수). 시공일이 없으면 빈 글."""
    try:
        days = [datetime.date.fromisoformat(d) for d in all_construction_dates(sd)]
        day = due_day(days, get_today_kst())
        if day is None:
            return ""
        deadline = drawing_deadline(day)
    except (ValueError, TypeError):
        return ""
    return f"{deadline.month}/{deadline.day}"


def build_handover_view(order: Any, sd: Any, *, drawing_status: str) -> dict[str, Any]:
    """고객컨펌 단계 · 영업 확정(CONFIRMED) · 협력사 주문이면 협력사가 제작을 요청한 뒤에만 ``show`` 가 True.

    Args:
        order: 주문 행(단계 · 협력사 판정).
        sd: ``structured_data``(읽기만 한다).
        drawing_status: 지금 도면 상태(``effective_drawing_status``).
    """
    view = empty_handover_view()
    sd = sd if isinstance(sd, Mapping) else {}
    if str(drawing_status or "").upper() != "CONFIRMED" or not is_confirm_stage(read_main_stage(order)):
        return view
    if awaiting_partner_approval(order, sd):
        view["waiting_partner"] = True
        return view
    progress = final_drawing_progress(sd)
    history = _history(sd)
    confirm = _partner_row(sd) if is_partner_order(order) else _confirm_row(history)
    upload = _upload_row(history)
    customer_ok = confirm.get("customer_ok") if isinstance(confirm.get("customer_ok"), dict) else {}
    block = None if progress["ready"] else final_drawing_block(order, sd=sd)
    view.update(
        show=True,
        state="ready" if progress["ready"] else "wait",
        ready=bool(progress["ready"]),
        total=int(progress["total"]),
        uploaded=int(progress["uploaded"]),
        missing=int(progress["missing"]),
        more=max(0, int(progress["total"]) - HANDOVER_THUMB_LIMIT),
        message=block.reason if block else "",
        confirmed_by=str(confirm.get("by_user_name") or ""),
        confirmed_at=_kst(confirm.get("at"), "%m/%d %H:%M"),
        confirmed_day=_kst(confirm.get("at"), "%m/%d"),
        note=str(customer_ok.get("note") or "").strip(),
        uploaded_by=str(upload.get("by_user_name") or ""),
        uploaded_day=_kst(upload.get("transferred_at") or upload.get("at"), "%m/%d"),
        deadline_md="" if progress["ready"] else _deadline_md(sd),
    )
    return view


def apply_handover_to_bar(bar: list[dict[str, str]], handover: Mapping[str, Any]) -> list[dict[str, str]]:
    """최종 도면을 다 안 올렸으면 [생산으로 넘기기](``approve_confirm``) 톤을 꺼짐으로 바꾼다(항목 칸은 그대로).

    협력사가 아직 제작을 요청하지 않았을 때도 끈다.
    """
    if not handover.get("waiting_partner") and (not handover.get("show") or handover.get("ready")):
        return bar
    return [dict(item, tone=DISABLED_TONE) if item.get("key") == "approve_confirm" else item for item in bar]
