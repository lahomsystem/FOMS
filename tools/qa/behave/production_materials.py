"""생산 자재 화면에서 누르고 적는 장면. 보는 법은 `tab.py`, 부르는 법은 `same_actions.py` 맨 위에 있다. 옛 코드를 지울 때 함께 지운다.

이름은 셋으로 시작한다: sheet_(도면마다 자재를 적는 창) · admin_(본사 자재 목록) · stats_(자재 통계).
묶음은 서버 하나에서 차례로 돌아 앞에서 저장한 것이 뒤에 남는다. 그래서 창에서 저장하는 묶음마다 다른 주문을 쓴다.
"""
from __future__ import annotations

import json
from typing import Any

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen
from tools.qa.profiles.production_materials import API, HOME, PAGE, STATS

MODAL, CELL = "[data-foms-mat-modal]", "[data-foms-mat]"
WHOLE = (MODAL, CELL, "[data-fpm-admin]", "#fpmToast", "[data-fms-page]")
LOOK = Look(page=PAGE, rest=800, quiet=("/api/notices", "notif", "foms_shell=fragment"), screen=Screen(
    whole=WHOLE, texts=("[data-fpm-admin]", "[data-fms-page]", MODAL), unseen=("class", "style", "hidden"), styled=True))
CLOSE, SAVE, ADD, COPY, NONE = ("[data-mat-close]", "[data-mat-save]", "[data-mat-add]", "[data-mat-copy]", "[data-mat-none]")
FREE, TO_LIST, PICK_OK = "[data-pk-free]", "[data-pk-tolist]", "[data-pk-ok]"
NAME, ADD_NEW = "#fpmNfName", "#fpmNfAdd"
#: 물음 창에 정해 둔 답을 준다. 무엇을 물었는지 모아 둔다.
REPLY = """([kind, reply]) => {
    window.__asked = [];
    window.__real ??= window[kind];
    window[kind] = (text) => { window.__asked.push(text); return reply; };
}"""
#: 화면을 거치지 않고 자재를 고친다. 그동안 열어 둔 화면은 낡은 것이 된다.
CHANGE_ELSEWHERE = """async ([api, name, fields]) => {
    const item = (await (await fetch(api)).json()).data.materials.find((one) => one.name === name);
    const answer = await fetch(`${api}/${item.id}`, {method: 'PATCH', headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({updated_at: item.updated_at, ...fields})});
    return answer.status;
}"""


def settle(tab: Tab) -> None:
    """떠 있는 알림이 사라지기를 기다린다. 2.6초 만에 사라지는 알림이 다음 장면에 걸치면 돌릴 때마다 달라진다."""
    tab.page.wait_for_function("() => ![...document.querySelectorAll('[data-mat-toast], #fpmToast')].some(box => box.checkVisibility())")


def click(tab: Tab, target: str, nth: int = 0, name: str = "", ms: int | None = None) -> None:
    """앞의 알림이 사라진 뒤에 누르고 적는다."""
    settle(tab)
    tab.click(target, nth, name, ms)


def reload(tab: Tab, name: str = "새로고침") -> None:
    """맨 위로 올린 뒤에 새로 연다. 내려 둔 채로 열면 브라우저가 되살리는 자리가 돌릴 때마다 다르다."""
    tab.page.evaluate("window.scrollTo(0, 0)")
    tab.reload(name)


def write(tab: Tab, target: str, text: str) -> None:
    tab.visible(target).first.fill(text)


def on_home(tab: Tab, day: str) -> None:
    """생산 첫 화면을 그날로 연다. 한 번 먼저 열어 기기 표시를 남겨야 태블릿 화면이 온다."""
    tab.new_page(HOME)
    tab.forget()
    tab.go(f"{HOME}?day={day}", f"생산 {day}")


