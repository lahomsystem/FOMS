"""도면 마법사의 저장과 내보내기: 저장하면서 전달하고 도면방에 올리기, 자동 저장, 충돌, 비상 백업, 옛 판, 파일로 받기, 나가기.

저장하는 장면은 주문을 정말 고치므로 앞 장면이 남긴 것을 뒤 장면이 이어 쓴다. 묶음은 `drawing_wizard.py` 의 RUNS 가 부른다.
"""
from __future__ import annotations

import re

from tools.qa.behave.drawing_late_answer import hold_answer, let_go
from tools.qa.behave.drawing_wizard_desk import DRAFTS, IN_FACTORY, NEW_FORM, OLD_FORM, PUSH_ROAD, SENT, Desk
from tools.qa.behave.tab import Tab

SAVE_ROAD = re.compile(r"/drawing-wizard$")
#: 다른 창에서 먼저 저장한 것으로 만든다. 받은 그대로 다시 저장하므로 시트는 그대로이고 저장한 때만 바뀐다.
OTHER_WINDOW = """async order => {
  const road = `/api/orders/${order}/drawing-wizard`, held = (await (await fetch(road)).json()).data.state;
  const body = JSON.stringify({state: {v: 1, sheets: held.sheets}, base_updated_at: held.updated_at, auto: false});
  return (await fetch(road, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body})).status;
}"""


def someone_saved_first(tab: Tab, ui: str) -> None:
    """다른 창이 먼저 저장했을 때: 덮어쓰지 않기로 했다가, 새로 불러온다. 자동 저장은 멈춘다."""
    order = OLD_FORM if ui == "v1" else NEW_FORM
    desk = Desk(tab, order, ui)
    desk.open()
    tab.note("다른 창의 저장", tab.page.evaluate(OTHER_WINDOW, order))
    desk.write_cell("misc", "내가 고친 말")
    desk.autosave("자동 저장이 막힘")
    desk.refuse()
    desk.save_with(send=False, name="막힌 저장에서 취소")
    desk.note_asked()
    desk.save_with(send=False, name="막힌 저장에서 확인", ms=5000)
    desk.write_cell("misc", "다시 고친 말")
    desk.save_with(send=False, name="다시 저장")


def save_and_send(tab: Tab, ui: str) -> None:
    """[저장] 창의 갈래: 그만두기 · 저장만 · 전달까지 · 도면방까지 · 모든 시트."""
    desk = Desk(tab, DRAFTS, ui)
    desk.open()
    desk.write_cell("misc", f"저장만 {ui}")
    desk.click("#dws-btn-save", name="저장 창")
    desk.click("[data-savesend-cancel]", name="저장 창 닫기")
    desk.save_with(send=False, name="저장만")
    desk.write_cell("misc", f"전달까지 {ui}")
    desk.save_with(send=True, name="저장과 전달", ms=8000)
    desk.write_cell("misc", f"도면방까지 {ui}")
    desk.save_with(send=True, push=True, name="저장과 전달과 도면방", ms=9000)
    desk.write_cell("misc", f"모두 {ui}")
    desk.page.keyboard.press("Escape")
    desk.menu("dws-btn-save-all", "일괄 저장 창", 400)
    desk.click("[data-savesend-remember]", name="고른 것 기억하지 않기")
    if desk.page.locator('[data-savesend="push"]').is_checked():
        desk.click('[data-savesend-row="push"]', name="도면방 끄기")
    desk.click("[data-savesend-go]", name="모든 시트 저장과 전달", ms=10_000)
    desk.note_waiting()


def save_by_itself(tab: Tab, ui: str) -> None:
    """Ctrl+S, 자동 저장, 고친 것이 없을 때의 자동 저장, 저장이 안 될 때와 다시 하기."""
    desk = Desk(tab, OLD_FORM, ui)
    desk.open()
    desk.write_cell("drew", f"글쇠 {ui}")
    desk.keys("Control+s", name="글쇠로 저장", ms=5000)
    desk.autosave("고친 것 없는 자동 저장")
    desk.write_cell("drew", f"자동 {ui}")
    desk.autosave()
    desk.write_cell("drew", f"막힘 {ui}")
    tab.answer(SAVE_ROAD, 500, '{"success": false, "message": "저장소가 잠시 쉬어요"}')
    desk.autosave("자동 저장이 안 됨")
    desk.keys("Control+s", name="저장이 안 됨", ms=2500)
    tab.real_answer(SAVE_ROAD)
    desk.click('.dws-toast button:has-text("다시 시도")', name="다시 시도", ms=5000)
    desk.note_waiting()


