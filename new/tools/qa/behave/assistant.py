"""상담 AI 화면에서 하는 일들: 관리 화면과 상담 직원의 보내기 · 수정하기 화면. 옛 코드를 지울 때 함께 지운다.

    python -X utf8 tools/qa/same_actions.py assistant --data assistant …      부르는 법은 same_actions.py 맨 위

보내기는 준비물(`tools/qa/fixtures/assistant.py`)의 가짜 채널톡이 받는다. 묶음은 위에서 아래로 같은 서버에서 이어 돈다.
"""
from __future__ import annotations

import json

from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

PAGE = "/admin/cs-agent"
ROOTS = ("[data-cs-agent-panel]", "main.cs-send")
LOOK = Look(page=PAGE, screen=Screen(whole=ROOTS, texts=ROOTS, styled=True), quiet=("/api/notices", "notif"), headers=True, rest=900)
SEND, DISCARD, REWRITE = "[data-cs-send-go]", "[data-cs-discard]", "[data-cs-rewrite-go]"
SWITCH, BRAIN, RECORDS = "#cs-tab-switch-btn", "#cs-tab-brain-btn", "#cs-tab-records-btn"
ACTIONS = "**/api/cs-agent/turns/**"


def _turn(number: int, screen: str) -> str:
    return f"/cs-agent/turns/{number}/{screen}?c=uc-{number}"


def _write(tab: Tab, target: str, text: str) -> None:
    """칸에 글을 넣고, 테두리 색이 다 바뀐 뒤에 적는다. Enter 는 누르지 않는다."""
    tab.visible(target).first.fill(text)
    tab.snap(f"적음 {target}", 700)


def panel_tabs(tab: Tab) -> None:
    """탭 셋을 오가고 새로고침한다."""
    tab.go(PAGE)
    for button in (BRAIN, RECORDS, SWITCH):
        tab.click(button)
    tab.click(RECORDS)
    tab.click("[data-cs-reload]", ms=1500)
    tab.reload()


def panel_switches(tab: Tab) -> None:
    """멈춤 · 다시 켜기, 초안 방식 하나하나, 계산기 값 확인."""
    tab.go(PAGE)
    tab.click('[data-cs-loop="off"]', ms=1500)
    tab.click('[data-cs-loop="on"]', ms=1500)
    for nth in range(tab.page.locator("[data-cs-draft]").count()):
        tab.click("[data-cs-draft]:not(:disabled)", nth, ms=1500)
    tab.click("[data-cs-calc-check]", ms=1500)


def panel_settings(tab: Tab) -> None:
    """설정을 바꿔 저장하고, 틀린 값과 빈 값도 저장해 본다."""
    tab.go(PAGE)
    tab.click(BRAIN)
    numbers = tab.visible("#cs-tab-brain input[data-setting]")
    names = [numbers.nth(nth).get_attribute("id") for nth in range(min(4, numbers.count()))]
    for name in names:
        was = tab.page.locator(f"#{name}").input_value()
        for value in ("-1", "", was):
            _write(tab, f"#{name}", value)
            tab.click("[data-cs-save]", ms=1500)
            if not tab.visible(f"#{name}").count():
                tab.click(BRAIN)
    tab.pick('select[data-setting][data-kind="bool"]', 1)
    tab.click("[data-cs-save]", ms=1500)


def panel_refusals(tab: Tab) -> None:
    """서버가 거절하거나 끊기거나 엉뚱한 답을 줄 때."""
    answers = [(409, '{"success": false, "data": null, "error": "다른 사람이 먼저 바꿨어요."}'), (500, "<html>오류</html>"),
               (200, "{}"), (0, "")]
    for status, body in answers:
        tab.new_page(PAGE)
        tab.answer("**/api/admin/cs-agent/**", status, body)
        for target in ('[data-cs-loop="off"]', "[data-cs-calc-check]"):
            tab.click(target, name=f"답 {status} {body[:12]} {target}", ms=1200)
        tab.press(BRAIN)
        tab.click("[data-cs-save]", name=f"답 {status} {body[:12]} 저장", ms=1200)