def open_sheet(tab: Tab, number: int, day: str) -> None:
    """그 주문의 자재 칸을 눌러 창을 연다."""
    on_home(tab, day)
    click(tab, f'[data-foms-mat="{number}"]', name=f"{number}번 자재 창", ms=1300)


def in_row(name: str, target: str) -> str:
    """창에서 그 자재의 줄 안에 있는 것."""
    return f'{MODAL} .mrow:has-text("{name}") {target}'


def chip(name: str) -> str:
    return f'[data-pk-names] button:has-text("{name}")'


def refuse_to_leave(tab: Tab, target: str, name: str) -> None:
    """저장하지 않고 넘어가겠냐는 물음에 아니라고 답한다."""
    tab.page.evaluate(REPLY, ["confirm", False])
    click(tab, target, name=name)
    tab.note("물음", tab.page.evaluate("window.__asked"))
    tab.page.evaluate("() => { window.confirm = window.__real; }")


def sheet_count(tab: Tab) -> None:
    """수량을 더하고 빼고, 번호를 고르고, 저장하고, 다시 연다."""
    open_sheet(tab, 7, "2026-12-19")
    plus, minus = in_row("흰색 판 18T", '[data-s="1"]'), in_row("흰색 판 18T", '[data-s="-1"]')
    for name, button in (("더하기", plus), ("또 더하기", plus), ("빼기", minus)):
        click(tab, button, name=name)
    for _ in range(3):
        tab.press(minus, ms=100)
    click(tab, plus, name="0 아래로 뺀 뒤 더하기")
    click(tab, in_row("흰색 판 18T", '.chip:has-text("W-102")'), name="번호 고름")
    click(tab, in_row("흰색 판 18T", ".dupadd"), name="같은 자재 다른 번호")
    click(tab, f'{MODAL} .mrow.dup [data-s="1"]', name="다른 번호 더하기")
    tab.page.evaluate(REPLY, ["prompt", " W-900 "])
    click(tab, in_row("댐핑 경첩", ".chip.add"), name="번호를 적음")
    click(tab, in_row("댐핑 경첩", '[data-s="1"]'), name="경첩 더하기")
    click(tab, SAVE, name="저장", ms=1500)
    click(tab, CLOSE, name="닫기")
    click(tab, '[data-foms-mat="7"]', name="다시 열기", ms=1300)
    click(tab, f"{MODAL} .mrow.dup .del", name="다른 번호 줄 빼기")
    click(tab, SAVE, name="뺀 채로 저장", ms=1500)
    reload(tab)


def sheet_none(tab: Tab) -> None:
    """자재 없음으로 저장하고, 앞 도면을 베끼고, 자재 없음을 거둔다."""
    open_sheet(tab, 10, "2026-12-21")
    click(tab, COPY, name="첫 도면에서 앞 도면과 같게")
    click(tab, NONE, name="자재 없음")
    click(tab, SAVE, name="저장", ms=1500)
    click(tab, f"{MODAL} .dwg", 1, name="둘째 도면")
    click(tab, COPY, name="앞 도면과 같게")
    click(tab, "[data-mat-undo]", name="자재 다시 넣기")
    click(tab, in_row("흰색 판 18T", '[data-s="1"]'), name="더하기")
    click(tab, SAVE, name="둘째 도면 저장", ms=1500)
    click(tab, CLOSE, name="닫기")


