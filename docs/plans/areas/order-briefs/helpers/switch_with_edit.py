"""새 주문 고치기 화면을 켜 둔 채로 단계 바꾸기 · 바뀐 내역의 스위치만 넘겨 본다. 두 덩이의 스크립트는 그 화면에만 실린다.

    python -u -X utf8 -W ignore docs/plans/areas/order-briefs/helpers/switch_with_edit.py order_stage --as admin --size pc
"""
from __future__ import annotations

import runpy
import sys

sys.path.insert(0, ".")
from tools.qa import fixture_browser  # noqa: E402 — 위에서 저장소 자리를 먼저 넣어야 읽힌다

plain_turn = fixture_browser.AreaSwitch.turn
opened: list[bool] = []


def turn(self, mode, rest=fixture_browser.time.sleep):
    """처음 한 번 주문 고치기를 새 코드로 켜고, 그다음부터는 받은 스위치만 바꾼다."""
    if not opened:
        opened.append(True)
        plain_turn(fixture_browser.AreaSwitch(self.boss, "order_edit", "/edit/8", None, self.viewer), "all", rest)
    self.new_mark = ""
    plain_turn(self, mode, rest)


fixture_browser.AreaSwitch.turn = turn
runpy.run_path("tools/qa/switch_moment.py", run_name="__main__")
