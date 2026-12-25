"""AS 일정 추천에서 하는 일들: 추천 창 열기 · 답마다 다른 모양 · 고른 AS 넣기.

    python -X utf8 tools/qa/same_actions.py ship_recommend --data shipment …      부르는 법은 same_actions.py 맨 위

추천 창은 일정판(`ship_board`)의 것이라 일정판의 추천 장면을 골라 쓴다.
"""
from __future__ import annotations

from tools.qa.behave.ship_board import LOOK, RUNS as BOARD_RUNS

__all__ = ["LOOK", "RUNS"]

RUNS = [one for one in BOARD_RUNS if one.chosen(("rec_*",))]
