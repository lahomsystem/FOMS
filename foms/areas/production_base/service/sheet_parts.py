"""sheet_parts.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service.item_cancel_tag import cancelled_drawing_keys
from foms.areas.production_base.service.part_constants import WORK_PART_KEYS
from foms.areas.production_base.service.part_progress import (
    complete_block_body,
    marks_by_part,
    part_progress,
    sheet_keys,
)
from foms.services.datetime_kst import md_hm
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files


def _last_finisher(rows: list[Any]) -> tuple[str, str]:
    """가장 늦게 완료한 줄의 (이름, 'M/D HH:MM')."""
    done = [r for r in rows if getattr(r, "done_at", None) is not None]
    if not done:
        return "", ""
    last = max(done, key=lambda r: r.done_at)
    return str(last.done_by_name or "").strip(), md_hm(last.done_at)


def step_note(sd: Any, marks: list[Any], part: str) -> dict[str, str] | None:
    """공정 칸 옆 글 하나 — 카드를 쓴 파트만. 미완료 "도면 3/5 · 2장 미완료"(is-miss) · 모두 완료 "도면 5/5 완료 · 김재단 11/24 15:02"
    (is-ok), 담당이 바뀐 장이 있으면 끝에 " · 바뀜 n". 카드를 안 쓴 파트 · 확정 도면 0장은 None(지금 글 그대로).
    화면 글에는 '카드'를 쓰지 않는다(판 거르개가 '전체 도면' — 사람이 보는 낱말은 도면).
    """
    progress = part_progress(sd, marks, part)
    keys = [e["key"] for e in resolve_final_drawing_files(sd if isinstance(sd, dict) else {})]
    if not progress["uses_cards"] or not progress["total_n"] or not keys:  # 도면 0장 주문('도면 없음' 카드 포함)은 지금 칸 글 그대로
        return None
    rows = [r for k, r in marks_by_part(marks).get(part, {}).items() if k in keys]
    handed = sum(1 for r in rows if getattr(r, "handed_from_name", None))
    tail = f" · 바뀜 {handed}" if handed else ""
    if progress["done"]:
        name, at = _last_finisher(rows)
        who = " ".join(p for p in (name, at) if p)
        done = f"도면 {progress['total_n']}/{progress['total_n']} 완료"
        return {"text": done + (f" · {who}" if who else "") + tail, "cls": "is-ok"}
    left = len(progress["left_keys"])
    return {"text": f"도면 {progress['done_n']}/{progress['total_n']} · {left}장 미완료{tail}", "cls": "is-miss"}


def sheet_part_extras(sd: Any, marks: list[Any]) -> dict[str, Any]:
    """작업 시트가 더 그리는 값.

    Returns:
        ``{step_notes: {part: {text, cls}}, complete_why, uses_cards, current_keys, cancel_keys}`` — ``complete_why`` 는 카드를 쓴 주문의
        [제작 완료] 막힘 글(서버 거절 글 그대로, 카드를 안 쓴 주문은 빈 글 — 지금 화면 글을 JS 가 그대로 쓴다),
        ``current_keys`` 는 바뀐 기록 목록의 "도면 n/m" 번호용(0장 + ``@order`` 줄이면 ``['@order']`` — 머리 "재단 도면 없음"),
        ``cancel_keys`` 는 품목 취소로 빠진 장 key — 바뀐 기록 머리 "재단 취소된 도면"(사장님 2026-12-02 답 235 (다), 그 밖 빠진 장은 "옛 도면").
    """
    marks = list(marks)
    notes = {part: note for part in WORK_PART_KEYS if (note := step_note(sd, marks, part))}  # 엣지는 보기만
    uses = any(m.state != "NONE" for m in marks)
    block = complete_block_body(sd, marks) if uses else None
    return {
        "step_notes": notes,
        "complete_why": (block or {}).get("message", "") if uses else "",
        "uses_cards": uses,
        # 0장 + @order 줄 = ['@order'](part_progress.sheet_keys 와 같은 꼴 — 지금 '도면 없음' 카드 기록이 "옛 도면" 머리로 안 묶이게, ⓑ 검토 6)
        "current_keys": sheet_keys(sd, marks),
        "cancel_keys": cancelled_drawing_keys(sd),
    }
