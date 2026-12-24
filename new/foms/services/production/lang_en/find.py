"""영어 표 — 태블릿 '찾기' 탭(전체 주문 · 날짜 묶음 · 거르기, 설계서 ``docs/specs/2026-12-03-production-english_SPEC.md`` §5).

여기 두는 것: 보기 단추(전체 · 생산 중 · 바뀐 것) · 찾기 칸 자리 글 · 펼침 줄 · [모두 접기/펼치기] · 묶음 머리 '바뀜 n' · 빈 화면 글.
묶음 이름(날 · '출고일 없음' · '지난 출고일 (7일 넘음)') · 건수 '{n}건' · 줄 글은 날짜 화면 표(``date.py`` · ``common.py``)를 같이 쓴다.
[모두 접기/펼치기]를 누른 뒤 글은 공용 스크립트(foms-production-home.js)가 바꿔 그린다 — 그 파일에 글 바꾸기를 넣는 일은 보고에 넘겼다.
"""

from __future__ import annotations

WORDS: dict[str, object] = {
    "보기": "View", "전체": "All", "생산 중": "In production", "이름 · 주소 · 번호로 찾기": "Search by name · address · number",
    "펼침": "Open", "모두 접기": "Close all", "모두 펼치기": "Open all", "바뀜 {n}": "Changed {n}",
    "보여 줄 주문이 없어요.": "No orders to show.", "맞는 주문이 없어요.": "No matching orders.",
}

#: '찾기' 탭 스크립트(foms-production-home.js — [모두 접기/펼치기]를 누른 뒤 단추 글).
SCRIPT: dict[str, object] = {"모두 접기": "Close all", "모두 펼치기": "Open all"}
