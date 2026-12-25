"""floor_alarm_text.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

import re

PREFIX = "PRODUCTION_FLOOR_"

#: 여러 장을 합친 제목 꼬리("… — 도면 3장") 앞 글 — 60초 합치기가 이 앞머리로 같은 알람을 찾는다.
_MERGE_TAIL = " — 도면 "
_NUMBER_RE = re.compile(r"(\d+)번")

#: 영어 줄의 꼬리("… — 3 drawings") · 도면 번호("Drawing 1 · 2 · 4") — 합치기가 영어 줄도 같은 일로 읽게(§4-3).
_MERGE_TAIL_EN = re.compile(r" — \d+ drawings$")
_NUMBER_EN_RE = re.compile(r"\bDrawing (\d+(?: · \d+)*)")
