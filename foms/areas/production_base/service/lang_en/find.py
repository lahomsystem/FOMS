"""find.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

WORDS: dict[str, str | tuple[str, str]] = {
    "보기": "View", "전체": "All", "생산 중": "In production", "이름 · 주소 · 번호로 찾기": "Search by name · address · number",
    "펼침": "Open", "모두 접기": "Close all", "모두 펼치기": "Open all", "바뀜 {n}": "Changed {n}",
    "보여 줄 주문이 없어요.": "No orders to show.", "맞는 주문이 없어요.": "No matching orders.",
}

#: '찾기' 탭 스크립트(foms-production-home.js — [모두 접기/펼치기]를 누른 뒤 단추 글).
SCRIPT: dict[str, str | tuple[str, str]] = {"모두 접기": "Close all", "모두 펼치기": "Open all"}
