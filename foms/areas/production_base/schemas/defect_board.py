"""defect_board.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

#: 보이는 기간(사장님 답 138 "14일") — 한국 시각 오늘 0시에서 13일 전 0시부터. 취소된 주문 칸(묘비 — ``production_change_alerts``)도
#: 이 값 하나를 같은 셈으로 쓴다(사장님 답 243 "(나) 둘을 같은 14일로").
WINDOW_DAYS = 14
