"""도면 마법사의 새 화면(v2)에만 있는 칸: 칸으로 정리하기, 제품 · 칸 · 사진 탭, 특이 사항, 강조 문구, 틀과 크기, 규칙, ⋯ 메뉴.

묶음은 `drawing_wizard.py` 의 RUNS 가 부른다.
"""
from __future__ import annotations

from tools.qa.behave.drawing_wizard_desk import NEW_FORM, OLD_FORM, Desk
from tools.qa.behave.drawing_wizard_pictures import DOOR, FRONT, KNOWS, PHOTO, PLAN, SOLID
from tools.qa.behave.tab import Tab


def _five_pictures(tab: Tab) -> Desk:
    """다섯 장이 저마다의 칸에 놓인 시트. 하나는 종류를 모르는 그림이다."""
    tab.context.add_init_script(KNOWS)
    desk = Desk(tab, OLD_FORM, "v2")
    desk.open()
    desk.drop(FRONT, DOOR, SOLID, PLAN, PHOTO, name="다섯 장 끌어 놓기", ms=13000)
    return desk


def tidy_into_slots(tab: Tab) -> None:
    """손으로 놓인 시트를 칸으로 정리하고, 끌어서 고정하고, 고정을 풀고, 자유 배치와 오간다."""
    desk = Desk(tab, NEW_FORM, "v2")
    desk.open()
    desk.click(".dws-v2-banner-btn", 0, name="칸으로 정리하기", ms=2000)
    desk.keys("Control+z", name="정리한 것 되돌리기", ms=1200)
    desk.click("#dws-v2-rearrange", name="다시 배치", ms=1500)
    x, y = desk.middle("image")
    desk.drag((x, y), (x + 120, y + 60), name="그림 끌어 고정하기", ms=1200)
    desk.click("#dws-v2-unpin", name="고정 풀고 모두 다시", ms=1500)
    desk.click('[data-v2-mode="free"]', name="자유 배치", ms=1000)
    desk.click('[data-v2-mode="auto"]', name="자동 배치", ms=1500)


def sort_in_cards(tab: Tab) -> None:
    """왼쪽 칸에서 작은 그림을 누르고, 다른 칸으로 끌고, 모르는 그림의 종류를 고른다."""
    desk = _five_pictures(tab)
    desk.click(".dws-part-status-unsure", name="확인할 그림 열기", ms=1000)
    desk.click(".dws-v2-check-pic", 0, name="그 그림 짚어 보기", ms=1000)
    desk.click(".dws-v2-check-btn", 0, name="종류 고르기", ms=1500)
    desk.keys("Escape", name="고른 것 풀기")
    desk.click(".dws-v2-thumb", 0, name="작은 그림 누르기")
    desk.later()
    cards = tab.visible(".dws-v2-card:has(.dws-v2-thumb)")
    tab.visible(".dws-v2-thumb").first.drag_to(cards.last)
    desk.snap("다른 칸으로 끌기", 1500)
    if tab.visible(".dws-v2-choose-btn").count():
        desk.click(".dws-v2-choose-btn", 0, name="어느 종류인지 고르기", ms=1500)
    for part in ("products", "slots"):
        desk.click(f'[data-v2-tab="{part}"]', name=f"왼쪽 탭 {part}")
    desk.click('[data-v2-tab="products"]', name="제품 탭")
    desk.click(".dws-product", 1, name="둘째 제품 시트", ms=1800)


def notes_and_stamp(tab: Tab) -> None:
    """특이 사항을 더하고 고치고 지우고, 강조 문구를 넣고 바꾸고 뺀다."""
    desk = _five_pictures(tab)
    add = tab.visible(".dws-v2-note-add .dws-v2-note-input").first
    for text in ("벽이 기울었음", "콘센트 위치 확인"):
        desk.later()
        add.fill(text)
        desk.click(".dws-v2-note-addbtn", 0, name=f"특이 사항 {text}", ms=1200)
    desk.later()
    tab.visible(".dws-v2-note-row:not(.dws-v2-note-add) .dws-v2-note-input").first.fill("벽이 많이 기울었음")
    desk.keys("Enter", name="특이 사항 고치기", ms=1200)
    if tab.visible(".dws-v2-note-kind").count():
        desk.click(".dws-v2-note-kind", 0, name="특이 사항 갈래 바꾸기", ms=1200)
    desk.click(".dws-v2-note-del", 0, name="특이 사항 지우기", ms=1200)
    desk.click(".dws-v2-stamp-quick", 0, name="강조 문구 고르기", ms=1200)
    desk.later()
    tab.visible(".dws-v2-stamp-input").first.fill("현장 확인")
    desk.keys("Enter", name="강조 문구 쓰기", ms=1200)
    desk.click('.dws-v2-stamp-quick:has-text("빼기")', name="강조 문구 빼기", ms=1200)
    if tab.visible(".dws-v2-stamp-forget").count():
        desk.click(".dws-v2-stamp-forget", 0, name="쓴 문구 잊기", ms=1200)


def frame_and_size(tab: Tab) -> None:
    """오른쪽 칸에서 틀과 스타일, 주 그림 크기, 규칙을 바꾼다."""
    desk = _five_pictures(tab)
    for nth in range(tab.visible("#dws-v2-styles .dws-v2-tpl").count()):
        desk.click("#dws-v2-styles .dws-v2-tpl", nth, name=f"스타일 {nth}", ms=1300)
    for nth in range(min(3, tab.visible("#dws-v2-templates .dws-v2-tpl:not([disabled])").count())):
        desk.click("#dws-v2-templates .dws-v2-tpl:not([disabled])", nth, name=f"틀 {nth}", ms=1300)
    if tab.visible(".dws-v2-tpl-back").count():
        desk.click(".dws-v2-tpl-back", name="추천 틀로", ms=1300)
    desk.later()
    tab.visible(".dws-v2-size-range").first.focus()
    desk.keys("ArrowLeft", "ArrowLeft", "ArrowLeft", name="주 그림 줄이기", ms=1300)
    if tab.visible(".dws-v2-size-auto").count():
        desk.click(".dws-v2-size-auto", name="크기 자동으로", ms=1300)
    desk.click("#dws-v2-detail-toggle", name="자세히 펴기")
    for nth in range(tab.visible(".dws-v2-toggle").count()):
        desk.click(".dws-v2-toggle", nth, name=f"규칙 {nth}", ms=1300)
    desk.click(".dws-v2-seen-row", 0, name="까닭 줄 누르기")


def more_menu(tab: Tab) -> None:
    """⋯ 메뉴에서 자동 채움 · 계산 칸 · 도움말을 연다."""
    desk = Desk(tab, NEW_FORM, "v2")
    desk.open()
    desk.write_cell("product_name", "손으로 쓴 이름")
    desk.click("#dws-v2-more", name="⋯ 메뉴")
    desk.click('[data-v2-for="dws-btn-autofill"]', name="자동 채움 창")
    desk.click("#dws-autofill-mode-all", name="모두 덮어쓰기로", ms=1500)
    desk.click("#dws-autofill-apply", name="채우기")
    desk.press("#dws-v2-more")
    desk.click('[data-v2-for="dws-btn-calc"]', name="계산 칸", ms=1500)
    desk.press("#dws-v2-more")
    desk.click('[data-v2-for="dws-btn-help"]', name="도움말")
    desk.click("#dws-help-close", name="도움말 닫기")
