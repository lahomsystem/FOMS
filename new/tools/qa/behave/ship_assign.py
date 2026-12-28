"""출고 배정에서 하는 일들: 시공자 · 상차 · 글 칸 · 바뀜 알림 · AS 메모 · 다시 시공 · 협력사 희망일 저장.

    python -X utf8 tools/qa/same_actions.py ship_assign --data shipment …      부르는 법은 same_actions.py 맨 위

배정은 저장하는 주소만 있고 제 화면이 없다. 그래서 일정판(`ship_board`)의 장면 가운데 저장하는 것을 골라 쓴다.
"""
from __future__ import annotations

from tools.qa.behave.ship_board import LOOK, RUNS as BOARD_RUNS

__all__ = ["LOOK", "RUNS"]

PC = ("pc_names", "pc_items", "pc_load", "pc_ack", "pc_note", "pc_text", "pc_partner", "pc_remake")
HAND = ("tab_names", "tab_load", "tab_partner", "phone_save")
RUNS = [one for one in BOARD_RUNS if one.chosen((*PC, *HAND))]
