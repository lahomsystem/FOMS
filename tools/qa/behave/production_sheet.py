"""생산 작업 시트 · 불량 · 바뀐 것 · 현장 알람 · 언어 바꾸기에서 누르고 적는 장면. 생산 화면의 옛 코드를 지울 때 함께 지운다.

보는 법은 `tab.py`, 부르는 법은 `same_actions.py` 맨 위에 있다. 첫 화면의 다른 탭은 여기서 보지 않는다.
묶음은 서버 하나에서 차례로 돌아 앞에서 저장한 것이 뒤에 남는다. 그래서 저장하는 묶음마다 다른 주문을 쓴다.
"""
from __future__ import annotations

from tools.qa.behave.production_sheet_tools import (  # noqa: F401  (LOOK 은 도구가 읽는다)
    HOME, LOOK, REFUSED, SAVE, SHEET, answer_window, elsewhere, leave, on_edit, on_floor, on_sheet, open_home, pass_time, renew, steady)
from tools.qa.behave.tab import Run, Tab

STEP, COMPLETE = '[data-foms-sheet-step="{}"]', "[data-foms-sheet-complete]"
YES, NO = "[data-foms-sheet-confirm-yes]", "[data-foms-sheet-confirm-no].foms-btn"
ACT = '[data-tablet-sheet-action="production-{}"]'
REASON_SEND, REASON_CLOSE = "[data-foms-reason-submit]", "[data-foms-reason-sheet] .foms-btn[data-foms-reason-close]"
PICK, PICK_NEXT, PICK_CLOSE = "[data-foms-rework-item]", "[data-foms-rework-next]", ".foms-btn[data-foms-rework-close]"
NEXT, PREV, BIG = "[data-foms-sheet-dwg-next]", "[data-foms-sheet-dwg-prev]", "[data-foms-sheet-dwg-open]"
REPORT = "[data-foms-defect-report{}]"
CHIP, SEND, MEMO, FILE = (REPORT.format(f"-{name}") for name in ("reason", "send", "memo", "file"))
PC_CELL, PC_ROW, PC_TOOL = '[data-foms-pc-sheet="{}"]', "[data-foms-pc-sheet-rows] button", "[data-foms-pc-sheet-tools] button"
PC_ACT, PC_CLOSE = '[data-foms-pc-sheet-act="{}"]', ".fpc-sheet__x"
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000"
                    "1ff89993d1d0000000049454e44ae426082")


# 작업 시트: 공정


def sheet_steps(tab: Tab) -> None:
    """도면이 없는 주문의 공정을 끝내고, 되돌리고, 모두 끝내 제작 완료까지 간다."""
    on_sheet(tab, 15)
    tab.click(COMPLETE, name="회색 제작 완료")
    tab.click(STEP.format("assemble"), name="조립 완료")
    tab.click(STEP.format("assemble"), name="조립 되돌리기")
    for key in ("assemble", "inspect"):
        tab.click(STEP.format(key), name=f"{key} 완료")
    tab.reload()
    tab.click(COMPLETE, name="제작 완료")
    answer_window(tab, NO, "그만두기")
    tab.click(COMPLETE, name="다시 제작 완료")
    renew(tab, YES, "제작 완료하기")


def sheet_rework_steps(tab: Tab) -> None:
    """도면이 없는 주문은 다시 할 공정을 고른다."""
    on_sheet(tab, 15)
    tab.click(ACT.format("rework"), name="수정 제작")
    answer_window(tab, PICK, "첫 공정 고르기", 700)
    tab.click(PICK_NEXT, name="다음")
    pass_time(tab)
    renew(tab, REASON_SEND, "수정 제작하기")


def sheet_steps_refused(tab: Tab) -> None:
    """공정 저장이 안 되면 칸을 그대로 두고 까닭을 적는다."""
    on_sheet(tab, 15)
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer(f"{SAVE}15/production/steps", status, REFUSED)
        tab.click(STEP.format("assemble"), name=f"{name}: 조립")
        tab.real_answer(f"{SAVE}15/production/steps")
    elsewhere(tab, "/api/orders/15/production/hold", {"active": True, "reason": "다른 기기에서 보류"})
    tab.click(STEP.format("assemble"), name="그사이 보류된 주문의 조립")
    elsewhere(tab, "/api/orders/15/production/hold", {"active": False})
    tab.reload()
    done = STEP.format("assemble") + '[aria-pressed="true"]'
    if tab.visible(done).count():  # 보류 스위치를 켜면 보류한 주문도 공정을 저장한다. 다음 장면을 위해 처음대로 돌려놓는다.
        tab.click(done, name="조립 되돌리기")


