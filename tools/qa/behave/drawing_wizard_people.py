"""도면 마법사를 누가 어디서 여는지: 새/예전 화면 바꾸기, 완료한 주문의 AS 도면, 못 고치는 사람, 태블릿과 휴대폰.

묶음은 `drawing_wizard.py` 의 RUNS 가 부른다.
"""
from __future__ import annotations

from typing import Any

from tools.qa.behave.drawing_wizard_desk import AS_ASKED, AS_DONE, NEW_FORM, OLD_FORM, PUSH_ROAD, Desk
from tools.qa.behave.drawing_wizard_pictures import PHOTO
from tools.qa.behave.tab import Tab

#: 화면이 쓰는 저장 길로 바로 저장하고 상태 번호를 낸다.
POST = """async ([road, body]) => {
  const said = await fetch(road, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
  return `${said.status} ${(await said.text()).slice(0, 200)}`;
}"""


def swap_screens(tab: Tab) -> None:
    """예전 화면에서 고치다가 새 화면으로, 다시 예전 화면으로 간다. 고친 것은 먼저 저장되고, 고른 화면은 기억한다."""
    desk = Desk(tab, OLD_FORM, "v1")
    desk.open()
    desk.write_cell("misc", "화면 바꾸기 전에 고친 말")
    desk.click('[data-dws-ui-switch="v2"]', name="새 화면으로", ms=4500)
    desk.click('[data-dws-ui-switch="v1"]', name="예전 화면으로", ms=4500)
    Desk(tab, OLD_FORM).open("주소에 화면을 안 적고 열기")


def draw_for_as(tab: Tab, ui: str) -> None:
    """AS 도면을 빈 시트로 시작해 저장하고 도면방까지 보내고, 다시 보내는 까닭을 적는다."""
    desk = Desk(tab, AS_ASKED if ui == "v1" else AS_ASKED + 1, ui)
    desk.open()
    if tab.visible(".dws-as-dialog").count():
        desk.click("[data-as-close]", name="만들기 창 닫기")
        desk.open("다시 열기")
        desk.click("[data-as-make]", name="빈 시트 만들기", ms=1500)
    desk.drop(PHOTO, name="사진 한 장 놓기")
    desk.write_cell("misc", "문짝만 새로")
    desk.save_with(send=True, push=True, name="AS 저장과 전달과 도면방", ms=9000)
    desk.write_cell("misc", "문짝과 경첩 새로")
    tab.answer(PUSH_ROAD, 400, '{"success": false, "message": "재전송 까닭을 적어 주세요"}')
    desk.reply("경첩도 바꿔요")
    desk.save_with(send=True, push=True, name="AS 다시 보내기", ms=9000)
    desk.note_asked()


def copy_for_next_as(tab: Tab, ui: str) -> None:
    """앞 차수가 끝난 뒤 새 AS 를 접수한 주문: 앞 시트는 잠겨 있고, 베껴서 이번 차수 시트를 만든다."""
    order = AS_ASKED if ui == "v1" else AS_ASKED + 1
    desk = Desk(tab, order, ui)
    desk.open("앞 차수")
    for road, body in ((f"/api/orders/{order}/drawing/as/confirm", {}),
                       (f"/api/orders/{order}/as/register", {"as_content": "왼쪽 문도 처졌어요", "drawing_request": {"memo": "왼쪽 문짝"}})):
        tab.note("저장", tab.page.evaluate(POST, [road, body]))
    desk.open("새 차수")
    desk.click("[data-as-make]", name="베껴서 만들기", ms=1800)
    desk.write_cell("misc", "왼쪽 문짝")
    desk.click(".dws-tab", 0, name="잠긴 앞 시트", ms=1500)
    desk.click(".dws-tab-dup", 0, name="잠긴 시트 베끼기", ms=1500)
    desk.save_with(send=False, name="새 차수 저장")


def only_look(tab: Tab, ui: str) -> None:
    """못 고치는 사람이 연 화면: 시트를 옮겨 보고, 글쇠와 끌기가 아무것도 바꾸지 않는지 본다."""
    desk = Desk(tab, NEW_FORM, ui)
    desk.open()
    desk.click(".dws-tab", 1, name="둘째 시트", ms=1500)
    desk.click(".dws-tab", 0, name="첫 시트", ms=1500)
    desk.touch(740, 201, name="상자 눌러 보기")
    desk.drag((740, 201), (800, 300), name="끌어 보기")
    desk.keys("Control+a", "Delete", name="지워 보기")
    desk.keys("Control+s", name="글쇠로 저장해 보기", ms=1500)
    desk.keys("Control+0", name="화면에 맞추기")


def look_at_finished(tab: Tab) -> None:
    """AS 도면이 끝난 주문을 연다. 이번 차수가 없어 볼 수만 있다."""
    desk = Desk(tab, AS_DONE, "v1")
    desk.open()
    desk.keys("Control+s", name="글쇠로 저장해 보기", ms=1500)
    Desk(tab, AS_DONE, "v2").open("새 화면으로 열기")


def _two_fingers(desk: Desk, name: str, *moves: tuple[tuple[float, float], tuple[float, float]]) -> None:
    """두 손가락을 대고 차례로 옮긴 뒤 뗀다. 자리는 그림판 칸 한가운데에서 잰 화면 거리다."""
    box = desk.page.locator("#dws-canvas").bounding_box()
    left, top = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    wire: Any = desk.page.context.new_cdp_session(desk.page)
    for nth, pair in enumerate(moves):
        points = [{"x": left + x, "y": top + y, "id": finger} for finger, (x, y) in enumerate(pair)]
        wire.send("Input.dispatchTouchEvent", {"type": "touchMove" if nth else "touchStart", "touchPoints": points})
        desk.page.wait_for_timeout(60)
    wire.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    wire.detach()
    desk.snap(name, 900)


def by_finger(tab: Tab, ui: str) -> None:
    """태블릿과 휴대폰: 제품 서랍과 도구 메뉴를 열고, 두 손가락으로 옮기고 키운다."""
    desk = Desk(tab, NEW_FORM, ui)
    desk.open()
    if tab.visible("#dws-btn-panel").count():
        desk.click("#dws-btn-panel", name="제품 서랍 열기", ms=900)
        desk.later()
        size = desk.page.viewport_size
        desk.page.mouse.click(size["width"] - 12, size["height"] / 2)
        desk.snap("서랍 밖을 눌러 닫기", 900)
    if tab.visible("#dws-btn-tools").count():
        desk.click("#dws-btn-tools", name="도구 메뉴")
        desk.click("#dws-tools-menu [data-tools-for]", 0, name="도구 메뉴의 첫 단추", ms=900)
        desk.keys("Escape", name="메뉴 닫기")
    _two_fingers(desk, "두 손가락 옮기기", ((-60, 0), (60, 0)), ((-80, -30), (40, -30)), ((-110, -70), (10, -70)))
    _two_fingers(desk, "두 손가락 벌리기", ((-40, 0), (40, 0)), ((-70, 0), (70, 0)), ((-110, 0), (110, 0)))
    _two_fingers(desk, "두 손가락 오므리기", ((-110, 0), (110, 0)), ((-70, 0), (70, 0)), ((-40, 0), (40, 0)))
