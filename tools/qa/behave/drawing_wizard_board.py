"""도면 마법사의 그림판: 도형 · 글 · 펜 · 지우개를 넣고, 고르고, 줄 맞추고, 베끼고, 지우고, 되돌린다.

자리는 준비물의 새 틀 첫 장(`fixtures/drawing_wizard_state.py` 의 `new_sheet`)에 맞춘 시트 좌표다. 묶음은 `drawing_wizard.py` 의 RUNS 가 부른다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_wizard_desk import NEW_FORM, OLD_FORM, Desk
from tools.qa.behave.tab import Tab

#: 준비물 첫 장에 놓인 것을 짚을 자리와, 아무것도 없는 자리. [EP] 글은 화면이 열리면서 자재 줄(오른쪽 위)로 옮겨 놓는다.
PHOTO, WORD, BOX, ARROW, PEN, EMPTY = (270, 250), (998, 65), (740, 201), (700, 420), (720, 518), (300, 700)


def _free(tab: Tab, ui: str, order: int = NEW_FORM) -> Desk:
    """마법사를 열고, 새 화면이면 손으로 옮기는 배치로 바꾼다."""
    desk = Desk(tab, order, ui)
    desk.open()
    if ui == "v2":
        desk.click('[data-v2-mode="free"]', name="자유 배치")
    return desk


def draw_shapes(tab: Tab, ui: str) -> None:
    """도형 넷을 그리고, 색과 굵기를 바꾸고, 되돌렸다가 다시 한다."""
    desk = _free(tab, ui)
    for n, shape in enumerate(("rect", "ellipse", "arrow", "line")):
        desk.press("#dws-btn-shape")
        desk.press(f'[data-shape="{shape}"]')
        desk.drag((120 + n * 220, 560), (280 + n * 220, 660 + n * 10), name=f"그리기 {shape}")
    desk.click('[data-shape-color="#1c62d6"]', name="파란 선")
    desk.pick("#dws-mt-stroke", 2, name="굵은 선")
    desk.keys("u", name="도형 글쇠")
    desk.keys("Escape", name="도형 메뉴 닫기")
    desk.press("#dws-btn-shape")
    desk.press('[data-shape="rect"]')
    desk.drag((1000, 560), (1090, 700), hold="Shift", name="Shift 로 정사각형")
    for turn in range(3):
        desk.click("#dws-btn-undo", name=f"되돌리기 {turn + 1}")
    desk.click("#dws-btn-redo", name="다시 하기")
    desk.keys("Control+z", name="글쇠로 되돌리기")
    desk.keys("Control+y", name="글쇠로 다시 하기")


def write_text(tab: Tab, ui: str) -> None:
    """글 상자를 만들고, 굵게 · 색 · 크기 · 정렬을 바꾸고, 있던 글을 고친다."""
    desk = _free(tab, ui)
    desk.press("#dws-btn-add-text")
    desk.touch(*EMPTY, name="글 상자 넣기")
    desk.page.keyboard.insert_text("몸통 18T")
    desk.keys("Shift+Enter", name="줄 바꾸기")
    desk.page.keyboard.insert_text("문짝 화이트")
    desk.keys("Shift+Home", name="둘째 줄 고르기")
    desk.click('#dws-mt-text [data-color="#e03131"]', name="고른 글자 빨갛게")
    desk.click("#dws-mt-bold", name="고른 글자 굵게")
    desk.press("#dws-mt-preset-btn")
    desk.click("#dws-mt-preset-menu .dws-menu-item", 1, name="글 안에 프리셋 넣기")
    desk.keys("Escape", name="글 끝내기")
    desk.touch(310, 710, name="방금 쓴 글 고르기")
    desk.pick("#dws-mt-size", "28", name="글자 크기 28")
    desk.click("#dws-mt-align", name="정렬 바꾸기")
    desk.touch(*WORD, twice=True, name="있던 글 두 번 누르기")
    desk.keys("Control+End", name="글 끝으로")
    desk.page.keyboard.insert_text(" 덧붙임")
    desk.keys("Enter", name="Enter 로 끝내기")
    desk.keys("t", name="글 도구 글쇠")
    desk.touch(300, 800, name="다시 글 상자")
    desk.keys("Escape", name="빈 글은 사라짐")


def pen_and_eraser(tab: Tab, ui: str) -> None:
    """펜과 형광펜으로 긋고 지우개로 지운다."""
    desk = _free(tab, ui)
    desk.click("#dws-btn-pen", name="펜 켜기")
    desk.drag((150, 600), (230, 660), (330, 610), (420, 680), name="빨간 획")
    desk.press('[data-pen-color="#1c62d6"]')
    desk.press('[data-pen-width="7"]')
    desk.drag((150, 720), (300, 760), (420, 720), name="파랗고 굵은 획")
    desk.click('[data-pen-mode="hi"]', name="형광펜")
    desk.press('[data-hi-color="#a3e635"]')
    desk.press('[data-hi-width="20"]')
    desk.drag((150, 800), (420, 800), name="연두 형광")
    desk.click("#dws-btn-eraser", name="지우개 켜기")
    desk.drag((290, 560), (290, 680), name="빨간 획 지우기")
    desk.drag((740, 470), (740, 560), name="있던 형광 획 지우기")
    desk.keys("Control+z", name="지운 것 되돌리기")
    desk.keys("p", name="펜 글쇠")
    desk.keys("e", name="지우개 글쇠")
    desk.keys("v", name="선택 글쇠")


def pick_and_move(tab: Tab, ui: str) -> None:
    """하나씩 고르고, 끌고, 글쇠로 옮기고, 크기를 바꾸고, 잠근다."""
    desk = _free(tab, ui)
    desk.touch(*PHOTO, name="그림 고르기")
    desk.drag(PHOTO, (330, 420), name="그림 끌기")
    desk.keys("ArrowRight", "ArrowRight", "Shift+ArrowDown", name="글쇠로 옮기기")
    desk.touch(*BOX, name="상자 고르기")
    desk.drag((840, 320), (900, 380), name="상자 모서리 끌기")
    desk.drag((770, 176), (840, 230), name="상자 돌리기")
    desk.click("#dws-mt-lock-shape", name="상자 잠그기")
    desk.keys("ArrowRight", name="잠긴 것은 안 옮겨짐")
    desk.keys("Control+l", name="글쇠로 풀기")
    desk.touch(*ARROW, name="잠긴 화살표 고르기")
    desk.keys("Control+Shift+l", name="이 시트 모두 풀기")
    desk.touch(*WORD, name="글 고르기")
    desk.click("#dws-mt-eyedrop-text", name="스포이트")
    desk.touch(*PEN, name="획의 색 가져오기")
    desk.keys("Control+[", "Control+Shift+[", "Control+]", "Control+Shift+]", name="앞뒤 차례 바꾸기")
    desk.touch(*EMPTY, name="빈 곳 눌러 풀기")


def pick_many(tab: Tab, ui: str) -> None:
    """여럿을 골라 줄 맞추고, 함께 옮기고, 한꺼번에 지운다."""
    desk = _free(tab, ui)
    desk.touch(*BOX, name="상자 고르기")
    desk.touch(*WORD, hold="Shift", name="글 더 고르기")
    desk.touch(*PEN, hold="Shift", name="획 더 고르기")
    for kind in ("left", "hcenter", "right", "top", "vcenter", "bottom", "hdistribute", "vdistribute"):
        desk.click(f'[data-align="{kind}"]', name=f"줄 맞추기 {kind}")
        desk.keys("Control+z", name=f"{kind} 되돌리기")
    desk.drag((560, 170), (900, 620), name="끌어서 여럿 고르기")
    desk.keys("ArrowDown", "Shift+ArrowLeft", name="함께 옮기기")
    desk.keys("Control+a", name="모두 고르기")
    desk.keys("Control+d", name="모두 풀기")
    desk.keys("Control+a", "Delete", name="모두 지우기")
    desk.click("#dws-btn-undo", name="되돌리기")


def copy_and_paste(tab: Tab, ui: str) -> None:
    """베끼고 붙이고 잘라 내고, Alt 로 끌어 베끼고, 다른 시트에 붙인다."""
    desk = _free(tab, ui)
    desk.touch(*BOX, name="상자 고르기")
    desk.keys("Control+c", "Control+v", name="베껴 붙이기")
    desk.keys("Control+v", name="한 번 더 붙이기")
    desk.keys("Control+j", name="제자리에 베끼기")
    desk.keys("Delete", name="지우기")
    desk.drag(WORD, (800, 720), hold="Alt", name="Alt 로 끌어 베끼기")
    desk.keys("Control+x", name="잘라 내기")
    desk.click(".dws-tab", 1, name="둘째 시트", ms=1500)
    desk.keys("Control+v", name="둘째 시트에 붙이기")
    desk.keys("Backspace", name="붙인 것 지우기")
    desk.click(".dws-tab", 0, name="첫 시트로", ms=1500)
    desk.keys("Control+z", "Control+z", name="두 번 되돌리기")


def presets(tab: Tab, ui: str) -> None:
    """프리셋을 넣고, 고른 글을 프리셋으로 남기고, 지운다. 옛 틀에서 한다."""
    desk = _free(tab, ui, OLD_FORM)
    if ui == "v2":
        tab.note("프리셋", "단추가 숨어 있음" if not tab.visible("#dws-btn-preset").count() else "단추가 보임")
        return
    for nth in range(5):
        desk.press("#dws-btn-preset")
        desk.click("#dws-preset-menu .dws-menu-item", nth, name=f"프리셋 {nth}")
        desk.keys("Escape", name=f"프리셋 {nth} 끝내기", ms=300)
    desk.touch(690, 130, name="글 고르기")
    desk.press("#dws-btn-preset")
    desk.click(".dws-preset-add", name="고른 글을 프리셋으로", ms=1200)
    desk.press("#dws-btn-preset")
    desk.click(".dws-preset-ins", name="남긴 프리셋 넣기")
    desk.keys("Escape", name="글 끝내기")
    desk.press("#dws-btn-preset")
    desk.click(".dws-preset-del", name="프리셋 지우기", ms=1200)