def sheet_no_right(tab: Tab) -> None:
    """공정을 고칠 수 없는 직원의 잠긴 칸. 풀린 화면이 남아 있어도 서버가 막는다."""
    on_sheet(tab, 15)
    tab.page.locator(STEP.format("assemble")).evaluate("one => one.click()")
    tab.snap("잠긴 조립")
    tab.page.evaluate("document.querySelectorAll('[data-foms-sheet-step]').forEach(one => one.removeAttribute('aria-disabled'))")
    tab.click(STEP.format("assemble"), name="풀린 채 남은 조립")
    tab.reload()


def sheet_lines(tab: Tab) -> None:
    """도면마다 끝내는 주문. 공정 줄은 그 파트의 도면으로 가고, 기록은 펼쳤다 접는다. 다른 기기에서 도면을 맡은 것은 다시 열면 보인다."""
    on_sheet(tab, 1)
    tab.click(COMPLETE, name="회색 제작 완료")
    tab.click("[data-foms-sheet-loglink]", name="기록 펴기")
    tab.click("[data-foms-sheet-loglink]", name="기록 접기")
    elsewhere(tab, "/api/production/part-marks", {
        "order_id": 1, "drawing_key": "orders/1/drawing/3.png", "part": "cut", "action": "take", "seen": "none"})
    tab.reload("도면을 맡은 뒤 새로고침")
    tab.click("[data-foms-sheet-loglink]", name="기록 다시 펴기")
    tab.press('[data-foms-sheet-line="cut"]', ms=1800)
    tab.note("재단 줄이 연 곳", tab.page.url.removeprefix(tab.base))
    tab.forget()


def swipe(tab: Tab, name: str, across: int, down: int = 0) -> None:
    """큰 도면을 손가락으로 민다."""
    tab.page.locator(BIG).evaluate("""(node, [across, down]) => {
        const finger = (x, y) => new Touch({identifier: 1, target: node, clientX: x, clientY: y});
        const send = (kind, touches, changed) => node.dispatchEvent(new TouchEvent(kind, {bubbles: true, cancelable: true, touches, changedTouches: changed}));
        send('touchstart', [finger(400, 300)], [finger(400, 300)]);
        send('touchmove', [finger(400 + across, 300 + down)], [finger(400 + across, 300 + down)]);
        send('touchend', [], [finger(400 + across, 300 + down)]);
    }""", [across, down])
    tab.snap(name)


def sheet_drawings(tab: Tab) -> None:
    """단추 · 작은 그림 · 화살표 · 밀기로 도면을 넘기고 크게 본다."""
    on_sheet(tab, 4)
    for name, target in (("다음", NEXT), ("또 다음", NEXT), ("앞", PREV)):
        tab.click(target, name=name)
    tab.click("[data-foms-sheet-dwg-th]", 3, name="넷째 그림")
    tab.click(NEXT, name="끝에서 다음")
    tab.key("ArrowLeft")
    tab.key("ArrowRight")
    if tab.page.viewport_size["width"] < 1300:
        swipe(tab, "왼쪽으로 밀기", -120)
        swipe(tab, "오른쪽으로 밀기", 120)
        swipe(tab, "조금만 밀기", -20)
        swipe(tab, "아래로 밀기", -40, 200)
        pass_time(tab)
    tab.click(BIG, name="크게 보기", ms=1500)
    tab.key("Escape")


# 작업 시트: 보류 · 시작 · 완료 취소 · 수정 제작


def sheet_hold(tab: Tab) -> None:
    """보류를 걸고 푼다. 보류한 채로 제작 완료를 누르면 먼저 묻는다."""
    on_sheet(tab, 14)
    tab.click('[data-hold-do="hold"]', name="보류 창", ms=1200)
    tab.key("Escape", name="Esc 로 닫기")
    tab.click('[data-hold-do="hold"]', name="다시 보류 창", ms=1200)
    tab.click("label.hd-r", 0, name="까닭 첫째")
    renew(tab, '[data-press="ok"]', "보류하기")
    tab.click(COMPLETE, name="보류한 채 제작 완료", ms=1500)
    tab.key("Escape", name="Esc")
    tab.click('[data-hold-do="free"]', name="보류 푸는 창", ms=1200)
    renew(tab, '[data-press="ok"]', "보류 풀기")


