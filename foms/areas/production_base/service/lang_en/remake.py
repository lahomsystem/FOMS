"""remake.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

WORDS: dict[str, str | tuple[str, str]] = {
    "재시공": "Remake", "재시공 {n}": "Remake {n}", "재시공 {n}회": "Remake #{n}",
    "이 장만 다시 만듭니다": "Remake only this unit", "까닭": "Reason",
    "제작 잘못": "Factory error", "도면 잘못": "Drawing error", "실측 잘못": "Measuring error", "모름": "Unknown",
    "재방문 희망 {md}": "Wish revisit {md}", "재시공 사진": "Remake photo",
    "확정 도면": "Confirmed drawing", "확정 도면이 없어요": "No confirmed drawing",
    "제작 중": "Making", "제작 완료 → 출고로": "Complete → to Shipping",
}

#: 재시공 카드 스크립트.
SCRIPT: dict[str, str | tuple[str, str]] = {
    "저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not save. Tap again in a moment.",
    "제작 중": "Making", "재시공 {n}": "Remake {n}",
    "제작을 시작했어요": "Production started", "제작 완료 — 출고로 넘겼어요": "Complete — sent to Shipping",
}
