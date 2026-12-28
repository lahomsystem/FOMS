"""바뀐 기록 창이 읽는 기록의 종류와 한 번에 줄 개수."""

from __future__ import annotations

MARK_EVENT = "PRODUCTION_PART_MARKED"
STEP_EVENT = "PRODUCTION_STEP_CHECKED"

#: 한 번에 돌려줄 기록의 최대 개수. 가장 최근 것부터 담는다. 주문 하나에 보통 수십 줄이다.
HISTORY_CAP = 500
