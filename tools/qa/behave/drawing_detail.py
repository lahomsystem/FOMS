"""도면 한 주문의 상세 화면에서 하는 일들. 여기에는 담당 정하기 · 그림 크게 보기 · 이력 · 서랍 · 셸로 옮겨 다니기를 두고,
나머지는 `drawing_detail_*.py` 에 일마다 나눠 둔다. 도면 상세의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py drawing_detail --data drawing      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import BENCH, LOOK, Desk
from tools.qa.behave.drawing_detail_send import RUNS as SEND
from tools.qa.behave.tab import Run, Tab

__all__ = ["LOOK", "RUNS"]

VIEWER, ASSIGN = "#global-image-viewer", "#detailAssignModal"


def look_assign(tab: Tab) -> None:
    """담당 정하는 창을 열어 사람을 바꾸고 저장한다."""
    desk = Desk(tab)
    desk.open(10)
    desk.click('button[title="담당자 변경"]', name="담당 창", ms=1200)
    desk.click("#detail-draftsman-list input", 1, name="둘째 사람 고르기")
    desk.click(f"{ASSIGN} .btn-secondary", name="취소")
    desk.click('button[title="담당자 변경"]', name="다시 담당 창", ms=1200)
    desk.click("#detail-draftsman-list input", 1, name="둘째 사람 다시")
    desk.click("#btn-save-detail-assign", name="저장", ms=3500)


def look_pictures(tab: Tab) -> None:
    """도면을 크게 보고 넘기고 닫는다."""
    desk = Desk(tab)
    desk.open(14)
    desk.click('.drawing-gateway-thumb[data-group-key^="current_"]', name="크게 보기", ms=1500)
    for key in ("ArrowRight", "ArrowRight", "ArrowLeft"):
        desk.key(key)
    desk.key("Escape", name="닫기")


RUNS = [
    *(Run("drawing", "pc", act) for act in (look_assign, look_pictures)),
    *SEND,
]
