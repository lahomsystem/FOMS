"""주문 고치기 화면에서 저장이 도는 장면들. 저장의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py order_save --data orders …      부르는 법은 same_actions.py 맨 위

저장에는 제 화면이 없어 주문 고치기의 장면을 그대로 쓴다.
"""
from __future__ import annotations

from tools.qa.behave.order_edit import LOOK, money, refused, typing
from tools.qa.behave.tab import Run

__all__ = ["LOOK", "RUNS"]

RUNS = [Run("admin", "pc", typing), Run("admin", "pc", money), Run("admin", "pc", refused), Run("sales", "pc", typing), Run("accounting", "pc", money)]
