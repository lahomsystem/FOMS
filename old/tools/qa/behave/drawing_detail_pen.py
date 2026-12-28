"""도면 상세에서 최종 도면에 펜으로 적는 일과 생산으로 넘기는 일을 눌러 본다.

펜으로 그은 것은 그림이라 화면을 옮겨 적은 줄에 나오지 않는다. 장면마다 그림의 지문을 함께 적고, 저장 요청은 칸마다 크기와 지문으로 적는다.
장면의 목록은 `drawing_detail.py` 에 모인다. 도면 상세의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_detail_desk import Desk
from tools.qa.behave.tab import MISSED, Run, Tab

OPEN, SHEET, STAGE = "[data-handover-pen]", "[data-dw-fp-sheet]", "[data-pp-v-zoom]"


def _pen(tab: Tab, order: int) -> Desk:
    desk = Desk(tab)
    desk.open(order)
    desk.click(OPEN, name="펜 화면 열기", ms=3500)
    desk.note_pen()
    return desk


def _touch(desk: Desk, name: str, *points: tuple[float, float]) -> None:
    """도면의 자리(너비와 높이를 1로 본 자리)를 이어 긋는다. 한 자리만 주면 한 번 누른다."""
    stage = desk.tab.visible(STAGE)
    if not stage.count():
        desk.tab.log.append(f"{MISSED}긋는 자리 없음")
        return
    box = stage.first.bounding_box()
    places = [(box["x"] + box["width"] * x, box["y"] + box["height"] * y) for x, y in points]
    mouse = desk.page.mouse
    mouse.move(*places[0])
    mouse.down()
    for place in places[1:]:
        mouse.move(*place, steps=6)
    mouse.up()
    desk.snap(name, 700)
    desk.note_pen()


def _do(desk: Desk, what: str, name: str, ms: int = 600) -> None:
    """펜 화면의 단추를 누르고 그림까지 적는다."""
    if desk.click(what, name=name, ms=ms):
        desk.note_pen()


def pen_tools(tab: Tab) -> None:
    """펜 · 형광펜 · 지우개 · 글 · 되돌리기를 써 보고, 저장하지 않고 나온다."""
    desk = _pen(tab, 1)
    _touch(desk, "펜으로 긋기", (0.3, 0.3), (0.5, 0.4), (0.6, 0.3))
    tools = tab.page.locator("[data-pp-tool]")
    for nth in range(tools.count()):
        tool = tools.nth(nth).get_attribute("data-pp-tool")
        if not tools.nth(nth).is_visible():
            continue
        _do(desk, f'[data-pp-tool="{tool}"]', f"도구 {tool}")
        if tool == "text":
            _touch(desk, "글 자리 누르기", (0.4, 0.6))
            if tab.visible("[data-pp-ptext]").count():
                desk.write("[data-pp-ptext]", "손잡이 왼쪽")
                desk.key("Enter", name="글 넣기", on="[data-pp-ptext]")
                desk.note_pen()
        else:
            _touch(desk, f"{tool} 로 긋기", (0.35, 0.5), (0.55, 0.35))
    _do(desk, '[data-pp-pen="undo"]', "되돌리기")
    _do(desk, '[data-pp-pen="redo"]', "다시 하기")
    for nth in range(min(3, tab.visible("[data-pp-color]").count())):
        desk.click("[data-pp-color]", nth, name=f"색 {nth + 1}", ms=300)
    _do(desk, "[data-pp-mag-toggle]", "돋보기 켜기", 900)
    _do(desk, "[data-pp-mag-next]", "다음 칸")
    _do(desk, "[data-pp-mag-toggle]", "돋보기 끄기")
    _do(desk, '[data-pp-pen="cancel"]', "취소")
    _do(desk, '[data-pp-pen="keep"]', "계속 쓰기")
    _do(desk, '[data-pp-pen="cancel"]', "다시 취소")
    desk.click('[data-pp-pen="drop"]', name="버리기", ms=1200)


def pen_zoom(tab: Tab) -> None:
    """도면을 크게 했다가 제자리로 돌리고, 다른 장으로 옮겨 간다."""
    desk = _pen(tab, 1)
    box = tab.visible(STAGE).first.bounding_box()
    tab.page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    for turn in (-300, -300, 200):
        tab.page.mouse.wheel(0, turn)
        desk.snap(f"바퀴 {turn}", 500)
    _touch(desk, "크게 한 채로 긋기", (0.4, 0.4), (0.6, 0.5))
    _do(desk, '[data-pp-pen="fit"]', "제자리")
    desk.click(SHEET, 1, name="둘째 장", ms=2500)
    desk.note_pen()
    desk.key("Escape", name="글쇠로 닫기", ms=1000)


def pen_save(tab: Tab) -> None:
    """두 장에 적어 저장하고, 최종 도면이 다 모이면 생산으로 넘긴다."""
    desk = _pen(tab, 1)
    for nth in range(2):
        if nth and tab.visible(SHEET).count() > 1:
            desk.click(SHEET, nth, name="둘째 장", ms=2500)
        _touch(desk, f"{nth + 1}째 장 긋기", (0.3, 0.3), (0.6, 0.5))
        _do(desk, '[data-pp-pen="save"]', f"{nth + 1}째 장 저장", 4500)
    desk.open(1, "저장한 뒤")
    desk.click("[data-customer-approve]", name="생산으로 넘기기 창", ms=1200)
    desk.click("#dwHandoverModal [data-bs-dismiss=modal].dw-fh-btn--quiet", name="아직이요", ms=900)
    desk.click("[data-customer-approve]", name="다시 넘기기 창", ms=1200)
    desk.click("[data-handover-submit]", name="생산으로 넘기기", ms=5000)


def pen_again(tab: Tab) -> None:
    """전에 적어 둔 것이 있는 도면 · 옛 꼴로 저장된 것 · 깨진 것 · PDF 를 열어 본다."""
    desk = Desk(tab)
    for order in (2, 3, 4, 5):
        desk.open(order)
        desk.click(OPEN, name=f"주문 {order} 펜 화면", ms=3500)
        desk.note_pen()


RUNS = [Run("drawing", "pc", act) for act in (pen_tools, pen_zoom, pen_again, pen_save)]
