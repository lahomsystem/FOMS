"""고객이 여는 공유 화면에서 하는 일들. 공유 링크 구역의 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py share --data files_share …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

ESTIMATE, DRAWING, BUNDLE = "/s/qa-estimate-1", "/s/qa-drawing-1", "/s/qa-bundle-1"
SAVE, COPY, PRINT = "[data-share-contract-save]", "[data-share-copy]", "[data-share-print]"
SHEET, ZIP = "[data-share-sheet]", "[data-share-zip]"
KAKAO = "Object.defineProperty(navigator, 'userAgent', {get: () => 'Mozilla/5.0 (Linux; Android 14) KAKAOTALK 11.0'})"
#: 복사한 글을 받아 적는다. `how` 가 fail 이면 거절하고 hang 이면 답하지 않는다.
CLIPBOARD = """window.copied = [];
Object.defineProperty(navigator, 'clipboard', {get: () => ({writeText: (text) => {
  window.copied.push(text);
  return '%s' === 'ok' ? Promise.resolve() : '%s' === 'fail' ? Promise.reject(new Error('막힘')) : new Promise(() => undefined);
}})});"""
#: 주문 탭의 제품 목록은 글꼴과 그림이 언제 왔느냐에 따라 잰 높이(min-height)가 달라진다.
LOOK = Look(page=BUNDLE, screen=Screen(whole=("body",), texts=("body",), unseen=("min-height",)), rest=900)
PHOTO = '<svg xmlns="http://www.w3.org/2000/svg" width="4" height="4"/>'


def _saved(tab: Tab, target: str, name: str) -> None:
    """누르고 받은 파일의 이름과 크기, 내용의 지문을 적는다."""
    with tab.page.expect_download(timeout=20_000) as coming:
        tab.press(target, ms=0)
    data = Path(coming.value.path()).read_bytes()
    tab.snap(name, 1200)
    tab.note("받은 파일", coming.value.suggested_filename, len(data), hashlib.sha256(data).hexdigest())


def contract_save(tab: Tab) -> None:
    tab.go(ESTIMATE)
    _saved(tab, SAVE, "그림으로 저장")
    _saved(tab, SAVE, "한 번 더 저장")


def contract_save_in_kakao(tab: Tab) -> None:
    tab.new_page(ESTIMATE, lambda one: one.page.add_init_script(KAKAO))
    tab.snap("카카오톡 안에서 연 계약서")
    _saved(tab, SAVE, "카카오톡 안에서 저장")
    _saved(tab, SAVE, "카카오톡 안에서 한 번 더")


def contract_save_fails(tab: Tab) -> None:
    tab.new_page(ESTIMATE, lambda one: one.answer("**/*html2canvas*", 0, ""))
    tab.click(SAVE, name="그림 도구를 못 받음", ms=1500)
    tab.snap("안내가 사라진 뒤", 3500)
    tab.click(SAVE, name="다시 눌러도 못 받음", ms=1500)


def _copy(tab: Tab, how: str) -> None:
    tab.new_page(ESTIMATE, lambda one: one.page.add_init_script(CLIPBOARD % (how, how)))
    tab.click(COPY, name=f"복사 {how}", ms=1100)
    tab.note("복사한 글", *tab.page.evaluate("window.copied"))
    tab.snap("글이 돌아온 뒤", 1700)


def copy_account(tab: Tab) -> None:
    for how in ("ok", "fail", "hang"):
        _copy(tab, how)


def print_page(tab: Tab) -> None:
    tab.new_page(BUNDLE, lambda one: one.page.add_init_script("window.printed = 0; window.print = () => { window.printed += 1; };"))
    tab.click(PRINT, name="인쇄")
    tab.note("인쇄를 부른 수", tab.page.evaluate("window.printed"))
    tab.page.evaluate("() => { window.print = () => { throw new Error('막힘'); }; }")
    tab.click(PRINT, name="인쇄가 막힘")
    tab.snap("인쇄가 막힌 뒤", 3500)


def printed_look(tab: Tab) -> None:
    """종이에 찍힐 모양. 화면용 단추와 안내가 빠져야 한다."""
    for page in (ESTIMATE, BUNDLE, DRAWING):
        tab.go(page)
        tab.page.emulate_media(media="print")
        tab.snap("인쇄 모양", 300)
        tab.note("그림 지문", hashlib.sha256(tab.page.screenshot(full_page=True)).hexdigest())
        tab.page.emulate_media(media="screen")


def drawing_sheet(tab: Tab) -> None:
    tab.go(DRAWING)
    _saved(tab, SHEET, "한 장으로 받기")
    _saved(tab, SHEET, "한 장으로 한 번 더 받기")


def drawing_sheet_fails(tab: Tab) -> None:
    tab.new_page(BUNDLE, lambda one: one.answer("**/drawings-sheet.png*", 503, "", "text/plain"))
    tab.click(SHEET, name="한 장으로 만들지 못함", ms=1500)
    tab.real_answer("**/drawings-sheet.png*")
    _saved(tab, SHEET, "다시 누름")
    tab.snap("받은 뒤", 1500)


def drawing_zip(tab: Tab) -> None:
    """단추를 가리지 않고 보이는 묶음 받기를 누르고, 8초 뒤에 풀리는지 본다."""
    tab.go("/s/qa-drawing-7")
    tab.click(ZIP, name="묶음 받기", ms=1000)
    tab.snap("풀린 뒤", 7600)


def big_photo(tab: Tab) -> None:
    tab.go(DRAWING)
    tab.click(".foms-share-view img", name="큰 사진")
    tab.key("ArrowRight")
    tab.key("Escape")


def broken_photo(tab: Tab) -> None:
    tab.new_page(DRAWING, lambda one: one.answer("**/qa-storage/**", 404, "", "text/plain"))
    tab.snap("사진을 못 받음")
    tab.click(".foms-share-view", name="못 받은 사진을 누름")
    tab.snap("누른 뒤", 1500)


def _open_send(tab: Tab) -> None:
    """고치기 화면의 주문 탭이 다 그려진 뒤 링크 창을 띄운다. 주문 사진은 한꺼번에 읽혀 차례가 흔들리므로 정해 둔 답을 준다."""
    def ready(one: Tab) -> None:
        one.page.add_init_script(CLIPBOARD % ("ok", "ok"))
        one.answer("**/api/files/**", 200, PHOTO, "image/svg+xml")

    tab.new_page("/edit/1?open=erp-order", ready, ms=4000)
    tab.forget()
    tab.page.evaluate("document.querySelector('#erp-share-open-btn, #erp-share-open-btn-sheet').click()")
    tab.snap("링크 창", 1500)


def send_link(tab: Tab) -> None:
    """종류를 고르고 만들고 복사하고 이력을 펴고 회수한다."""
    _open_send(tab)
    tab.click('label[for="erp-share-kind-estimate"]', name="견적서")
    tab.click("#erp-share-create-btn", name="링크 만들기", ms=1500)
    tab.click("#erp-share-copy-btn", name="복사", ms=300)
    tab.click("[data-share-history]", name="고객이 본 기록", ms=1000)
    tab.click("[data-share-revoke]", name="회수", ms=1500)


def send_message(tab: Tab) -> None:
    """만든 링크를 문자와 알림톡으로 보낸다. 보내는 곳은 가짜다."""
    _open_send(tab)
    tab.click("#erp-share-create-btn", name="링크 만들기", ms=1500)
    tab.click("#erp-share-sms-btn", name="문자", ms=2500)
    tab.click("#erp-share-alimtalk-btn", name="알림톡", ms=2500)


def send_fails(tab: Tab) -> None:
    """서버가 거절하거나 끊긴다."""
    _open_send(tab)
    tab.answer("**/api/share/create/**", 409, '{"success": false, "data": null, "error": "partner_order"}')
    tab.click("#erp-share-create-btn", name="거절", ms=1500)
    tab.answer("**/api/share/create/**", 502, "<html></html>", "text/html")
    tab.click("#erp-share-create-btn", name="오류 화면", ms=1500)


BOTH = (contract_save, contract_save_in_kakao, contract_save_fails, copy_account, printed_look, big_photo,
        broken_photo, send_link, send_message, send_fails)
PHONE = (drawing_sheet, drawing_sheet_fails)  # 한 장으로 받기는 좁은 화면에만 있다
RUNS = [Run("admin", size, act) for act in BOTH for size in ("pc", "phone")]
RUNS += [Run("admin", "pc", print_page), Run("admin", "pc", drawing_zip), *(Run("admin", "phone", act) for act in PHONE)]
