"""도면을 크게 열어 펜으로 쓰는 장면(pen_)과 도면팀에 수정 요청하는 장면(ask_). 그림은 마우스로 긋는다."""
from __future__ import annotations

import json
from typing import Any

from tools.qa.behave.production_floor_open import SEND, again, card, key, parts, send
from tools.qa.behave.tab import Tab

STAGE = "[data-pp-v-zoom]"
NOTES = "/api/production/drawing-notes"


def pen(name: str) -> str:
    return f'[data-pp-pen="{name}"]'


def open_big(tab: Tab, number: int, page: int = 1) -> None:
    parts(tab, number)
    tab.click(f"{card(number, page)} [data-pp-open]", name="크게 보기", ms=1500)


def draw(tab: Tab, name: str, *points: tuple[float, float]) -> None:
    """그림 칸 위에서 마우스를 끈다. 자리는 칸의 너비와 높이에 견준 값이다."""
    box = tab.visible(STAGE).first.bounding_box()
    spots = [(box["x"] + box["width"] * x, box["y"] + box["height"] * y) for x, y in points]
    tab.page.mouse.move(*spots[0])
    tab.page.mouse.down()
    for spot in spots[1:]:
        tab.page.mouse.move(*spot, steps=6)
    tab.page.mouse.up()
    tab.snap(name)


LINE = ((0.35, 0.35), (0.5, 0.45), (0.6, 0.35))
OTHER_LINE = ((0.4, 0.6), (0.6, 0.65))


def start_pen(tab: Tab) -> None:
    tab.click("[data-pp-pen-open]", name="기록 쓰기", ms=2500)


def pen_write(tab: Tab) -> None:
    """선을 긋고 되돌리고 다시 한 뒤 저장한다. 화살표 · 형광펜 · 글도 쓴다."""
    open_big(tab, 3)
    start_pen(tab)
    draw(tab, "선 하나", *LINE)
    tab.click('[data-pp-color="#1c62d6"]', name="파랑")
    draw(tab, "선 둘", *OTHER_LINE)
    tab.click(pen("undo"), name="되돌리기")
    tab.click(pen("redo"), name="다시 하기")
    tab.click('[data-pp-tool="arrow"]', name="화살표")
    draw(tab, "화살표 하나", *OTHER_LINE)
    tab.click('[data-pp-tool="marker"]', name="형광펜")
    draw(tab, "형광펜 하나", *LINE)
    tab.click('[data-pp-tool="text"]', name="텍스트")
    draw(tab, "글 자리", (0.45, 0.5))
    tab.page.keyboard.type("900 mm")
    tab.key("Enter", "글 넣음")
    tab.click(pen("save"), name="저장", ms=2500)
    tab.click('[data-pp-show="orig"]', name="원본 보기")
    again(tab)


def pen_rewrite(tab: Tab) -> None:
    """저장한 기록을 지우개로 지우고 저장한다. 다 지우면 기록이 없어진다."""
    open_big(tab, 3)
    start_pen(tab)
    tab.click('[data-pp-tool="erase"]', name="지우개")
    draw(tab, "선 위로 지나감", *LINE)
    draw(tab, "아래 선 위로 지나감", *OTHER_LINE)
    draw(tab, "글 위로 지나감", (0.44, 0.5), (0.5, 0.5), (0.5, 0.52))
    tab.click(pen("save"), name="지우고 저장", ms=2500)
    again(tab)


def pen_quit(tab: Tab) -> None:
    """쓰다가 그만둔다. 쓴 것이 없으면 바로 닫히고, 있으면 묻는다."""
    open_big(tab, 9, 2)
    start_pen(tab)
    tab.click(pen("cancel"), name="쓰지 않고 취소")
    start_pen(tab)
    draw(tab, "선 하나", *LINE)
    tab.click(pen("cancel"), name="버릴지 물음")
    tab.click(pen("keep"), name="계속 쓰기")
    tab.key("Escape", "글쇠로 그만둠")
    tab.click(pen("drop"), name="버리기", ms=1500)
    tab.click("[data-pp-v-close]", name="크게 보기 닫기")
    again(tab)


