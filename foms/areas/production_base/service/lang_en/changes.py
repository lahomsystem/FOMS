"""changes.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

WORDS: dict[str, str | tuple[str, str]] = {
    # ── 머리 · 줄 · 단추 ─────────────────────────────────────────────
    "새로 바뀐 것이 없어요.": "No new changes.", "확인했어요": "Mark as seen", "{name} 확인": "Seen by {name}",
    "확인한 것 {n}건 더 보기": "Show {n} more seen",
    "취소됨": "Cancelled",
    # ── '누가 · 언제'(production_home_changes) ─────────────────────────
    "방금": "Just now", "{n}분 전": "{n} min ago", "{n}시간 전": ("{n} hour ago", "{n} hours ago"), "어제 {hm}": "Yesterday {hm}",
    "CS": "CS",
    # ── 뒤 글의 우리가 정한 조각(lang_tabs.detail_words) ─────────────────────
    "도면 {nums} 바뀜": "Drawing {nums} changed", "도면 {nums} 새로 추가": "Drawing {nums} added", "도면 {nums} 빠짐": "Drawing {nums} removed",
    "도면 {nums}": "Drawing {nums}", "도면 {no}/{n}": "Drawing {no}/{n}", "메모:": "Note:", "사유:": "Reason:",
    "고객 변심": "Customer changed mind", "만들던 것은 멈춰 주세요": "Please stop making it",
}

SCRIPT: dict[str, str | tuple[str, str]] = {
    "새로 바뀐 것이 없어요.": "No new changes.",
}
