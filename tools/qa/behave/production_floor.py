"""생산 현장 화면에서 누르고 적는 장면. 보는 법은 `tab.py`, 부르는 법은 `same_actions.py` 맨 위에 있다. 생산 화면의 옛 코드를 지울 때 함께 지운다.

이름은 다섯으로 시작한다: board_(도면 카드) · steps_(남은 공정 탭) · sheet_(작업 시트의 공장 · 날짜별 제작 완료) · pen_(도면에 쓰는 펜) · ask_(도면팀에 수정 요청).
묶음은 서버 하나에서 차례로 돌아 앞에서 저장한 것이 뒤에 남는다. 그래서 저장하는 묶음마다 다른 주문을 쓰고, 카드는 주문 번호와 장 번호로 고른다.
"""
from __future__ import annotations

import json
from contextlib import suppress
from typing import Any

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

HOME, SHEET = "/erp/production/home", "/erp/production/sheet/"
MARKS = "/api/production/part-marks"
WHOLE = ("[data-foms-prod-home]", "[data-foms-prod-sheet-page]", "[data-foms-reason-sheet]", "[data-foms-sheet-confirm]")
#: 새 화면이 묶음마다 남기는 시작 표시와, 펜 스크립트의 주소. 화면에 드러나지 않는다.
STARTED = ("as-done", "board", "days", "edit", "flow", "home", "pen-owners", "request", "request-image", "sheet", "sheet-date", "sheet-factory",
           "sheet-page", "sheet-rework", "step-confirm", "steps")
PEN_FILES = ("erase", "ink", "js", "live", "mag", "mag-fwd", "native", "rec", "touch", "white")
LOOK = Look(page=HOME, quiet=("/api/notices", "notif", "favicon.ico"), rest=900, screen=Screen(whole=WHOLE, texts=WHOLE[:2], styled=True, unseen=(
    "class", "style", "hidden", *(f"data-started-{name}" for name in STARTED), *(f"data-pp-pen-{name}" for name in PEN_FILES))))
#: 저장 요청을 보내고 받은 답을 [번호, 거절한 까닭] 으로 돌려준다.
SEND = """async ([method, url, body]) => {
    const answer = await fetch(url, {method, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    return [answer.status, (await answer.json()).error || ''];
}"""
RUN, CLOSE = "[data-pp-modal] .foms-prod-change-modal__foot [data-pp-modal-run]", "[data-pp-modal-close]"
YES, NO = "[data-foms-sheet-confirm-yes]", ".foms-btn[data-foms-sheet-confirm-no]"
ALARM_OK = ".foms-urgent-alert__btn:not(.foms-urgent-alert__open)"
REASON, REASON_OK = "[data-foms-reason-detail]", "[data-foms-reason-submit]"
#: 확인 창이 막 열리면 잘못 누른 것을 잠깐(0.4 ~ 0.8초) 버린다.
GUARD = 1100


#: 저장 번호에 섞는 무작위 수를 늘 같게 한다. 천천히 받는 그림은 바로 받게 해 그림 높이와 굴린 자리가 받는 때에 따라 달라지지 않게 한다.
#: 받은 뒤에는 표시를 제자리로 돌려 둔다.
STEADY = """Math.random = () => 0.5;
const soon = (image) => {
  if (image.loading !== 'lazy' || image.complete && image.naturalWidth) return;
  const back = () => { image.loading = 'lazy'; };
  image.addEventListener('load', back, { once: true });
  image.addEventListener('error', back, { once: true });
  image.loading = 'eager';
};
new MutationObserver((changes) => changes.forEach((change) => change.addedNodes.forEach((node) => {
  if (node instanceof HTMLImageElement) soon(node);
  else if (node instanceof Element) node.querySelectorAll('img').forEach(soon);
}))).observe(document, { childList: true, subtree: true });"""


def steady(tab: Tab) -> None:
    tab.page.add_init_script(STEADY)


