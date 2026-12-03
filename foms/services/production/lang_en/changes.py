"""영어 표 — 태블릿 '바뀐 것' 탭(설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §5 · 사람이 적은 메모는 그대로 §2-2).

여기 두는 것: 머리 · 빈 화면 글 · [확인했어요] · 확인한 것 줄 · 더 보기, 줄 작은 글의 '누가 · 언제'(팀 짧은 이름 · 방금 · n분 전 ·
n시간 전 · 어제 HH:MM), 뒤 글(``detail``)의 우리가 정한 조각(도면 번호 바뀜 · 새로 추가 · 빠짐 · '메모:' · '사유:' 머리 · 공장 바뀜 도면 번호 ·
품목 취소 사유 이름 · 취소 주문 안내). 메모 · 사유 본문 · 품목 이름 · 공장 이름(칩)은 적힌 그대로다.
바뀐 것 머리 글(시공일 변경 · 도면 재전달 …)은 ``common.py``.
"""

from __future__ import annotations

WORDS: dict[str, object] = {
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

SCRIPT: dict[str, object] = {
    "새로 바뀐 것이 없어요.": "No new changes.",
}
