"""AS 기사 휴대폰 화면의 장면: 목록 · 상세 · 방문 결과 저장. AS 기사 화면의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.behave.construction_steps import QUIET, choose, enter, refuse_posts, round_trips, write
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/erp/as"
ROOT = ".erp-as-installer"
LOOK = Look(page=PAGE, screen=Screen(whole=(ROOT, ".modal.show"), texts=(".toast", ".foms-toast"), history=True), rest=700, quiet=QUIET)
OPEN, CLOSE = "[data-asi-open]", "[data-asi-close]"
TAB = '.asi-ptab[data-asi-p="{}"]'
SAVE, TEXT, FILES = "[data-v-save]", "[data-v-text]", "[data-v-file]"
VERDICT_API = "**/as/installer-verdict"


def phone_list(tab: Tab) -> None:
    """날짜 · 지역 · 끝낸 AS 를 오간다."""
    enter(tab, PAGE)
    tab.go(PAGE)
    for button in ('[data-asi-day="2026-12-17"]', "[data-asi-nodate]", '[data-asi-view="region"]', "[data-asi-region]",
                   '[data-asi-state="done"]', '[data-asi-view="date"]', '[data-asi-state="open"]'):
        if tab.visible(button).count():
            tab.click(button, ms=1200)
    tab.answer("**/api/as/installer-board*", 500, '{"success":false}')
    tab.click('[data-asi-state="done"]', name="목록을 못 읽음", ms=1200)
    tab.real_answer("**/api/as/installer-board*")
    tab.reload()


def phone_detail(tab: Tab) -> None:
    """상세를 열고 칸마다 보고 닫는다."""
    enter(tab, PAGE)
    tab.go(PAGE)
    tab.click(OPEN, ms=1500)
    for name in ("asdw", "done", "orig", "cons", "cust"):
        if tab.visible(TAB.format(name)).count():
            tab.click(TAB.format(name), ms=600)
    tab.click(CLOSE, ms=900)
    tab.click(OPEN, 1, ms=1500)
    tab.click(CLOSE, ms=900)
    tab.answer("**/erp/as/installer-detail/*", 0, "")
    tab.click(OPEN, 2, name="상세가 끊김", ms=1200)


def _verdict(tab: Tab, kind: str, text: str) -> None:
    tab.click(OPEN, ms=1500)
    tab.click(f'[data-asi-verdict="{kind}"]', ms=900)
    tab.click("[data-v-cancel]", ms=600)
    tab.click(f'[data-asi-verdict="{kind}"]', ms=900)
    write(tab, TEXT, text, "글 적음")
    choose(tab, FILES, 2, "사진 고름", 600)
    if tab.visible("[data-v-drop]").count():
        tab.click("[data-v-drop]", ms=500)


def phone_resolved(tab: Tab) -> None:
    """완결: 거절당하고, 끊기고, 저장된다."""
    enter(tab, PAGE)
    tab.go(PAGE)
    _verdict(tab, "ok", "경첩을 바꿈")
    for status in (500, 0):
        refuse_posts(tab, VERDICT_API, status)
        tab.click(SAVE, name=f"저장 {status}", ms=1500)
        tab.real_answer(VERDICT_API)
    tab.click(SAVE, name="저장", ms=4000)
    tab.click('[data-asi-state="done"]', ms=1500)


def phone_unresolved(tab: Tab) -> None:
    """미결을 저장하고 목록을 새로 읽는다."""
    enter(tab, PAGE)
    tab.go(PAGE)
    _verdict(tab, "ng", "문짝을 다시 가져와야 함")
    tab.click(SAVE, name="저장", ms=4000)
    tab.reload()


def phone_no_text(tab: Tab) -> None:
    """글을 적지 않고 미결로 저장한다."""
    enter(tab, PAGE)
    tab.go(PAGE)
    tab.click(OPEN, ms=1500)
    tab.click('[data-asi-verdict="ng"]', ms=900)
    tab.click(SAVE, name="글 없이 저장", ms=4000)


def phone_photo_refused(tab: Tab) -> None:
    """결과는 저장되고 사진만 못 올린다. 다시 올린다. 오늘 집은 앞 장면이 다 써서 내일 집으로 한다."""
    enter(tab, PAGE)
    tab.go(PAGE)
    tab.click('[data-asi-day="2026-12-17"]', ms=1200)
    _verdict(tab, "ok", "손잡이를 조임")
    refuse_posts(tab, "**/attachments*")
    refuse_posts(tab, "**/attachments/**")
    tab.click(SAVE, name="사진만 거절", ms=5000)
    tab.real_answer("**/attachments*")
    tab.real_answer("**/attachments/**")
    if tab.visible(SAVE).count():
        tab.click(SAVE, name="사진 다시 올림", ms=4000)


def phone_shell(tab: Tab) -> None:
    """세 번 나갔다 온 뒤 상세를 열고 방문 결과 창을 연다."""
    enter(tab, PAGE)
    round_trips(tab, PAGE, ROOT, "/erp/construction/dashboard")
    tab.click(OPEN, ms=1500)
    tab.click('[data-asi-verdict="ok"]', ms=900)
    tab.click("[data-v-cancel]", ms=600)


RUNS = [Run("as_installer", "phone", act) for act in (
    phone_list, phone_detail, phone_shell, phone_resolved, phone_unresolved, phone_no_text, phone_photo_refused)]