def pen_lost(tab: Tab) -> None:
    """그사이 다른 곳에서 저장한 기록에 덮어쓰지 못한다. 끊기거나 막혀도 쓴 것은 남는다."""
    def older(answer: Any) -> Any:
        answer["data"]["note"] = {"id": 1, "version": 7, "objects": [], "base_w": 1200, "base_h": 840}
        return answer

    open_big(tab, 9, 1)
    tab.edit_answer(f"**{NOTES}?*", older)
    start_pen(tab)
    draw(tab, "선 하나", *LINE)
    tab.click(pen("save"), name="다른 곳에서 먼저 저장함", ms=2000)
    tab.answer(f"**{NOTES}", 0, "")
    tab.click(pen("save"), name="끊김", ms=2000)
    tab.real_answer(f"**{NOTES}")
    tab.answer(f"**{NOTES}", 403, json.dumps({"success": False, "code": "PEN_FORBIDDEN"}))
    tab.click(pen("save"), name="권한이 없어짐", ms=2000)


def pen_no_right(tab: Tab) -> None:
    """펜을 쓸 수 없는 사람에게는 쓰기 단추가 없고, 지우기를 보내도 막힌다."""
    parts(tab, 12)
    tab.click(f"{card(12)} [data-pp-open]", name="크게 보기", ms=1500)
    body = {"order_id": 12, "drawing_key": key(12, 1), "seen_version": 1}
    tab.note("권한 없는 지우기", tab.page.evaluate(SEND, ["DELETE", NOTES, body]))
    tab.click("[data-pp-v-close]", name="크게 보기 닫기")


ASK, ASK_SEND, ASK_CLOSE, WHY = "[data-pp-v-req]", "[data-pp-rq-send]", "[data-pp-rq-close]", "[data-pp-rq-note]"


def ask_send(tab: Tab) -> None:
    """까닭 없이는 보내지 못한다. 도면을 바꿔 고르고 보내면 그 도면이 막힌다."""
    open_big(tab, 7)
    tab.click(ASK, name="수정 요청 창")
    tab.click(ASK_SEND, name="까닭 없이 보냄")
    tab.click('[data-pp-rq-no="1"]', name="1번 도면을 뺌")
    tab.click(ASK_SEND, name="도면 없이 보냄")
    tab.click('[data-pp-rq-no="2"]', name="2번 도면을 고름")
    tab.click(ASK_CLOSE, name="닫기")
    tab.click(ASK, name="다시 열기")
    tab.visible(WHY).first.fill("서랍 높이가 실측과 다릅니다")
    tab.click(ASK_SEND, name="보냄", ms=2000)
    tab.click("[data-pp-v-close]", name="크게 보기 닫기")
    again(tab)


def ask_with_pen(tab: Tab) -> None:
    """쓴 기록을 붙여 보낸다."""
    open_big(tab, 13)
    start_pen(tab)
    draw(tab, "선 하나", *LINE)
    tab.click(pen("save"), name="저장", ms=2500)
    tab.click("[data-pp-note-req]", name="기록을 붙인 요청 창", ms=1500)
    tab.visible(WHY).first.fill("표시한 곳을 고쳐 주세요")
    tab.click(ASK_SEND, name="보냄", ms=2500)
    again(tab)


def ask_refused(tab: Tab) -> None:
    """다른 창에서 먼저 보낸 도면은 서버가 거절한다. 끊기면 적은 것이 남는다."""
    open_big(tab, 11)
    tab.click(ASK, name="수정 요청 창")
    tab.visible(WHY).first.fill("길이가 다릅니다")
    tab.answer("**/production/drawing-request", 0, "")
    tab.click(ASK_SEND, name="끊김", ms=1500)
    tab.real_answer("**/production/drawing-request")
    send(tab, "먼저 보낸 요청", "/api/orders/11/production/drawing-request", {"targets": [{"sheet_id": "s11-1"}], "note": "먼저 보냄"})
    tab.click(ASK_SEND, name="이미 보낸 도면", ms=1500)
    tab.click(ASK_CLOSE, name="닫기")
    again(tab)