def send_as_is(tab: Tab) -> None:
    """그대로 보낸다. 손님이 더 썼거나 직원이 먼저 답한 상담도 보내 본다."""
    for number in (1, 2, 3):
        tab.go(_turn(number, "send"))
        tab.click(SEND, name=f"{number}번 보내기", ms=2500)
        if tab.visible(f"{SEND}:not(:disabled)").count():
            tab.click(SEND, name=f"{number}번 한 번 더", ms=2500)
        tab.reload()


def send_twice(tab: Tab) -> None:
    """보내는 동안 또 누른다. 보낸 요청은 하나여야 한다."""
    tab.go(_turn(13, "send"))
    tab.page.evaluate("s => { const one = document.querySelector(s); one.click(); one.click(); one.click(); }", SEND)
    tab.snap("세 번 누름", 2500)
    tab.reload()


def edit_and_send(tab: Tab) -> None:
    """글을 고치고 까닭과 자세한 이유를 적어 보낸 뒤, 이유를 다시 저장한다."""
    tab.go(_turn(6, "edit"))
    _write(tab, "#cs-send-text", "")
    tab.click(SEND, name="빈 글 보내기")
    _write(tab, "#cs-send-text", "안녕하세요 고객님, 선반 깊이는 300mm 입니다.\n더 궁금하신 점은 편하게 물어봐 주세요.")
    tab.pick("#cs-send-reason", 1)
    tab.click("[data-cs-detail] summary")
    _write(tab, "#cs-detail-text", "깊이 값이 달랐어요")
    tab.click(SEND, name="고쳐서 보내기", ms=3000)
    if tab.visible("[data-cs-detail-save]").count():
        tab.click("[data-cs-detail-save]", ms=2000)
    tab.reload()


def edit_rewrite(tab: Tab) -> None:
    """고칠 말을 비운 채로, 또 적어서 다시 쓰기를 부탁하고 다시 연다."""
    tab.go(_turn(12, "edit"))
    tab.click(REWRITE, name="고칠 말 없이")
    _write(tab, "#cs-send-note", "인사말을 빼 주세요")
    tab.click(REWRITE, name="다시 쓰기", ms=3000)
    tab.reload()


def send_refusals(tab: Tab) -> None:
    """보내기 · 버리기 · 다시 쓰기의 답이 거절 · 끊김 · 확인 중일 때."""
    answers = [(403, {"success": False, "data": None, "error": "열쇠가 맞지 않아요."}),
               (409, {"success": False, "data": {"state": "unknown"}, "error": "확인 중이에요."}), (500, {}), (0, {})]
    for screen in ("send", "edit"):
        for status, body in answers:
            tab.new_page(_turn(11, screen))
            tab.answer(ACTIONS, status, json.dumps(body, ensure_ascii=False))
            for target in (SEND, DISCARD):
                if tab.visible(f"{target}:not(:disabled)").count():
                    tab.click(target, name=f"{screen} 답 {status} {target}", ms=1500)
            if tab.visible(f"{REWRITE}:not(:disabled)").count():
                _write(tab, "#cs-send-note", "더 짧게")
                tab.click(REWRITE, name=f"{screen} 답 {status} 다시 쓰기", ms=1500)


def every_state(tab: Tab) -> None:
    """차례의 상태마다 두 화면을 연다."""
    for number in range(1, 12):
        for screen in ("send", "edit"):
            tab.go(_turn(number, screen), f"{number}번 {screen}")


def discard_it(tab: Tab) -> None:
    """초안을 버리고 다시 연다."""
    tab.go(_turn(11, "send"))
    tab.click(DISCARD, ms=2000)
    tab.reload()


SENDING = (send_refusals, every_state, send_as_is, send_twice, edit_and_send, edit_rewrite, discard_it)
RUNS = [
    *(Run("admin", size, act) for size in ("pc", "phone") for act in (panel_tabs, panel_refusals)),
    *(Run("admin", "pc", act) for act in (panel_settings, panel_switches)),
    *(Run("cs", "phone", act) for act in SENDING),
    Run("cs", "pc", every_state)]
