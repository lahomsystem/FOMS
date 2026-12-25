"""part_history.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

MARK_EVENT = "PRODUCTION_PART_MARKED"
STEP_EVENT = "PRODUCTION_STEP_CHECKED"

#: 한 번에 돌려주는 기록 수 상한(가장 최근 것부터 자른다 — 한 주문 장 × 파트 × 누름이라 보통 수십 줄).
HISTORY_CAP = 500
