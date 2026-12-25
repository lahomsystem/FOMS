"""알람 종류의 앞머리와, 제목 · 본문에서 도면 장수와 번호를 찾는 글자 꼴."""

from __future__ import annotations

import re

PREFIX = "PRODUCTION_FLOOR_"

#: 여러 장을 합친 제목의 꼬리("… — 도면 3장") 앞 글. 60초 안의 같은 알람을 이 앞머리로 찾는다.
_MERGE_TAIL = " — 도면 "
_NUMBER_RE = re.compile(r"(\d+)번")

#: 영어 제목의 꼬리("… — 3 drawings")와 도면 번호("Drawing 1 · 2 · 4").
_MERGE_TAIL_EN = re.compile(r" — \d+ drawings$")
_NUMBER_EN_RE = re.compile(r"\bDrawing (\d+(?: · \d+)*)")