def sheet_start(tab: Tab) -> None:
    """제작을 시작하고, 사유를 적어 시작을 취소한다."""
    on_sheet(tab, 34)
    tab.click(ACT.format("start"), name="제작 시작")
    renew(tab, YES, "시작하기")
    tab.click(ACT.format("cancel"), name="시작 취소")
    tab.click(REASON_CLOSE, name="사유 창 닫기")
    tab.click(ACT.format("cancel"), name="다시 시작 취소")
    tab.page.fill("[data-foms-reason-detail]", "도면을 다시 봅니다")
    renew(tab, REASON_SEND, "시작 취소하기")


def sheet_rework(tab: Tab) -> None:
    """수정 제작할 도면을 고르고 사유를 적어 다시 만든다. 첫 저장은 거절된다."""
    on_sheet(tab, 32)
    tab.click(ACT.format("rework"), name="수정 제작")
    answer_window(tab, PICK, "첫 도면 고르기", 700)
    tab.click(PICK, name="첫 도면 풀기")
    tab.click(PICK, 1, name="둘째 도면 고르기")
    tab.key("Tab")
    tab.click(PICK_CLOSE, name="창 닫기")
    tab.click(ACT.format("rework"), name="다시 열기")
    answer_window(tab, PICK, "첫 도면 고르기", 700)
    tab.click(PICK_NEXT, name="다음")
    pass_time(tab)
    tab.page.fill("[data-foms-reason-detail]", "문짝 색이 다릅니다")
    tab.answer(f"{SAVE}32/production/rework", 409, REFUSED)
    tab.click(REASON_SEND, name="거절된 수정 제작", ms=1500)
    tab.real_answer(f"{SAVE}32/production/rework")
    tab.reload()


def sheet_rework_saved(tab: Tab) -> None:
    """수정 제작을 저장하고, 새로 뜬 화면에서 공정과 알림 줄을 본다."""
    on_sheet(tab, 32)
    tab.press(ACT.format("rework"))
    pass_time(tab)
    tab.press(PICK)
    tab.press(PICK_NEXT)
    pass_time(tab)
    renew(tab, REASON_SEND, "수정 제작하기")
    tab.reload()


def sheet_undo_complete(tab: Tab) -> None:
    """완료를 취소한다. 도면이 여럿이면 무엇을 취소할지 고르고, 한 장이면 묻기만 한다."""
    undo = ACT.format("uncomplete")
    on_sheet(tab, 23)
    tab.click(undo, name="재시공 중인 주문의 완료 취소")
    answer_window(tab, PICK, "첫 도면 고르기", 700)
    tab.key("Escape")
    tab.click(undo, name="다시 열기")
    answer_window(tab, PICK, "첫 도면 고르기", 700)
    renew(tab, PICK_NEXT, "완료 취소하기")
    on_sheet(tab, 17)
    tab.click(undo, name="한 장짜리 완료 취소")
    renew(tab, YES, "완료 취소하기")


def sheet_dates(tab: Tab) -> None:
    """날마다 끝내는 주문. 날을 옮겨 보고, 끝내고, 취소한다. 그사이 다른 기기에서 끝낸 날도 본다."""
    day = "[data-foms-sheet-date]"
    on_sheet(tab, 36)
    tab.click(day, name="첫날 제작 완료")
    answer_window(tab, NO, "닫기")
    tab.click(day, name="다시 첫날")
    renew(tab, YES, "첫날 끝내기")
    tab.click(day, name="끝낸 날 취소")
    renew(tab, YES, "취소하기")
    tab.click("[data-foms-sheet-days] a", 1, name="둘째 날 도면", ms=1800)
    elsewhere(tab, "/api/orders/36/production/hold", {"active": True, "reason": "다른 기기에서 보류"})
    tab.click(day, name="그사이 보류된 주문")
    answer_window(tab, YES, "거절되는 완료", 2000)


