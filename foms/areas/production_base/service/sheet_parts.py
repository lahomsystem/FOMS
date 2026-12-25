"""작업 시트의 공정 칸 옆 진행 글과 [제작 완료]가 막힌 까닭을 카드 표시로 만든다."""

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
    """가장 늦게 완료한 줄의 (이름, 'M/D HH:MM'). 완료한 줄이 없으면 빈 글 둘."""
    done = [r for r in rows if getattr(r, "done_at", None) is not None]
    if not done:
        return "", ""
    last = max(done, key=lambda r: r.done_at)
    return str(last.done_by_name or "").strip(), md_hm(last.done_at)


def step_note(sd: Any, marks: list[Any], part: str) -> dict[str, str] | None:
    """공정 칸 옆 진행 글 ``{text, cls}``. 카드를 안 쓴 공정이거나 확정 도면이 없으면 None 이고 화면은 원래 글을 쓴다.

    남은 도면이 있으면 "도면 3/5 · 2장 미완료", 다 끝났으면 "도면 5/5 완료 · 이름 11/24 15:02" 다. 담당이 바뀐 도면이 있으면 끝에
    " · 바뀜 n" 을 붙인다. 화면 글에는 '카드' 대신 '도면'이라고 쓴다.
    """
    progress = part_progress(sd, marks, part)
    keys = [e["key"] for e in resolve_final_drawing_files(sd if isinstance(sd, dict) else {})]
    if not progress["uses_cards"] or not progress["total_n"] or not keys:  # '도면 없음' 카드를 쓴 주문도 원래 글을 쓴다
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
    """작업 시트에 더하는 카드 진행 값.

    Returns:
        ``{step_notes, complete_why, uses_cards, current_keys, cancel_keys}``. ``step_notes`` 는 공정별 진행 글, ``complete_why`` 는
        [제작 완료]가 막힌 까닭(서버의 거절 글과 같고, 카드를 안 쓴 주문은 빈 글)이다. 바뀐 기록 목록은 ``current_keys`` 로 도면
        번호를 매기고, ``cancel_keys`` 의 도면은 "옛 도면"이 아니라 "취소된 도면"으로 부른다.
    """
    marks = list(marks)
    notes = {part: note for part in WORK_PART_KEYS if (note := step_note(sd, marks, part))}  # 엣지는 보기만 하는 공정이라 글이 없다
    uses = any(m.state != "NONE" for m in marks)
    block = complete_block_body(sd, marks) if uses else None
    return {
        "step_notes": notes,
        "complete_why": (block or {}).get("message", "") if uses else "",
        "uses_cards": uses,
        # 확정 도면이 없고 '도면 없음' 카드를 쓰면 ['@order'] 다. 빈 목록이면 그 카드의 기록이 "옛 도면"으로 묶인다
        "current_keys": sheet_keys(sd, marks),
        "cancel_keys": cancelled_drawing_keys(sd),
    }
