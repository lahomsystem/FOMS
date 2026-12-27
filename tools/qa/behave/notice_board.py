"""직원 공지 창과 목록, 관리자 공지 화면에서 하는 일들. 공지의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py notice_board --data alerts …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import json

from tools.qa.behave.notice_tab import arrive, close_notices, close_urgent, still
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

HOME = "/erp/dashboard"
LIST = "/notices"
ADMIN = "/admin/notices"
LOOK = Look(page=ADMIN, screen=Screen(
    whole=("[data-foms-notice-popup]", "[data-foms-notice-gallery]", "[data-foms-notice-list]", ".foms-notice-admin"),
    texts=("body",), unseen=("class", "style"), styled=True, history=True), quiet=("favicon",))
OK = "[data-foms-notice-ok]"
THUMB = "[data-foms-notice-thumb]:visible"
ITEM = ".foms-notice-item__head"
SUBMIT = "[data-notice-submit]"
FAILED = json.dumps({"success": False, "error": "지금은 처리하지 못했습니다"}, ensure_ascii=False)
PICTURE = bytes.fromhex(
    "89504e470d0a1a0a0000000d4948445200000001000000010802000000907753de"
    "0000000c49444154789c63f8cfc0000003010100c9fe92ef0000000049454e44ae426082")


def popup(tab: Tab) -> None:
    """창은 확인으로만 닫힌다. 저장이 끊기면 창이 남고, 다시 누르면 다음 공지로 넘어간다."""
    still(tab)
    arrive(tab, HOME)
    close_urgent(tab)
    tab.key("Escape", name="Esc", ms=500)
    for _ in range(3):
        tab.key("Tab", name="Tab", ms=200)
    tab.answer("**/api/notices/*/ack", 500, FAILED)
    tab.click(OK, name="확인이 저장되지 않음", ms=1200)
    tab.real_answer("**/api/notices/*/ack")
    for _ in range(4):
        if tab.page.locator(f"{OK}:visible").count():
            tab.click(OK, name="확인", ms=1500)
    arrive(tab)


def popup_gone(tab: Tab) -> None:
    """그새 내려간 공지는 오류 글 없이 다음 공지로 넘어간다."""
    still(tab)
    arrive(tab, HOME)
    close_urgent(tab)
    tab.answer("**/api/notices/*/ack", 404, FAILED)
    for _ in range(3):
        if tab.page.locator(f"{OK}:visible").count():
            tab.click(OK, name="내려간 공지", ms=1200)
    tab.real_answer("**/api/notices/*/ack")
    arrive(tab)


def listing(tab: Tab) -> None:
    """목록을 펼치면 읽은 것이 되고, 사진을 크게 보고 넘기고 닫는다."""
    still(tab)
    arrive(tab, HOME)
    close_urgent(tab)
    close_notices(tab)
    arrive(tab, LIST)
    tab.click_each(ITEM, 4, ms=900)
    tab.click(THUMB, 0, name="사진 크게", ms=900)
    tab.key("ArrowRight", name="다음 사진", ms=600)
    tab.key("ArrowLeft", name="앞 사진", ms=600)
    tab.click(".foms-notice-gallery__close", name="닫기", ms=600)
    tab.click(THUMB, 1, name="둘째 사진", ms=900)
    tab.key("Escape", name="Esc 로 닫기", ms=600)
    tab.click_each(".foms-notice-filter__btn", 3, ms=1500)
    arrive(tab)


def admin_list(tab: Tab) -> None:
    """지우기는 취소하면 아무 일도 없고, 지우면 줄이 사라진다."""
    still(tab)
    arrive(tab, ADMIN)
    tab.page.evaluate("window.confirm = question => { console.warn('취소한 질문: ' + question); return false; }")
    tab.click("[data-notice-delete]", 0, name="지우기 취소")
    arrive(tab)
    tab.answer("**/api/admin/notices/*", 500, FAILED)
    tab.click("[data-notice-delete]", 0, name="지우기가 거절됨", ms=1500)
    tab.real_answer("**/api/admin/notices/*")
    tab.click("[data-notice-delete]", 0, name="지우기", ms=2000)


def _fill(tab: Tab, title: str, body: str) -> None:
    tab.page.locator("#notice-title").fill(title)
    tab.page.locator("#notice-body").fill(body)
    tab.snap("글 적기", 900)


def admin_write(tab: Tab) -> None:
    """쓰다가 나갔다 와도 글이 남고, 사진 둘을 붙여 올리면 목록에 나온다."""
    still(tab)
    arrive(tab, f"{ADMIN}/new")
    tab.click(SUBMIT, name="빈 채로 올리기")
    _fill(tab, "새 공지", "첫 줄\n둘째 줄")
    tab.click('[data-notice-field="display_mode"][value="LIST"]', name="목록에만")
    tab.click("#notice-pinned", name="맨 위에 고정")
    arrive(tab, ADMIN, name="다른 화면")
    arrive(tab, f"{ADMIN}/new", name="다시 오면")
    tab.click('[data-audience-chip="staff-all"]', name="직원 모두")
    tab.click('[data-audience-chip="partner-all"]', name="협력사 모두")
    tab.click('[data-preview-side="partner"]', name="협력사 미리보기")
    tab.click_each("[data-audience-chips] button:visible", 4, ms=300)
    for nth in (1, 2):
        picture = {"name": f"사진{nth}.png", "mimeType": "image/png", "buffer": PICTURE}
        tab.page.locator("[data-images-input]").set_input_files([picture])
        tab.snap(f"사진 {nth}장", 2500)
    tab.click("[data-images-list] .foms-notice-thumb", name="올린 사진 크게", ms=900)
    tab.click(".foms-notice-gallery__close", name="닫기", ms=600)
    tab.click_each("[data-images-list] [data-image-action]:enabled", 2, ms=700)
    tab.click('[data-audience-chip="staff-all"]', name="받는 사람")
    tab.click(SUBMIT, name="올리기", ms=3500)


def admin_edit(tab: Tab) -> None:
    """고친 것이 저장되고, 거절되면 쓰던 글이 남는다."""
    still(tab)
    arrive(tab, f"{ADMIN}/9/edit")
    _fill(tab, "고친 공지", "고친 내용")
    tab.answer("**/api/admin/notices/9", 400, FAILED)
    tab.click(SUBMIT, name="저장이 거절됨", ms=1500)
    tab.real_answer("**/api/admin/notices/9")
    tab.click(SUBMIT, name="저장", ms=3500)


def admin_status(tab: Tab) -> None:
    still(tab)
    arrive(tab, f"{ADMIN}/1/status")
    tab.click("[data-status-only-pending]", name="모두 보기")
    tab.click('[data-status-tab="partner"]', name="협력사")
    tab.click('[data-status-tab="staff"]', name="본사")
    tab.click("[data-status-refresh]", name="새로 보기", ms=1200)
    tab.answer("**/api/admin/notices/1/status", 500, FAILED)
    tab.click("[data-status-refresh]", name="못 받음", ms=1200)


SIZES = ("pc", "phone")
#: 자료는 묶음마다 되돌아가지 않는다. 한 사람이 다 하면 PC 에서 확인한 공지가 다른 크기에서는 뜨지 않으니 사람을 나눈다.
RUNS = [
    *(Run(who, size, act) for who, size in (("drawing", "pc"), ("drawing_tablet", "tablet"), ("drawing_phone", "phone")) for act in (popup_gone, popup)),
    Run("viewer", "pc", listing), Run("viewer_phone", "phone", listing),
    *(Run("admin", size, act) for size in SIZES for act in (admin_status, admin_write, admin_edit, admin_list)),
]