def sheet_add(tab: Tab) -> None:
    """목록에서 고르고, 직접 적고, 직접 적은 것을 본사 목록에도 넣는다."""
    open_sheet(tab, 1, "2026-12-17")
    click(tab, ADD, name="자재 추가")
    click(tab, PICK_OK, name="고르지 않고 넣기")
    click(tab, chip("목공 풀"), name="목공 풀 고름")
    click(tab, "[data-pk-cancel]", name="그만둠")
    tab.press(ADD)
    tab.press(chip("목공 풀"))
    click(tab, PICK_OK, name="목공 풀 넣기")
    click(tab, in_row("목공 풀", '[data-s="1"]'), name="목공 풀 더하기")
    tab.press(ADD)
    write(tab, FREE, "비교용 나사")
    click(tab, '[data-pk-units] button:has-text("개")', name="직접 적고 단위 고름")
    click(tab, PICK_OK, name="직접 적은 것 넣기")
    write(tab, in_row("비교용 나사", "input"), "N-7")
    tab.press(ADD)
    write(tab, FREE, "새로 쓰는 끈")
    tab.press(TO_LIST)
    click(tab, PICK_OK, name="목록에도 넣기", ms=1500)
    tab.press(ADD)
    write(tab, FREE, "흰색 판 18T")
    tab.press(TO_LIST)
    click(tab, PICK_OK, name="이미 있는 이름은 목록에 못 넣음", ms=1500)
    click(tab, "[data-pk-cancel]", name="그만둠")
    click(tab, in_row("목공 풀", ".del"), name="목공 풀 빼기")
    click(tab, SAVE, name="저장", ms=1500)
    reload(tab)


def sheet_leave(tab: Tab) -> None:
    """저장하지 않고 다른 도면으로 넘어가거나 닫는다. 아니라고 하면 그대로 남고, 그렇다고 하면 버린다."""
    open_sheet(tab, 9, "2026-12-19")
    plus = in_row("흰색 판 18T", '[data-s="1"]')
    click(tab, plus, name="고침")
    refuse_to_leave(tab, CLOSE, "닫지 않기로 함")
    refuse_to_leave(tab, f"{MODAL} .dwg:nth-of-type(3)", "넘어가지 않기로 함")
    click(tab, f"{MODAL} .dwg", 2, name="버리고 셋째 도면으로")
    click(tab, f"{MODAL} .dwg", 0, name="첫 도면으로 돌아옴")
    click(tab, plus, name="또 고침")
    tab.key("Escape", name="단추를 누른 바로 뒤에는 Esc 가 창에 닿지 않음")
    tab.key("Escape", name="Esc 로 버리고 닫기", on=CLOSE)
    click(tab, '[data-foms-mat="9"]', name="다시 열기", ms=1300)
    click(tab, CLOSE, name="고친 것 없이 닫기")
    tab.key("Enter", name="엔터로 열기", ms=1300, on='[data-foms-mat="9"]')


def sheet_not_saved(tab: Tab) -> None:
    """저장이 안 되면 까닭을 보이고 적은 것을 남긴다. 도면이 없어졌으면 다시 불러온다. 창을 못 연 때도 본다."""
    where = "**/api/orders/2/production/materials"
    plus = in_row("흰색 판 18T", '[data-s="1"]')
    open_sheet(tab, 2, "2026-12-17")
    tab.press(plus)
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer(f"{where}/*", status, json.dumps({"success": False, "error": "지금은 저장할 수 없어요"}))
        click(tab, SAVE, name=f"{name}: 저장", ms=1500)
        tab.real_answer(f"{where}/*")

    def lost(answer: Any) -> Any:
        for sheet in answer["data"]["sheets"]:
            sheet["ident"] = "sheet:nothing"
        return answer

    tab.edit_answer(where, lost)
    click(tab, CLOSE, name="닫기")
    click(tab, '[data-foms-mat="2"]', name="없어진 도면", ms=1300)
    tab.real_answer(where)
    tab.press(plus)
    click(tab, SAVE, name="없어진 도면에 저장", ms=1800)
    click(tab, CLOSE, name="닫기")
    tab.answer(where, 500, json.dumps({"success": False, "error": "불러오지 못했어요"}))
    click(tab, '[data-foms-mat="2"]', name="창을 못 엶", ms=1300)
    tab.real_answer(where)