def sheet_factories(tab: Tab) -> None:
    """공장마다 끝내는 주문. 아직 안 끝난 공장은 까닭만 보인다."""
    factory = "[data-foms-sheet-factory]"
    on_sheet(tab, 4)
    tab.click(factory, name="덜 끝난 공장")
    on_sheet(tab, 37)
    tab.click(factory, name="1공장 제작 완료")
    renew(tab, YES, "1공장 끝내기")
    tab.click(factory, name="남은 단추")
    renew(tab, YES, "그 단추 하기")
    tab.reload()


# 불량 알리기 창


def _picture(tab: Tab, name: str, kind: str = "image/png") -> None:
    tab.page.locator(FILE).set_input_files([{"name": name, "mimeType": kind, "buffer": PNG}])
    tab.snap(f"사진 {name}")


def defect_fill(tab: Tab) -> None:
    """고르고, 적고, 사진을 넣었다 뺀다. 닫았다 다시 열면 비어 있다. 메모만 붙여 알린다."""
    on_sheet(tab, 9)
    tab.click("[data-foms-defect-open]", name="창 열기")
    tab.click(SEND, name="고르지 않고 알리기")
    tab.click(CHIP, 0, name="첫 사유")
    tab.click(CHIP, 1, name="둘째 사유")
    _picture(tab, "불량.txt", "text/plain")
    _picture(tab, "불량.png")
    tab.click(REPORT.format("-drop"), name="사진 빼기")
    tab.page.fill(MEMO, "모서리가 깨졌습니다")
    tab.key("Tab", name="Tab", on=SEND)
    tab.key("Escape", name="Esc 로 닫기", on=MEMO)
    tab.click("[data-foms-defect-open]", name="다시 열기")
    tab.click(CHIP, 2, name="셋째 사유")
    tab.page.fill(MEMO, "두 장째입니다")
    tab.click(SEND, name="알리기", ms=2000)
    tab.reload()


def defect_photo(tab: Tab) -> None:
    """사진을 붙여 알린다."""
    on_sheet(tab, 10)
    tab.click("[data-foms-defect-open]", name="창 열기")
    tab.click(CHIP, 0, name="첫 사유")
    _picture(tab, "불량.png")
    tab.click(SEND, name="사진과 함께 알리기", ms=3500)
    tab.go(f"{HOME}?tab=defects", "불량 탭")


def defect_not_sent(tab: Tab) -> None:
    """사진을 못 올리면 알리지 않는다. 저장이 거절되거나 끊기면 창에 까닭을 남기고, 다시 누르면 들어간다."""
    on_sheet(tab, 11)
    tab.click("[data-foms-defect-open]", name="창 열기")
    tab.click(CHIP, 3, name="넷째 사유")
    _picture(tab, "불량.png")
    tab.answer("**/api/orders/11/attachments**", 500, REFUSED)
    tab.click(SEND, name="사진이 안 올라감", ms=3500)
    tab.real_answer("**/api/orders/11/attachments**")
    tab.click(REPORT.format("-drop"), name="사진 빼기")
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer(f"{SAVE}11/production/defect", status, REFUSED)
        tab.click(SEND, name=f"{name}: 알리기", ms=2000)
        tab.real_answer(f"{SAVE}11/production/defect")
    tab.click(SEND, name="다시 알리기", ms=2000)


# 불량 탭 · 바뀐 것


def _row(number: int, action: str) -> str:
    return f'[data-foms-defect-list] [data-order-id="{number}"] [data-foms-defect-act="{action}"]'


def defect_tab(tab: Tab) -> None:
    """처리하고, 되돌린다. 저장이 안 되면 줄이 돌아온다. 사진은 크게 본다."""
    if tab.page.viewport_size["width"] >= 1300:
        on_edit(tab, f"{HOME}?tab=defects", "불량 탭")
    else:
        on_floor(tab, f"{HOME}?tab=defects", "불량 탭")
    tab.click(_row(7, "resolve"), name="처리했어요")
    tab.click(_row(7, "unresolve"), name="처리 취소")
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer("**/production/defects/*/resolve", status, REFUSED)
        tab.click(_row(7, "resolve"), name=f"{name}: 처리")
        tab.real_answer("**/production/defects/*/resolve")
    tab.go(f"{HOME}?tab=defects", "다시 연 불량 탭")
    tab.click("[data-foms-defect-photo]", name="사진 크게 보기", ms=1500)
    tab.key("Escape")


