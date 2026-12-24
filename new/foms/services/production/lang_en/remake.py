"""영어 표 — 생산 첫 화면 재시공 칩 · 카드(설계서 ``docs/specs/2026-12-16-remake-one-item_SPEC.md`` §6 · 시안 FactoryTablet 17-43줄).

여기 두는 것: 칩 '재시공 N' · 카드 배지 '재시공 N회' · '이 장만 다시 만듭니다' · 까닭 넷(화면 글만 — 저장 값은 make · drawing · measure ·
unknown) · 재방문 희망 날 · 확정 도면 칸 · 단추 둘, 스크립트(foms-production-remake.js)의 누른 뒤 글.
'제작 시작' · '고객' 은 작업 시트 표(sheet.py)에 이미 있어 다시 적지 않는다. 뼈대 낱말(common.py CORE)을 지킨다 — 도면 = Drawing,
제작 완료 = Complete, 희망 = Wish.
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    "재시공": "Remake", "재시공 {n}": "Remake {n}", "재시공 {n}회": "Remake #{n}",
    "이 장만 다시 만듭니다": "Remake only this unit", "까닭": "Reason",
    "제작 잘못": "Factory error", "도면 잘못": "Drawing error", "실측 잘못": "Measuring error", "모름": "Unknown",
    "재방문 희망 {md}": "Wish revisit {md}", "재시공 사진": "Remake photo",
    "확정 도면": "Confirmed drawing", "확정 도면이 없어요": "No confirmed drawing",
    "제작 중": "Making", "제작 완료 → 출고로": "Complete → to Shipping",
}

#: 재시공 카드 스크립트.
SCRIPT: dict[str, object] = {
    "저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.": "Could not save. Tap again in a moment.",
    "제작 중": "Making", "재시공 {n}": "Remake {n}",
    "제작을 시작했어요": "Production started", "제작 완료 — 출고로 넘겼어요": "Complete — sent to Shipping",
}
