"""완료 화면: 사진 크게 보기 · 사진 올리기 · AS 접수 창 · 정산 창. 묶음은 `completion.py` 의 RUNS 가 부른다.

완료 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.tab import Tab

PAGE = "/erp/completion"
BIG_PHOTO = ".foms-cmp-viewer__frame img"
CLOSE = "[data-viewer-close]"
REFUSED = '{"success":false,"message":"거절 <b>글</b>"}'
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360f8cfc0f01f0005000"
                    "1ff56c7258d0000000049454e44ae426082")


def viewer(tab: Tab, path: str, opener: str, first: str = "") -> None:
    """사진을 크게 열고, 넘기고, 여러 길로 닫는다: 단추 · 뒤로 가기 · Esc · 바깥 누르기."""
    tab.go(path)
    if first:
        tab.click(first)
    if not tab.click(opener):
        return
    for step in ("1", "-1", "-1"):
        tab.click(f'[data-viewer-step="{step}"]')
    for key in ("ArrowRight", "ArrowLeft", "a"):
        tab.key(key)
    tab.click("[data-viewer-go]", 1)
    tab.click(CLOSE, ms=1100)
    tab.click(opener)
    tab.back()
    tab.click(opener)
    tab.key("Escape")
    tab.click(opener)
    if tab.click(BIG_PHOTO, ms=1300):  # 사진이 없는 창이면 뒤로 한 번에 창이 닫히고, 두 번이면 화면을 떠난다
        tab.back()
    tab.back()
    tab.click(opener)
    if tab.click(BIG_PHOTO, ms=1300):
        tab.key("Escape")
    tab.key("Escape")
    tab.click(opener)
    tab.page.mouse.click(3, 3)
    tab.snap("바깥 누름", 1100)
    if tab.visible(CLOSE).count():
        tab.click(CLOSE, ms=1100)
    tab.click(opener)
    tab.back()
    tab.forward()
    tab.back()


def pc_viewer(tab: Tab) -> None:
    viewer(tab, f"{PAGE}?focus_order=552", "[data-cmp-detail] [data-cmp-view]")


def pc_visit_viewer(tab: Tab) -> None:
    """다시 간 집(AS · 다시 시공)의 사진."""
    opener = "[data-cmp-detail] [data-cmp-vview]"
    tab.go(PAGE)
    tab.click('[data-cmp-desk-day="2026-12-11"]')
    tab.click("[data-cmp-queue] .is-visit.wd-undone")
    tab.click(opener)
    tab.key("ArrowRight")
    tab.click(BIG_PHOTO, ms=1300)
    tab.back()
    tab.back()
    tab.click(opener)
    tab.click(CLOSE, ms=1100)


def phone_viewer(tab: Tab) -> None:
    viewer(tab, PAGE, "[data-cmp-view]:not(:disabled), [data-cmp-vview]:not(:disabled)")


def phone_photos(tab: Tab) -> None:
    viewer(tab, PAGE, ".foms-cmp-thumb")


def phone_week_photos(tab: Tab) -> None:
    viewer(tab, PAGE, ".foms-cmp-thumb", "[data-tab=week]")


def phone_boss_photos(tab: Tab) -> None:
    viewer(tab, PAGE, "[data-cmp-view]:not(:disabled)", '[data-cmp-day="2026-12-11"]')


def upload(tab: Tab, button: str) -> None:
    """파일 고르는 창에서 사진 두 장을 골라 올린다."""
    with tab.page.expect_file_chooser() as chosen:
        tab.visible(button).first.click()
    tab.note("고르는 칸", tab.page.evaluate("() => [...document.querySelectorAll('input[type=file]')]"
                                       ".map(box => [box.accept, box.multiple, box.hidden, box.hasAttribute('data-foms-no-capture')])"))
    chosen.value.set_files([{"name": f"시험{n}.png", "mimeType": "image/png", "buffer": PNG} for n in (1, 2)])
    tab.snap("올린 직후", 3500)
    tab.snap("올린 뒤", 2500)


def refuse_uploads(tab: Tab, pattern: str) -> None:
    """사진 저장만 거절한다. 읽는 요청은 서버로 보낸다."""
    tab.page.route(pattern, lambda route: route.fulfill(status=500, content_type="application/json", body='{"success":false,"message":"안 됨"}')
                   if route.request.method == "POST" else route.fallback())


def field_upload(tab: Tab) -> None:
    in_list, in_viewer, api = "[data-cmp-upload]", "[data-viewer-upload]", "**/attachments*"
    tab.go(f"{PAGE}?focus_order=552")
    tab.note("올리는 단추", [tab.page.locator(button).count() for button in (in_list, in_viewer)])
    if tab.visible(in_viewer).count():
        upload(tab, in_viewer)
    if tab.visible(CLOSE).count():
        tab.click(CLOSE, ms=1100)
    if tab.visible(in_list).count():
        refuse_uploads(tab, api)
        upload(tab, in_list)
        tab.real_answer(api)
        upload(tab, in_list)
    if tab.click("[data-cmp-view]"):
        upload(tab, in_viewer)


def send_through_shell(tab: Tab, name: str, ms: int) -> None:
    """접수 단추를 누른다. 셸이 폼을 가로채 화면을 새로 그리는 사이에 저장이 끝난다."""
    if tab.press(".foms-cmp-sheet [type=submit]", ms=ms):
        tab.snap(name, 0, merge="")


def as_sheet(tab: Tab, opener: str) -> None:
    """AS 접수 창: 빈 글 · 빈칸만 · 거절 · 끊김 · 접수. 끝에는 셸이 폼을 가로채는 실제 흐름으로 한 번 더 한다."""
    send, box, api = ".foms-cmp-sheet [type=submit]", ".foms-cmp-sheet textarea", "**/as/register"

    def open_without_shell() -> bool:
        opened = tab.click(opener)
        if opened:
            tab.page.locator(".foms-cmp-sheet form").evaluate("form => form.setAttribute('data-foms-erp-no-shell', '')")
        return opened

    tab.go(PAGE)
    if not open_without_shell():
        return
    tab.click(send)
    tab.page.locator(box).fill("   ")
    tab.click(send)
    tab.page.mouse.click(3, 3)
    tab.snap("바깥 누름")
    open_without_shell()
    tab.click("[data-sheet-cancel]")
    open_without_shell()
    tab.answer(api, 400, REFUSED)
    tab.page.locator(box).fill("문이 <b>처집니다</b>\n둘째 줄 ")
    tab.click(send)
    tab.real_answer(api)
    tab.answer(api, 0, "")
    tab.click(send)
    tab.real_answer(api)
    tab.click(send, ms=2000)
    tab.snap("접수 뒤", 1500)
    if tab.click(opener):
        tab.click(send, name="셸 · 빈 글", ms=2500)
    if tab.click(opener):
        tab.page.locator(box).fill("셸로 보냄")
        send_through_shell(tab, "셸 · 접수", 3500)


def pc_as_sheet(tab: Tab) -> None:
    as_sheet(tab, "[data-cmp-detail] [data-cmp-as]")


def phone_as_sheet(tab: Tab) -> None:
    as_sheet(tab, "[data-cmp-as]")


def money(tab: Tab) -> None:
    """정산 창: 빈 채 저장 · 귀속마다 바뀌는 칸 · 거절 · 끊김 · 저장."""
    opener, save, api = '[data-action="open-settlement-modal"]', "#erp-settlement-submit", "**/settlement/issue"
    tab.go(f"{PAGE}?focus_order=552")
    if not tab.click(opener, ms=1000):
        return
    tab.click(save)
    for department in ("SALES", "CUSTOMER", "DRAWING", "PRODUCTION", "CONSTRUCTION"):
        tab.pick("#erp-settlement-department", department, f"귀속 {department}")
    tab.page.locator("#erp-settlement-charge-to-user").select_option(index=1)
    tab.page.locator("#erp-settlement-amount").fill("50000")
    tab.page.locator("#erp-settlement-reason").fill(" 시험 까닭 ")
    for status, body in ((400, '{"success":false,"message":"거절"}'), (0, "")):
        tab.answer(api, status, body)
        tab.click(save)
        tab.real_answer(api)
    tab.click(save, ms=1800)
    tab.click(opener, ms=1000)
    tab.click("#erp-settlement-modal [data-bs-dismiss]", ms=1000)