def defect_tab_viewer(tab: Tab) -> None:
    """처리할 수 없는 직원에게는 단추가 없다."""
    on_floor(tab, f"{HOME}?tab=defects", "불량 탭")
    tab.click("[data-foms-defect-photo]", name="사진 크게 보기", ms=1500)
    tab.key("Escape")


def changes(tab: Tab) -> None:
    """바뀐 것을 확인한다. 첫 저장은 거절된다."""
    acknowledge = '[data-kanban-action="change-ack"][data-order-id="10"]'
    on_floor(tab, f"{HOME}?tab=changes", "바뀐 것")
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer(f"{SAVE}10/production/change-ack", status, REFUSED)
        tab.click(acknowledge, name=f"{name}: 확인", ms=1500)
        tab.real_answer(f"{SAVE}10/production/change-ack")
    tab.click(acknowledge, name="확인했어요", ms=1500)
    tab.go(f"{HOME}?tab=changes", "다시 연 바뀐 것")


def sheet_changes(tab: Tab) -> None:
    """작업 시트에서 바뀐 것을 확인한다."""
    on_sheet(tab, 10)
    tab.answer(f"{SAVE}10/production/change-ack", 500, REFUSED)
    tab.click('[data-kanban-action="change-ack"]', name="고장: 확인", ms=1500)
    tab.real_answer(f"{SAVE}10/production/change-ack")
    renew(tab, '[data-kanban-action="change-ack"]', "확인했어요")


# PC 의 도면 목록 창


def pc_look(tab: Tab) -> None:
    """[고치기]를 켜지 않으면 보기만 한다. 목록을 못 받으면 까닭을 적는다."""
    on_floor(tab, f"{SHEET}1", "작업 시트 1")
    for part in ("cut", "assemble"):
        tab.click(PC_CELL.format(part), name=f"{part} 목록", ms=1500)
        tab.click(PC_CLOSE, name="닫기")
    tab.key("Enter", name="Enter 로 열기", on=PC_CELL.format("inspect"), ms=1500)
    tab.key("Escape")
    tab.answer("**/part-sheet**", 500, REFUSED)
    tab.click(PC_CELL.format("cut"), name="목록을 못 받음", ms=1500)


def pc_check(tab: Tab) -> None:
    """도면을 끝내고, 되돌린다. 닫으면 시트의 공정 칸이 따라 바뀐다."""
    on_edit(tab, f"{SHEET}12", "작업 시트 12")
    tab.click(PC_CELL.format("cut"), name="재단 목록", ms=1500)
    tab.click(PC_ROW, 0, name="첫 도면", ms=2000)
    tab.click(PC_ROW, 0, name="첫 도면 되돌리기", ms=2000)
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer("**/api/production/part-marks", status, REFUSED)
        tab.click(PC_ROW, 0, name=f"{name}: 첫 도면", ms=2000)
        tab.real_answer("**/api/production/part-marks")
    tab.click(PC_CLOSE, name="닫기", ms=2000)


def pc_late(tab: Tab) -> None:
    """목록을 연 뒤 다른 기기에서 먼저 바꾼 도면. 똑같이 끝낸 것은 그대로 받고, 달라진 것은 서버가 막는다."""
    drawing = "orders/7/drawing/{}.png"
    on_edit(tab, f"{SHEET}7", "작업 시트 7")
    tab.click(PC_CELL.format("cut"), name="재단 목록", ms=1500)
    for number, name, actions in ((2, "이미 끝난 도면", ("check",)), (1, "그사이 달라진 도면", ("undo", "check"))):
        for action in actions:
            elsewhere(tab, "/api/production/part-marks", {
                "order_id": 7, "drawing_key": drawing.format(number), "part": "cut", "action": action,
                "seen": "basic" if action == "undo" else "none"})
        tab.click(f'{PC_ROW}[data-key="{drawing.format(number)}"]', name=name, ms=2000)
    tab.click(PC_CLOSE, name="닫기", ms=2000)