def sheet_no_right(tab: Tab) -> None:
    """고칠 수 없는 사람은 보기만 한다. 고칠 수 있는 화면인 척해도 서버가 막는다."""
    open_sheet(tab, 9, "2026-12-19")
    click(tab, f"{MODAL} .dwg", 1, name="둘째 도면")
    click(tab, CLOSE, name="닫기")
    tab.page.evaluate("document.querySelector('[data-foms-mat-modal]').setAttribute('data-foms-mat-write', '1')")
    click(tab, '[data-foms-mat="9"]', name="권한이 있던 때의 화면", ms=1300)
    click(tab, in_row("흰색 판 18T", '[data-s="1"]'), name="더하기")
    click(tab, SAVE, name="막힌 저장", ms=1500)


def cell(name: str, target: str) -> str:
    """본사 목록에서 그 자재의 줄 안에 있는 것. 이름은 고치는 칸의 값이라 단추에 붙은 이름으로 찾는다."""
    return f'#fpmAdmBody tr:has([aria-label="{name} 위로"]) {target}'


def add_new(tab: Tab, name: str, kinds: str = "") -> None:
    write(tab, NAME, name)
    write(tab, "#fpmNfModels", kinds)
    click(tab, ADD_NEW, name=f"목록에 넣기: {name or '빈 이름'}", ms=1300)


def change(tab: Tab, target: str, text: str, name: str) -> None:
    """칸을 고치고 다른 데를 누른 것처럼 나온다."""
    settle(tab)
    write(tab, target, text)
    tab.visible(target).first.blur()
    tab.snap(name, 1200)


def admin_add(tab: Tab) -> None:
    """새 자재를 넣는다. 빈 이름과 이미 있는 이름은 넣지 않는다. 직접 적은 자재도 목록에 넣는다."""
    tab.go(PAGE)
    add_new(tab, "")
    add_new(tab, "흰색 판 18T")
    tab.pick("#fpmNfCat", 1)
    tab.pick("#fpmNfUnit", 1)
    tab.press("#fpmNfPin", ms=100)
    add_new(tab, "비교용 엣지", "E-1, E-2,, ")
    click(tab, '#fpmFreeBody button:has-text("목록에 넣기")', name="직접 적은 것을 목록에 넣기", ms=1500)
    reload(tab)


def admin_change(tab: Tab) -> None:
    """이름 · 갈래 · 단위 · 번호 · 늘 보이기 · 쓰기를 고치고 지운다."""
    tab.go(PAGE)
    change(tab, cell("나무색 판 18T", '[data-f="name"]'), "", "이름을 비움")
    change(tab, cell("나무색 판 18T", '[data-f="name"]'), "흰색 판 18T", "이미 있는 이름으로")
    change(tab, cell("나무색 판 18T", '[data-f="name"]'), "밝은 나무색 판", "이름 고침")
    tab.pick(cell("목공 풀", '[data-f="category"]'), "BOARD", name="갈래 고침")
    tab.pick(cell("목공 풀", '[data-f="unit"]'), "롤", name="단위 고침")
    write(tab, cell("흰색 판 18T", ".fpm-addm"), "W-103")
    tab.key("Enter", name="번호 더함", ms=1200)
    click(tab, cell("흰색 판 18T", '[aria-label="W-101 빼기"]'), name="번호 지움", ms=1200)
    click(tab, cell("브론즈 유리", ".fpm-sw"), 0, name="늘 보이기 켬", ms=1200)
    click(tab, cell("브론즈 유리", ".fpm-sw"), 1, name="안 쓰는 자재로 지움", ms=1200)
    click(tab, cell("단종된 손잡이", ".fpm-sw"), 1, name="끈 자재를 다시 씀", ms=1200)
    reload(tab)


