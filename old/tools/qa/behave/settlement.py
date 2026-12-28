"""정산 화면에서 하는 일들. 정산 구역의 옛 코드를 지울 때 `settlement*.py` 를 모두 함께 지운다.

    python -X utf8 tools/qa/same_actions.py settlement --data settlement --only 'ops_*' …      부르는 법은 same_actions.py 맨 위

파일마다 탭 하나를 맡고, 함수 이름은 그 탭의 이름으로 시작한다: summary_ · ops_ · products_ · channel_ · shapes_ · sync_ (뒤의 둘도 네이버 정산 탭).
"""
from __future__ import annotations

from tools.qa.behave import (
    settlement_channel, settlement_channel_answers, settlement_channel_shapes, settlement_channel_sync, settlement_ops, settlement_ops_answers,
    settlement_products, settlement_products_answers, settlement_summary,
)
from tools.qa.behave.settlement_moves import PAGE
from tools.qa.behave.tab import Look, Run
from tools.qa.page_text import Screen
from tools.qa.profiles.settlement import UNSEEN

ROOT = "[data-foms-settlement-dashboard]"
#: 시공비 탭의 월 고르기. 그 탭은 옛 화면과 새 화면이 같은 스크립트를 쓴다.
PAY_MONTH = "[data-settlement-ip-month]"
#: 탭마다 `/api/notices` 를 제때 묻는다. 정산 화면과 상관없다.
LOOK = Look(page=PAGE, screen=Screen(whole=(ROOT,), texts=(ROOT,), unseen=UNSEEN, restless=(PAY_MONTH,), history=True, storage="settle"),
            quiet=("/api/notices", "notif"), headers=True, rest=1000)
RUNS = [Run("admin", "pc", act) for file in (
    settlement_summary, settlement_ops, settlement_ops_answers, settlement_products, settlement_products_answers,
    settlement_channel, settlement_channel_answers, settlement_channel_shapes, settlement_channel_sync) for act in file.SCENES]
