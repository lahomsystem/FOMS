"""ship_dates.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

#: 출고일 종류 — 시공일 · 지방 상차 예정일 · 협력사 희망일(화면 글 머리말과 같다).
SHIP_BUILD = '시공'
SHIP_WISH = '희망일'
_DIGITS = tuple('0123456789')
_MONTHS = tuple(f"{m:02d}" for m in range(1, 13))
_MDAYS = tuple(f"{d:02d}" for d in range(1, 32))