def admin_order(tab: Tab) -> None:
    """차례를 바꾼다. 맨 위에서 위로는 움직이지 않고, 거른 표에서는 같은 갈래끼리 바뀐다."""
    tab.go(PAGE)
    click(tab, "#fpmAdmBody tr:first-child .fpm-mini", 0, name="맨 위에서 위로")
    click(tab, "#fpmAdmBody tr:first-child .fpm-mini", 1, name="맨 위를 아래로", ms=1200)
    settle(tab)
    tab.click_each("#fpmCatFilter button", 6)
    click(tab, '#fpmCatFilter button:has-text("판재")', name="판재만")
    click(tab, "#fpmAdmBody tr:last-child .fpm-mini", 0, name="거른 채 위로", ms=1200)
    reload(tab)


def admin_refused(tab: Tab) -> None:
    """다른 사람이 먼저 고친 자재를 고친다. 저장이 안 되는 때와 목록을 못 받은 때도 본다."""
    tab.go(PAGE)
    tab.note("다른 화면에서 고침", tab.page.evaluate(CHANGE_ELSEWHERE, [API, "목공 풀", {"unit": "개"}]))
    tab.pick(cell("목공 풀", '[data-f="unit"]'), "m", name="낡은 화면에서 고침", ms=1800)
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer(f"**{API}/*", status, json.dumps({"success": False, "error": "지금은 저장할 수 없어요"}))
        click(tab, cell("목공 풀", ".fpm-sw"), 0, name=f"{name}: 늘 보이기", ms=1200)
        click(tab, "#fpmAdmBody tr:first-child .fpm-mini", 1, name=f"{name}: 차례", ms=1200)
        tab.real_answer(f"**{API}/*")
    tab.answer(f"**{API}", 500, json.dumps({"success": False, "error": "지금은 볼 수 없어요"}))
    reload(tab, "목록을 못 받음")
    tab.real_answer(f"**{API}")


def admin_look(tab: Tab) -> None:
    """고칠 수 없는 사람은 보고 거르기만 한다."""
    tab.go(PAGE)
    tab.click_each("#fpmCatFilter button", 6)
    tab.note("서버가 막음", tab.page.evaluate(CHANGE_ELSEWHERE, [API, "흰색 엣지 1T", {"unit": "개"}]))


def stats_filter(tab: Tab) -> None:
    """기간과 공장을 고르고 날짜를 직접 적는다. 끝이 앞보다 이르면 다시 받지 않는다."""
    tab.go(STATS)
    for period in ("week", "last", "month", "custom"):
        click(tab, f'[data-fms-period="{period}"]', name=f"기간 {period}", ms=1200)
    for factory in (1, 2, 0):
        click(tab, f'[data-fms-factory="{factory}"]', name=f"공장 {factory}", ms=1200)
    for target, day in (("#fmsFrom", "2026-11-01"), ("#fmsTo", "2026-10-01"), ("#fmsTo", "2026-12-10")):
        change(tab, target, day, f"{target} {day}")
    click(tab, '[data-fms-period="month"]', name="이번 달로 돌아옴", ms=1200)


def stats_refused(tab: Tab) -> None:
    """숫자를 못 받으면 그렇게 적고, 다시 누르면 받는다."""
    tab.go(STATS)
    for name, status in (("고장", 500), ("끊김", 0)):
        tab.answer(f"**{API}/stats?*", status, json.dumps({"success": False, "error": "지금은 볼 수 없어요"}))
        click(tab, '[data-fms-factory="1"]', name=f"{name}: 1공장", ms=1200)
        tab.real_answer(f"**{API}/stats?*")
        click(tab, '[data-fms-factory="0"]', name=f"{name} 뒤 다시", ms=1200)


RUNS = [
    *(Run("lead", "tablet", act) for act in (sheet_count, sheet_none, sheet_add, sheet_leave, sheet_not_saved)),
    Run("viewer", "tablet", sheet_no_right),
    *(Run("lead", "pc", act) for act in (admin_add, admin_change, admin_order, admin_refused)),
    Run("viewer", "pc", admin_look),
    Run("admin", "phone", admin_order),
    *(Run("admin", size, stats_filter) for size in ("pc", "phone")),
    Run("admin", "pc", stats_refused)]