def later(tab: Tab) -> None:
    """멈춰 둔 시계를 1초 뒤로 돌린다. 화면은 시계를 보고 두 번 누른 것을 버리므로 멈춘 채로는 확인 창이 풀리지 않는다."""
    tab.page.clock.set_fixed_time(tab.page.evaluate("Date.now()") / 1000 + 1)


def settle(tab: Tab) -> None:
    """늦게 받는 숫자와 고른 줄로 굴리기가 끝나기를 기다린다."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    with suppress(PlaywrightTimeoutError):
        tab.page.wait_for_load_state("networkidle", timeout=5000)


def show(tab: Tab, address: str, name: str) -> None:
    """태블릿에서 연다. 첫 화면을 먼저 열어 기기 표시를 남겨야 저장 단추가 나온다. 그때 뜨는 현장 알람은 모두 확인해 화면을 가리지 않게 한다."""
    tab.new_page(HOME, steady)
    settle(tab)
    while tab.visible(ALARM_OK).count():
        tab.press(ALARM_OK, ms=700)
    tab.forget()
    tab.page.goto(tab.base + address, wait_until="load")
    settle(tab)
    tab.page.evaluate("scrollTo(0, 0)")
    tab.snap(name)


def home(tab: Tab, query: str, name: str) -> None:
    show(tab, f"{HOME}?{query}", name)


def parts(tab: Tab, number: int, name: str = "") -> None:
    """그 주문이 있는 도면 카드 판."""
    home(tab, f"tab=parts&order={number}", name or f"도면 카드 {number}")


def mine(tab: Tab) -> None:
    """제가 맡은 도면만 모은 판. 시작한 카드는 날짜 판에서 이리로 옮겨 온다."""
    home(tab, "tab=mine", "내 공정")


def sheet(tab: Tab, number: int) -> None:
    show(tab, f"{SHEET}{number}", f"작업 시트 {number}")


def send(tab: Tab, name: str, path: str, body: Any) -> None:
    """화면을 거치지 않고 저장 요청을 보내고 답을 적는다. 다른 창에서 먼저 고친 것이 된다."""
    tab.note(name, tab.page.evaluate(SEND, ["POST", path, body]))


def key(number: int, page: int) -> str:
    return f"orders/{number}/drawing/{page}.png"


def card(number: int, page: int = 1) -> str:
    return f':is([data-pp-card], [data-pp-away])[data-order-id="{number}"][data-no="{page}"]'


def act(tab: Tab, where: str, action: str, name: str) -> None:
    """카드의 단추를 눌러 확인 창을 연다."""
    tab.click(f'{where} [data-pp-act="{action}"]', name=f"{name}: 창 열기", ms=GUARD)
    later(tab)


def save(tab: Tab, where: str, action: str, name: str) -> None:
    """카드의 단추를 누르고 확인 창에서 저장한다."""
    act(tab, where, action, name)
    tab.click(RUN, name=f"{name}: 저장", ms=1500)


def swap_body(tab: Tab, pattern: str, change: dict[str, Any]) -> None:
    """화면이 보내는 본문의 몇 칸을 바꿔 서버가 정말로 거절하게 한다."""
    tab.page.route(pattern, lambda route: route.continue_(post_data=json.dumps({**route.request.post_data_json, **change})))


# 도면 카드

def board_take(tab: Tab) -> None:
    """맡고, 끝내고, 하나씩 되돌린다. 그만두면 아무것도 저장하지 않는다."""
    parts(tab, 9)
    act(tab, card(9), "take", "그만둔 시작")
    tab.click(CLOSE, name="닫기")
    save(tab, card(9), "take", "시작")
    mine(tab)
    save(tab, card(9), "done", "완료")
    parts(tab, 9)
    tab.click('[data-pp-view="done"]', name="완료만 보기")
    save(tab, card(9), "undo", "완료 취소")
    mine(tab)
    save(tab, card(9), "release", "시작 취소")


def board_basic(tab: Tab) -> None:
    """재단 없이 '기본'으로 하고 취소한다. 다른 장은 시작해 둔다."""
    parts(tab, 9)
    save(tab, card(9), "basic", "기본")
    save(tab, card(9), "undo", "기본 취소")
    save(tab, card(9, 2), "take", "둘째 장 시작")
    tab.reload()


def board_first(tab: Tab) -> None:
    """첫 도면을 시작하면 제작이 함께 시작되고, 취소하면 함께 취소된다."""
    parts(tab, 2)
    save(tab, card(2), "take", "첫 도면 시작")
    mine(tab)
    save(tab, card(2), "release", "첫 도면 시작 취소")


def board_together(tab: Tab) -> None:
    """남이 하는 도면을 같이 하고, 제 몫만 끝내고 되돌린다. 남의 도면을 제 것으로 바꾸기도 한다."""
    parts(tab, 1)
    save(tab, card(1, 2), "join", "같이 작업")
    mine(tab)
    save(tab, card(1, 2), "done", "내 몫 완료")
    parts(tab, 1)
    save(tab, card(1, 2), "undo", "내 몫 되돌리기")
    parts(tab, 10)
    save(tab, card(10), "held", "담당을 나로 바꾸기")


def board_lead(tab: Tab) -> None:
    """반장이 담당을 다른 사람으로 바꾸고, 시작을 취소하고, 바로 완료하고, 대신 완료한다."""
    parts(tab, 14)
    act(tab, card(14), "held", "남의 도면")
    tab.click('[data-pp-choice="give"]', name="받을 사람 고르기", ms=GUARD)
    tab.click("[data-pp-who]", name="첫 사람 고름")
    tab.click("[data-pp-who]", 1, name="둘째 사람 고름")
    tab.click(RUN, name="담당 바꾸기", ms=1500)
    act(tab, card(14), "held", "바뀐 도면")
    tab.click('[data-pp-choice="remove"]', name="시작 취소", ms=1500)
    act(tab, card(14), "take", "아무도 안 맡은 도면")
    tab.click("[data-pp-direct]", name="바로 완료", ms=1500)
    save(tab, card(14), "undo", "완료 취소")
    save(tab, card(14), "check", "대신 완료")
    tab.reload()


def board_bulk(tab: Tab) -> None:
    """그날 남은 도면을 한꺼번에 '기본'으로 한다."""
    parts(tab, 33)
    act(tab, "[data-pp-pane]", "bulk", "한꺼번에")
    tab.click(CLOSE, name="닫기")
    save(tab, "[data-pp-pane]", "bulk", "한꺼번에")
    tab.reload()


def board_lost(tab: Tab) -> None:
    """창을 열어 둔 사이 다른 창에서 먼저 바꿨다. 서버가 거절하고 카드는 지금 모습이 된다."""
    parts(tab, 9)
    act(tab, card(9, 3), "take", "낡은 창")
    send(tab, "먼저 기본", MARKS, {"order_id": 9, "drawing_key": key(9, 3), "part": "cut", "action": "basic", "seen": "none"})
    tab.click(RUN, name="낡은 창에서 저장", ms=1500)
    tab.click(CLOSE, name="닫기")
    act(tab, card(9, 3), "undo", "기본 취소 낡은 창")
    send(tab, "먼저 취소", MARKS, {"order_id": 9, "drawing_key": key(9, 3), "part": "cut", "action": "undo", "seen": "basic"})
    tab.click(RUN, name="이미 취소된 것을 저장", ms=1500)
    tab.reload()


def board_refused(tab: Tab) -> None:
    """제 파트가 아니면 서버가 막는다. 연결이 끊기거나 고장이면 창에 까닭이 남고, 다시 누르면 된다."""
    parts(tab, 7)
    act(tab, card(7, 2), "take", "시작")
    swap_body(tab, f"**{MARKS}", {"part": "assemble"})
    tab.click(RUN, name="남의 파트라 막힘", ms=1500)
    tab.click(CLOSE, name="닫기")
    tab.page.unroute(f"**{MARKS}")
    act(tab, card(7, 2), "take", "다시 시작")
    for name, status in (("끊김", 0), ("고장", 500)):
        tab.answer(f"**{MARKS}", status, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
        tab.click(RUN, name=name, ms=1500)
        tab.real_answer(f"**{MARKS}")
    tab.click(RUN, name="다시 눌러 저장", ms=1500)


def board_viewer(tab: Tab) -> None:
    """보기만 하는 사람에게는 단추가 없고, 요청을 보내도 막힌다."""
    parts(tab, 9)
    send(tab, "권한 없는 시작", MARKS, {"order_id": 9, "drawing_key": key(9, 1), "part": "cut", "action": "take", "seen": "none"})
    tab.click(f"{card(9)} [data-pp-open]", name="크게 보기")
    tab.click('[data-pp-v-step="1"]', name="다음 장")
    tab.key("Escape")


def board_on_hold(tab: Tab) -> None:
    """보류한 주문의 카드는 막힌 까닭을 보인다. 시작만 취소할 수 있다."""
    mine(tab)
    tab.click(f"{card(6)} [data-pp-why]", name="막힌 까닭")
    tab.click(f"{card(6)} [data-pp-why]", name="까닭 닫기")
    save(tab, card(6), "release", "보류 중 시작 취소")
    parts(tab, 5, "둘째 공장 카드")


def board_finish(tab: Tab) -> None:
    """검수 담당이 카드에서 제작 완료한다. 한 번은 나중에로 미룬다."""
    parts(tab, 16)
    act(tab, card(16), "finish", "미룬 제작 완료")
    tab.click(CLOSE, name="나중에")
    save(tab, card(16), "finish", "제작 완료")
    tab.reload()


# 남은 공정 탭과 보류

def pane(number: int) -> str:
    return f'[data-foms-step-pane="{number}"]'


def steps(tab: Tab, number: int, step: str) -> None:
    home(tab, f"tab=steps&step={step}&order={number}", f"남은 공정 {number}")


def finish(tab: Tab, name: str, ms: int = 2500) -> None:
    """15번의 [완료]를 누른다. 저장하면 화면이 바뀌고, 막 뜬 화면의 단추는 시계가 가야 풀린다."""
    tab.click(f"{pane(15)} [data-foms-step-finish]", name=name, ms=ms)
    later(tab)


def steps_finish(tab: Tab) -> None:
    """공정을 끝내고 바로 되돌린다. 다시 끝내고 새로 연다. 도면이 있는 주문은 도면 카드로 간다."""
    steps(tab, 15, "assemble")
    finish(tab, "완료")
    tab.click("[data-foms-step-undo]", name="완료 취소", ms=2500)
    finish(tab, "다시 완료")
    tab.reload()
    steps(tab, 13, "cut")
    tab.click(f"{pane(13)} [data-foms-step-cards]", name="도면 카드로 감", ms=3000)


def steps_row(tab: Tab) -> None:
    """PC 는 [고치기]를 켜야 줄에 완료 단추가 나온다."""
    home(tab, "tab=steps", "남은 공정")
    tab.click('[data-foms-home-steptab="inspect"]', name="검수 줄")
    tab.click("[data-foms-prod-edit]", name="고치기 켬", ms=2500)
    tab.click('[data-foms-home-steptab="inspect"]', name="검수 줄")
    done = '[data-foms-home-step-done][data-order-id="15"]'
    tab.answer("**/production/steps", 500, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
    tab.click(done, name="고장", ms=1500)
    tab.real_answer("**/production/steps")
    tab.click(done, name="줄의 완료", ms=2500)
    tab.click('[data-foms-prod-edit="off"]', name="고치기 끔", ms=2500)


def hold_button(number: int) -> str:
    return f'{pane(number)} [data-tablet-sheet-action="production-hold"]'


def steps_hold(tab: Tab) -> None:
    """까닭을 적어 보류하고 푼다. 그만두면 그대로다."""
    steps(tab, 8, "cut")
    tab.click(hold_button(8), name="보류 창")
    tab.key("Escape", "그만둠")
    tab.press(hold_button(8))
    tab.visible(REASON).first.fill("색을 다시 고르는 중")
    tab.click(REASON_OK, name="보류", ms=2500)
    tab.click(hold_button(8), name="보류 해제 창", ms=GUARD)
    later(tab)
    tab.click(NO, name="해제를 그만둠")
    tab.press(hold_button(8), ms=GUARD)
    later(tab)
    tab.click(YES, name="보류 해제", ms=2500)


def steps_refused(tab: Tab) -> None:
    """그사이 다른 창에서 보류해 완료가 거절된다. 고장 난 저장과 거절된 보류도 본다."""
    steps(tab, 15, "inspect")
    tab.answer("**/production/steps", 500, json.dumps({"success": False, "error": "저장하지 못했습니다"}))
    finish(tab, "고장", 1500)
    tab.real_answer("**/production/steps")
    send(tab, "먼저 보류", "/api/orders/15/production/hold", {"active": True, "reason": "먼저 멈춤"})
    finish(tab, "보류된 줄 모르고 완료", 1500)
    send(tab, "보류 풀기", "/api/orders/15/production/hold", {"active": False})
    tab.answer("**/production/hold", 403, json.dumps({"success": False, "error": "반장만 할 수 있습니다"}))
    tab.press(hold_button(15))
    tab.click(REASON_OK, name="거절된 보류", ms=1500)


def steps_undo_refused(tab: Tab) -> None:
    """완료한 뒤 그사이 고장이 나 되돌리지 못한다. 다시 누르면 된다."""
    steps(tab, 15, "inspect")
    finish(tab, "완료")
    tab.answer("**/production/steps", 0, "")
    tab.click("[data-foms-step-undo]", name="끊겨서 못 되돌림", ms=1500)
    tab.real_answer("**/production/steps")
    tab.click("[data-foms-step-undo]", name="다시 되돌림", ms=2200)


def steps_no_right(tab: Tab) -> None:
    """반장이 아니면 완료와 보류 단추가 없다. 요청을 보내도 막힌다."""
    steps(tab, 15, "inspect")
    send(tab, "권한 없는 완료", "/api/orders/15/production/steps", {"key": "cut", "done": False})
    send(tab, "권한 없는 보류", "/api/orders/15/production/hold", {"active": True, "reason": "멈춤"})
    tab.reload()


# 작업 시트

def ask_and_save(tab: Tab, target: str, name: str) -> None:
    """작업 시트의 단추를 누르고, 묻는 창이 뜨면 그러겠다고 한다."""
    tab.click(target, name=f"{name} 누름", ms=GUARD)
    later(tab)
    if tab.visible(YES).count():
        tab.click(YES, name=name, ms=3000)


def sheet_start(tab: Tab) -> None:
    """제작을 시작하고 공정을 하나 끝냈다 되돌리고, 시작을 취소한다."""
    sheet(tab, 34)
    ask_and_save(tab, '[data-tablet-sheet-action="production-start"]', "제작 시작")
    for name in ("공정 완료", "공정 되돌리기"):
        ask_and_save(tab, '[data-foms-sheet-step="edge"]', name)
    ask_and_save(tab, '[data-tablet-sheet-action="production-cancel"]', "제작 시작 취소")


def sheet_factory(tab: Tab) -> None:
    """공장마다 제작 완료하고 되돌린다. 보류된 줄 모르고 누르면 거절된다."""
    one, two = ('[data-foms-sheet-factory="1"]', '[data-foms-sheet-factory="2"]')
    sheet(tab, 4)
    tab.click(one, name="아직 끝나지 않은 공장")
    sheet(tab, 37)
    tab.click(one, name="1공장 창", ms=GUARD)
    later(tab)
    tab.click(NO, name="그만둠")
    send(tab, "먼저 보류", "/api/orders/37/production/hold", {"active": True, "reason": "먼저 멈춤"})
    ask_and_save(tab, one, "보류된 줄 모르고 1공장 완료")
    send(tab, "보류 풀기", "/api/orders/37/production/hold", {"active": False})
    sheet(tab, 37)
    ask_and_save(tab, one, "1공장 제작 완료")
    ask_and_save(tab, one, "1공장 완료 취소")
    ask_and_save(tab, two, "2공장 제작 완료")
    ask_and_save(tab, '[data-foms-sheet-factory="1"], [data-foms-sheet-complete]', "남은 1공장까지 제작 완료")
    ask_and_save(tab, '[data-foms-sheet-reopen="2"]', "2공장만 완료 취소")


def sheet_date(tab: Tab) -> None:
    """나눠 시공하는 주문을 날마다 제작 완료하고 되돌린다."""
    first, second = ('[data-foms-sheet-date="2026-12-17"]', '[data-foms-sheet-date="2026-12-21"]')
    sheet(tab, 3)
    tab.click(first, name="아직 끝나지 않은 날")
    sheet(tab, 36)
    tab.answer("**/production/date-done", 409, json.dumps({"success": False, "error": "그사이 도면이 바뀌었습니다"}))
    ask_and_save(tab, first, "거절된 12/17 완료")
    tab.real_answer("**/production/date-done")
    ask_and_save(tab, first, "12/17 제작 완료")
    ask_and_save(tab, first, "12/17 완료 취소")
    ask_and_save(tab, first, "12/17 다시 완료")
    ask_and_save(tab, second, "12/21 제작 완료")


# 펜과 수정 요청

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
    tab.reload()


def pen_rewrite(tab: Tab) -> None:
    """저장한 기록을 지우개로 지우고 저장한다. 다 지우면 기록이 없어진다."""
    open_big(tab, 3)
    start_pen(tab)
    tab.click('[data-pp-tool="erase"]', name="지우개")
    draw(tab, "선 위로 지나감", *LINE)
    draw(tab, "아래 선 위로 지나감", *OTHER_LINE)
    draw(tab, "글 위로 지나감", (0.44, 0.5), (0.5, 0.5), (0.5, 0.52))
    tab.click(pen("save"), name="지우고 저장", ms=2500)
    tab.reload()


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
    tab.reload()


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
    tab.reload()


def ask_with_pen(tab: Tab) -> None:
    """쓴 기록을 붙여 보낸다."""
    open_big(tab, 13)
    start_pen(tab)
    draw(tab, "선 하나", *LINE)
    tab.click(pen("save"), name="저장", ms=2500)
    tab.click("[data-pp-note-req]", name="기록을 붙인 요청 창", ms=1500)
    tab.visible(WHY).first.fill("표시한 곳을 고쳐 주세요")
    tab.click(ASK_SEND, name="보냄", ms=2500)
    tab.reload()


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
    tab.reload()


RUNS = [
    *(Run("cutter", "tablet", scene) for scene in (board_take, board_basic, board_first, board_together, board_lost, board_refused, board_on_hold)),
    Run("lead", "tablet", board_lead), Run("viewer", "tablet", board_viewer), Run("inspector", "tablet", board_finish),
    *(Run("lead", "tablet", scene) for scene in (
        steps_finish, steps_hold, steps_refused, steps_undo_refused, sheet_start, sheet_factory, sheet_date,
        pen_write, pen_rewrite, pen_quit, pen_lost)),
    Run("lead", "pc", steps_row), Run("cutter", "tablet", steps_no_right), Run("cutter", "tablet", pen_no_right),
    *(Run("lead", "tablet", scene) for scene in (ask_send, ask_with_pen, ask_refused)),
    Run("cutter", "tablet", board_bulk)]