def leave_and_come_back(tab: Tab, ui: str) -> None:
    """고치고 그냥 나갔다가 돌아와 비상 백업을 되살리거나 버리고, 나가기 단추로 나간다."""
    desk = Desk(tab, OLD_FORM, ui)
    desk.open()
    desk.write_cell("misc", "저장 안 한 말")
    tab.reload("그냥 새로고침")
    desk.snap("되살리기 띠", 2500)
    desk.click("#dws-btn-restore", name="되살리기", ms=1500)
    tab.reload("다시 새로고침")
    desk.snap("띠가 또 뜸", 2500)
    desk.click("#dws-btn-restore-discard", name="버리기", ms=1000)
    desk.write_cell("misc", "두고 나갈 말")
    desk.refuse()
    desk.click("#dws-btn-exit", name="나가지 않기", ms=800)
    desk.note_asked()
    desk.click("#dws-btn-exit", name="나가기", ms=3000)
    tab.back("뒤로 돌아오기", 3500)


def leave_while_saving(tab: Tab, ui: str) -> None:
    """저장하고 답이 오기 전에 나가기를 누른다."""
    desk = Desk(tab, OLD_FORM, ui)
    desk.open()
    desk.write_cell("misc", f"저장 중 {ui}")
    hold_answer(tab, "/drawing-wizard")
    desk.keys("Control+s", name="저장을 누르고 답을 기다림", ms=1500)
    desk.click("#dws-btn-exit", name="답이 오기 전에 나가기", ms=3000)
    desk.note_asked()
    let_go(tab, "답이 늦게 온 뒤")


def saved_drawings(tab: Tab, ui: str) -> None:
    """저장된 도면을 크게 보고 지우고, 옛 판을 불러온다."""
    desk = Desk(tab, SENT, ui)
    desk.open()
    desk.write_cell("misc", f"판 {ui}")
    desk.save_with(send=False, name="저장만")
    if ui == "v2":
        desk.click('[data-v2-tab="products"]', name="제품 탭")
    desk.click(".dws-pending-thumb", 0, name="크게 보기", ms=1500)
    desk.click("#dws-lightbox-close", name="크게 보기 닫기")
    desk.refuse()
    desk.click(".dws-pending-del", 0, name="지우지 않기", ms=1000)
    desk.note_asked()
    desk.click(".dws-pending-del", 0, name="저장된 도면 지우기", ms=2500)
    desk.note_waiting()
    if ui == "v1":
        desk.click("#dws-pending-toggle", name="저장된 도면 접기")
    _old_versions(desk, ui)
    desk.click("#dws-version-close", name="목록 닫기")
    _old_versions(desk, ui)
    desk.click(".dws-version-restore", 0, name="옛 판 불러오기", ms=2500)
    desk.save_with(send=False, name="불러온 판 저장")


def _old_versions(desk: Desk, ui: str) -> None:
    """옛 판 목록을 연다. 예전 화면은 내보내기 메뉴 안에 있다."""
    if ui == "v1":
        desk.press("#dws-btn-export")
    desk.menu("dws-btn-version-history", "옛 판 목록", 1500)


def take_files(tab: Tab, ui: str) -> None:
    """지금 시트와 모든 시트를 그림 파일로 받고, 도면방에 올린다."""
    desk = Desk(tab, SENT, ui)
    desk.open()
    opener = "#dws-btn-export" if ui == "v1" else "#dws-v2-more"
    inside = "#{}" if ui == "v1" else '#dws-v2-more-menu [data-v2-for="{}"]'
    if ui == "v1":
        desk.press(opener)
    desk.got_file("#dws-btn-export-png" if ui == "v1" else '[data-v2-for="dws-btn-export-png"]', "이 시트 받기")
    desk.press(opener)
    desk.got_file(inside.format("dws-btn-export-all"), "모든 시트 받기")
    desk.snap("모두 받은 뒤", 4000)
    desk.refuse()
    desk.menu("dws-btn-room-push", "도면방에 안 올리기", 2000)
    desk.note_asked()
    tab.answer(PUSH_ROAD, 200, '{"success": true, "message": "도면방에 올렸어요"}')
    desk.press("#dws-btn-room-push")
    desk.page.mouse.move(700, 500)
    desk.snap("도면방에 올리기", 3500)


def fix_in_factory(tab: Tab, ui: str) -> None:
    """생산 단계 주문을 고쳐 바로 반영한다. 전달 메모를 꼭 적어야 한다."""
    desk = Desk(tab, IN_FACTORY, ui)
    desk.open()
    desk.write_cell("misc", f"생산 중에 고침 {ui}")
    desk.save_with(send=True, name="메모 없이 전달", ms=1000)
    desk.page.fill("[data-savesend-note]", "문짝 높이를 고쳤어요")
    desk.click("[data-savesend-go]", name="메모 적고 전달", ms=10_000)
    desk.note_waiting()
