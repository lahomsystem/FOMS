"""출고일 종류의 이름과, 날짜 꼴을 SQL 로 확인할 때 쓰는 글자."""

from __future__ import annotations

#: 출고일 종류 — 시공일과 협력사 희망일. 화면 글 머리말과 같다.
SHIP_BUILD = '시공'
SHIP_WISH = '희망일'
_DIGITS = tuple('0123456789')
_MONTHS = tuple(f"{m:02d}" for m in range(1, 13))
_MDAYS = tuple(f"{d:02d}" for d in range(1, 32))
