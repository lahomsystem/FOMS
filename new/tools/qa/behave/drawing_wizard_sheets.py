"""도면 마법사의 시트와 표: 칸 글, 로고, 표 선과 글자, 주문값 채우기, 시트 더하기와 지우기, 보기 크기, 자재표 계산.

묶음은 `drawing_wizard.py` 의 RUNS 가 부른다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_wizard_desk import NEVER_DRAWN, NEW_FORM, OLD_FORM, Desk
from tools.qa.behave.tab import Tab

#: 표의 글 칸과 넣을 글.
CELLS = {"construction_date": "12월 30일", "customer_name": "CLAUDE-TEST-홍길동", "phone": "0000-0001", "address": "서울 어딘가 2 101호",
         "product_name": "붙박이장 여닫이", "color": "화이트 무광", "site_spec": "3000 x 2300", "spec_w300": "10",
         "handle": "피닉스바", "drawer": "3단", "misc": "조명 둘", "sales_manager": "김철수", "manager_phone": "0000-0002",
         "page_no": "1/2", "drew": "이영희"}
CALC = "#dws-calc"


def _opened(tab: Tab, ui: str, order: int = NEW_FORM) -> Desk:
    desk = Desk(tab, order, ui)
    desk.open()
    return desk


def fill_cells(tab: Tab, ui: str) -> None:
    """표의 글 칸을 모두 고치고, 로고와 발주 리스트를 바꾸고, 되돌린다."""
    desk = _opened(tab, ui)
    for key, text in CELLS.items():
        desk.write_cell(key, text)
    desk.later()
    box = tab.page.locator("#dws-logo-cell").bounding_box()
    tab.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)  # 그림판이 위에 덮여 있다가 넘겨준다
    desk.snap("로고 고르기", 500)
    desk.click('#dws-logo-popup [data-logo="lahom"]', name="로고 바꾸기")
    desk.click("#dws-orderlist-on", name="발주 리스트 켜기")
    desk.write_cell("order_list", "문짝 497 x 2200 두 장")
    desk.click("#dws-orderlist-on", name="발주 리스트 끄기")
    desk.keys("Control+z", "Control+z", name="두 번 되돌리기")


def table_look_v1(tab: Tab) -> None:
    """표 글자를 키우고 줄이고, 표 선을 끌어 옮기고, 처음 모양으로 돌린다. 새 화면에는 이 단추들이 없다."""
    desk = _opened(tab, "v1")
    desk.press("#dws-btn-font-inc")
    desk.click("#dws-btn-font-inc", name="표 글자 두 번 키우기")
    desk.click("#dws-btn-font-dec", name="표 글자 줄이기")
    for kind, across, down in (("col", 40, 0), ("row", 0, -20)):
        line = desk.page.locator(f"#dws-dividers .dws-divider-{kind}").nth(1)
        line.scroll_into_view_if_needed()
        box = line.bounding_box()
        left, top = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
        desk.later()
        desk.page.mouse.move(left, top)
        desk.page.mouse.down()
        desk.page.mouse.move(left + across, top + down, steps=4)
        desk.page.mouse.up()
        desk.snap(f"표 선 끌기 {kind}", 600)
    desk.click("#dws-btn-undo", name="선 되돌리기")
    desk.click("#dws-btn-table-reset", name="표 처음 모양으로")


def fill_from_order(tab: Tab, ui: str) -> None:
    """[주문값 채우기] 로 빈칸만, 모두, 모든 시트를 채운다."""
    desk = _opened(tab, ui)
    desk.write_cell("color", "")
    desk.write_cell("product_name", "손으로 쓴 이름")
    desk.menu("dws-btn-autofill", "채우기 창")
    desk.click("#dws-autofill-cancel", name="채우기 그만두기")
    desk.menu("dws-btn-autofill", "채우기 창 다시")
    desk.click("#dws-autofill-apply", name="빈칸만 채우기")
    desk.menu("dws-btn-autofill", "채우기 창 다시")
    desk.click("#dws-autofill-mode-all", name="모두 바꾸기 고르기")
    desk.click("#dws-autofill-apply", name="이 시트 모두 바꾸기")
    desk.menu("dws-btn-autofill", "채우기 창 다시")
    desk.press("#dws-autofill-mode-all")
    desk.click("#dws-autofill-scope-all", name="모든 시트 고르기")
    desk.click("#dws-autofill-apply", name="모든 시트 바꾸기")


def add_and_drop_sheets(tab: Tab, ui: str) -> None:
    """시트를 옮겨 다니고, 더하고, 베끼고, 이름을 고치고, 지우고, 되살린다. 마지막 한 장은 지워지지 않는다."""
    desk = _opened(tab, ui)
    desk.click(".dws-tab", 1, name="둘째 시트로", ms=1500)
    desk.click(".dws-tab-add", name="시트 더하기", ms=1500)
    desk.click(".dws-tab-dup", 0, name="첫 시트 베끼기", ms=1500)
    desk.later()
    desk.page.locator(".dws-tab").nth(1).dblclick()
    desk.snap("이름 고치는 칸", 500)
    desk.page.keyboard.press("Control+a")
    desk.page.keyboard.insert_text("베낀 시트")
    desk.keys("Enter", name="이름 고치기")
    if ui == "v1":
        desk.click(".dws-product", 1, name="제품 눌러 시트로", ms=1500)
    desk.click(".dws-tab-x", 1, name="베낀 시트 지우기", ms=1500)
    desk.click(".dws-toast-undo-btn", name="지운 시트 되살리기", ms=1500)
    for left in range(tab.visible(".dws-tab-x").count(), 0, -1):
        desk.click(".dws-tab-x", 0, name=f"시트 지우기 {left}", ms=1200)


def start_from_nothing(tab: Tab, ui: str) -> None:
    """도면을 아직 안 그린 주문을 열어 빈 화면에서 첫 시트를 만든다."""
    desk = _opened(tab, ui, NEVER_DRAWN)
    if tab.visible("#dws-empty-add").count():
        desk.click("#dws-empty-add", name="빈 화면에서 만들기", ms=1800)
    if ui == "v2":
        desk.click('[data-v2-tab="products"]', name="제품 탭")
    desk.click(".dws-product", 0, name="제품 누르기", ms=1800)
    desk.write_cell("misc", "첫 시트")


def zoom_and_help(tab: Tab, ui: str) -> None:
    """보기 크기를 단추 · 막대 · 글쇠 · 바퀴로 바꾸고 도움말을 연다."""
    desk = _opened(tab, ui, OLD_FORM)
    desk.keys("Control+1", name="100%")
    desk.keys("Control+=", "Control+=", name="키우기")
    desk.keys("Control+-", name="줄이기")
    desk.keys("Control+0", name="화면에 맞추기")
    desk.page.mouse.move(*desk.spot(700, 500))
    desk.page.keyboard.down("Control")
    desk.page.mouse.wheel(0, -240)
    desk.page.keyboard.up("Control")
    desk.snap("바퀴로 키우기", 800)
    desk.page.keyboard.down("Space")
    desk.drag((700, 500), (600, 420), name="빈칸 글쇠로 잡고 옮기기")
    desk.page.keyboard.up("Space")
    if ui == "v1":
        desk.page.locator("#dws-zoom-range").fill("150")
        desk.snap("막대로 150%", 800)
        desk.click("#dws-btn-zoom-fit", name="맞춤 단추")
    else:
        for nth in (1, 3, 0):
            desk.pick("#dws-v2-zoom", tab.page.locator("#dws-v2-zoom option").nth(nth).get_attribute("value"), name=f"크기 목록 {nth}")
    desk.keys("?", name="도움말 글쇠")
    desk.click("#dws-help-close", name="도움말 닫기")


def bom_sums(tab: Tab, ui: str) -> None:
    """자재표 계산 칸을 열어 치수와 모듈을 넣고, 남는 폭을 나누고, 규칙 숫자를 바꾼다."""
    desk = _opened(tab, ui)
    desk.click(".dws-tab", 1, name="아직 계산이 없는 시트", ms=1200)
    desk.menu("dws-btn-calc", "계산 칸 열기", 1800)
    desk.click(f"{CALC} .dws-calc-info", name="계산 칸 안내")
    numbers = tab.visible(f'{CALC} .dws-calc-grid input[type="number"]')
    if not numbers.count():
        desk.click(f"{CALC} .dws-calc-fold-btn", 1, name="치수 펴기")
    for nth, value in enumerate((2160, 600, 2300)):
        desk.later()
        numbers.nth(nth).fill(str(value))
    desk.snap("폭 · 깊이 · 높이")
    for nth, choice in ((1, "other"), (0, "nomold"), (2, "std"), (0, "mold")):
        desk.pick(f"{CALC} .dws-calc-grid select", choice, name=f"고르기 {choice}") if nth == 0 else _pick_nth(desk, nth, choice)
    desk.click(f"{CALC} .dws-calc-add", name="모듈 더하기")
    desk.click(f"{CALC} .dws-calc-add", name="모듈 하나 더")
    desk.page.keyboard.insert_text("1000")
    desk.snap("모듈 폭")
    desk.click(f"{CALC} .dws-calc-split", name="남는 폭 나눠 넣기")
    desk.click(f"{CALC} .dws-calc-del", 0, name="첫 모듈 빼기")
    for nth in range(tab.visible(f"{CALC} .dws-calc-fold-btn").count()):
        desk.click(f"{CALC} .dws-calc-fold-btn", nth, name=f"접는 칸 {nth}")
    desk.page.locator(f"{CALC} .dws-calc-grip").focus()
    desk.keys("ArrowLeft", "ArrowLeft", name="계산 칸 넓히기")
    _change_rule(desk)
    desk.click(f"{CALC} .dws-calc-close", name="계산 칸 닫기")
    desk.click(".dws-tab", 0, name="계산이 있던 시트", ms=1200)
    desk.menu("dws-btn-calc", "그 시트의 계산 칸", 1500)


def _pick_nth(desk: Desk, nth: int, choice: str) -> None:
    """계산 칸의 몇째 펼침 목록에서 고른다."""
    desk.later()
    desk.tab.visible(f"{CALC} .dws-calc-grid select").nth(nth).select_option(choice)
    desk.snap(f"고르기 {choice}")


def _change_rule(desk: Desk) -> None:
    """규칙 창에서 숫자 하나를 바꿔 저장하고, 처음 값으로 되돌려 저장한다."""
    dialog = "#dws-calc-rules-dialog"
    desk.click(f"{CALC} .dws-calc-rules-row button", name="규칙 창 열기", ms=1000)
    desk.later()
    desk.page.locator(f'{dialog} .dws-calc-rule-input input').first.fill("61")
    desk.click(f'{dialog} button:has-text("규칙 저장")', name="규칙 저장", ms=1500)
    desk.click(f"{CALC} .dws-calc-rules-row button", name="바뀐 규칙 창", ms=1000)
    desk.click(f'{dialog} button:has-text("닫기")', name="규칙 창 닫기")
    desk.click(f"{CALC} .dws-calc-rules-row button", name="규칙 창 다시 열기", ms=1000)
    desk.click(f'{dialog} button:has-text("기본값으로")', name="기본값으로", ms=1500)