def pc_finish(tab: Tab) -> None:
    """마지막 검수를 끝내면 제작 완료를 묻는다. 나중에 하고, 다시 끝내 제작 완료한다."""
    on_edit(tab, f"{SHEET}16", "작업 시트 16")
    tab.click(PC_CELL.format("inspect"), name="검수 목록", ms=1500)
    for turn in ("한 번", "두 번"):
        tab.click(PC_ROW, 0, name=f"{turn}: 검수 취소", ms=2000)
        tab.click(PC_ROW, 0, name=f"{turn}: 검수 완료", ms=2000)
        if turn == "한 번":
            tab.click(PC_ACT.format("ask-no"), name="나중에")
    tab.click(PC_ACT.format("ask-yes"), name="제작 완료", ms=4500)
    renew(tab, PC_CLOSE, "닫기")


def pc_steps(tab: Tab) -> None:
    """PC 에서도 도면이 없는 주문은 공정 칸을 바로 누르고, 불량 창을 쓴다."""
    on_edit(tab, f"{SHEET}13", "작업 시트 13")
    tab.click("[data-foms-defect-open]", name="불량 창")
    tab.click(CHIP, 0, name="첫 사유")
    tab.click(SEND, name="알리기", ms=2000)
    renew(tab, '[data-foms-prod-edit="off"]', "고치기 끄기")


# 현장 알람 · 언어


def alarm(tab: Tab) -> None:
    """남은 알람을 하나씩 [확인]한다. 첫 확인은 저장되지 않는다. 마지막 것을 확인하면 그 주문으로 간다."""
    ok = "#foms-urgent-alert .foms-urgent-alert__btn"
    open_home(tab)
    leave(tab)
    tab.go(HOME)
    tab.answer("**/erp/api/notifications/*/ack", 500, REFUSED)
    tab.click(ok, name="저장되지 않은 확인", ms=1500)
    tab.real_answer("**/erp/api/notifications/*/ack")
    for name, button in (("창", ok), ("띠", ".foms-floor-band__ok")):
        for turn in range(6):
            if not tab.visible(button).count():
                break
            tab.click(button, name=f"{name} {turn + 1}번째 확인", ms=3000)
    tab.go(HOME, "다시 열기")
    tab.click("[data-foms-floor-sound]", name="소리 단추")


def speak(tab: Tab, language: str, name: str) -> None:
    """말을 바꾼다. 새로 뜬 화면은 맨 위로 올려 놓고 적는다."""
    tab.press(f'[data-foms-prod-lang-set] [data-lang="{language}"]', ms=3500)
    tab.page.wait_for_load_state("load")
    tab.page.evaluate("scrollTo(0, 0)")
    tab.snap(name)


def language(tab: Tab) -> None:
    """화면 말을 영어로 바꾸고, 작업 시트까지 본 뒤 한국어로 돌아온다. 첫 저장은 거절된다."""
    on_floor(tab, HOME, "첫 화면")
    tab.answer("**/api/production/lang", 500, REFUSED)
    speak(tab, "en", "바뀌지 않은 영어")
    tab.real_answer("**/api/production/lang")
    speak(tab, "en", "영어")
    tab.go(f"{SHEET}15", "영어 작업 시트")
    tab.go(HOME, "영어 첫 화면")
    speak(tab, "ko", "한국어")


#: 차례대로 돈다. 알람은 뒤의 묶음이 더 만들기 전에 먼저 보고, 불량 사진은 `defect_photo` 가 남긴 것을 뒤의 묶음이 본다.
_PLAN = [
    Run("helper", "tablet", alarm),
    Run("cutter", "tablet", sheet_no_right),
    *(Run("lead", "tablet", act) for act in (
        sheet_drawings, sheet_lines, sheet_steps_refused, sheet_steps, sheet_rework_steps, sheet_hold, sheet_start, sheet_rework, sheet_rework_saved,
        sheet_undo_complete, sheet_factories, sheet_dates, defect_fill, defect_photo, defect_not_sent, defect_tab)),
    Run("cutter", "tablet", defect_tab_viewer),
    Run("lead", "pc", defect_tab),
    Run("lead", "pc", sheet_drawings),
    *(Run("lead", "pc", act) for act in (pc_look, pc_check, pc_late, pc_finish, pc_steps)),
    Run("cutter", "tablet", sheet_changes),
    Run("lead", "tablet", changes),
    Run("english", "tablet", language),
    Run("cutter", "tablet", language),
]
RUNS = [Run(run.who, run.size, steady(run.act)) for run in _PLAN]
