"""네이버 수집 이력에서 찾고 거르고, 수집 관리에서 저장하고 받아오기를 시키는 일들.

    python -X utf8 tools/qa/same_actions.py naver --data naver_ingest …      부르는 법은 same_actions.py 맨 위
"""
from __future__ import annotations

import json

from tools.qa.behave.naver_moves import CLOSE, DESK, DESK_LOOK, DESK_ROOT, HISTORY, UNSEEN, WINDOWS, move_clock, send
from tools.qa.behave.tab import Look, Run, Tab
from tools.qa.page_text import Screen

LOOK = Look(page=DESK, screen=Screen(whole=(DESK_ROOT, WINDOWS), texts=(DESK_ROOT, WINDOWS), unseen=UNSEEN, styled=True, history=True, storage="naver|wb"),
            quiet=DESK_LOOK.quiet, headers=True, rest=700)
FIND = "#wb-find"
CHIPS = ".wb-chip"
RUN_STATE = "**/run-state"
BACKFILL_STATE = "**/backfill-state"
#: 휴대폰에서 줄 어디를 눌러도 원본이 열린다.
LINES = ".wb-hist tbody tr[data-find]"


def found(rev: str, error: str = "", **more: object) -> str:
    """받아오기가 끝났다는 답."""
    return json.dumps({"success": True, "data": {"rev": rev, "last_error": error, **more}, "error": None}, ensure_ascii=False)


def old_address(tab: Tab) -> None:
    """이력으로 옮겨 주는 주소. 들어갈 수 없는 사람은 첫 화면으로 간다."""
    tab.go("/admin/naver-ingest")
    tab.go("/admin/naver-ingest?status=PENDING&page=2", "물음표 값과 함께")
    tab.go(HISTORY, "이력")


def filters(tab: Tab) -> None:
    """거르는 줄을 하나씩 누르고, 쪽을 넘기고, 앞뒤로 간다."""
    tab.go(HISTORY)
    for nth in range(tab.visible(CHIPS).count()):
        tab.click(CHIPS, nth)
    tab.go(HISTORY, "다시 처음")
    tab.click(".wb-pager a")
    tab.back()
    tab.forward()


def find(tab: Tab) -> None:
    """이력을 글로 찾는다."""
    tab.go(HISTORY)
    for words in ("시험", "없는글", "<b>%_", "  "):
        tab.visible(FIND).first.fill(words)
        tab.snap(f"적음 {words}")
        tab.key("Enter", name=f"찾음 {words}", ms=1300, on=FIND)


def details(tab: Tab) -> None:
    """원본을 창으로 보고, 받지 못했을 때도 본다. 작업대로 넘어간다."""
    tab.go(HISTORY)
    for nth in (0, 3):
        tab.click(".wb-hist-detail", nth)
        tab.click(CLOSE)
    for status in (404, 500, 0):
        tab.answer("**/admin/naver-ingest/*", status, "<p>안 됨</p>", "text/html")
        tab.click(".wb-hist-detail", 1, name=f"원본 {status}")
        tab.real_answer("**/admin/naver-ingest/*")
        tab.go(HISTORY, "다시 처음")
    tab.click(".wb-hist-open")


def expiry(tab: Tab) -> None:
    """네이버 연결 만료일을 적는다. 날짜를 고르면 바로 저장된다."""
    tab.go(HISTORY)
    for day in ("2027-03-31", "2026-12-20", "2026-12-10"):
        tab.click("#wb-expiry-edit")
        tab.visible("#wb-expiry-input").fill(day)
        tab.snap(f"만료일 {day}", 1200)
    tab.answer("**/app-expiry", 400, '{"success": false, "data": null, "error": "날짜가 <b>이상</b>합니다."}')
    tab.click("#wb-expiry-edit")
    tab.visible("#wb-expiry-input").fill("2027-01-01")
    tab.snap("저장하지 못함", 1200)


def ask(tab: Tab, button: str) -> None:
    """물음을 띄우고, 단추를 받을 만큼 시계를 옮긴다."""
    move_clock(tab, 0)
    tab.click(button)
    move_clock(tab, 3)


def collect(tab: Tab) -> None:
    """지금 받아오기: 그만두고, 시키고, 끝났거나 실패했다는 답을 받는다."""
    tab.go(HISTORY)
    ask(tab, "#wb-run-now")
    tab.click("#wb-ask-cancel")
    for name, state in (("끝남", found("바뀜", last_summary="수집 3 · 건너뜀 1")), ("실패함", found("또 바뀜", "시험 <b>까닭</b>"))):
        tab.answer(RUN_STATE, 200, state)
        tab.go(HISTORY, "다시 처음")
        ask(tab, "#wb-run-now")
        send(tab, "#wb-ask-go", name, 4600)
        tab.real_answer(RUN_STATE)
    tab.answer("**/run", 500, "안 됨")
    tab.go(HISTORY, "다시 처음")
    ask(tab, "#wb-run-now")
    send(tab, "#wb-ask-go", "시키지 못함")


def backfill(tab: Tab) -> None:
    """지난 주문 가져오기: 날짜를 비우고, 너무 길게 고르고, 끝났거나 멈췄다는 답을 받는다."""
    tab.go(HISTORY)
    for start, name in (("", "날짜가 빔"), ("2026-01-01", "너무 긺")):
        tab.visible("#wb-backfill-from").fill(start)
        ask(tab, "#wb-backfill-run")
        if tab.visible("#wb-ask-go").count():
            send(tab, "#wb-ask-go", name)
    summary = {"collected": 2, "skipped": 5, "pending_review": 1}
    for name, state in (("끝남", found("바뀜", running=False, last_summary=summary)),
                        ("멈춤", found("또 바뀜", "시험 까닭", running=False, done_through="2026-12-03")),
                        ("도는 중", found("바뀜", running=True, done_through="2026-12-02T00:00:00"))):
        tab.answer(BACKFILL_STATE, 200, state)
        tab.go(HISTORY, "다시 처음")
        tab.visible("#wb-backfill-from").fill("2026-12-01")
        ask(tab, "#wb-backfill-run")
        send(tab, "#wb-ask-go", name, 6800)
        tab.real_answer(BACKFILL_STATE)


def phone_history(tab: Tab) -> None:
    """휴대폰: 거르는 시트에서 하나를 고르고, 줄을 눌러 원본을 본다."""
    tab.go(HISTORY)
    tab.click("#wb-hsheet-open")
    tab.click("#wb-hsheet-close")
    for nth in (1, 3):
        tab.click("#wb-hsheet-open")
        tab.click(".wb-hsheet__opt", nth)
    tab.go(HISTORY, "다시 처음")
    tab.click(LINES)
    tab.click(CLOSE)
    tab.visible(FIND).first.fill("시험")
    tab.key("Enter", name="찾음", ms=1300, on=FIND)
    tab.click(".wb-find__clear", ms=1300)


def phone_manage(tab: Tab) -> None:
    """휴대폰: 수집 관리 시트에서 만료일을 적고 받아오기를 시킨다."""
    tab.go(HISTORY)
    for close in ("#wb-asheet-close", "#wb-asheet-dismiss"):
        tab.click("#wb-asheet-open")
        tab.click(close)
    tab.answer(RUN_STATE, 200, found("바뀜", last_summary="수집 3"))
    tab.go(HISTORY, "다시 처음")
    tab.click("#wb-asheet-open")
    if tab.visible("#wb-expiry-edit").count():
        tab.click("#wb-expiry-edit", name="바로 누름")
        move_clock(tab, 2)
        tab.click("#wb-expiry-edit", name="조금 뒤 누름")
        tab.visible("#wb-expiry-input").fill("2027-03-31")
        tab.snap("만료일을 적음", 1200)
    move_clock(tab, 4)
    tab.click("#wb-run-now")
    move_clock(tab, 8)
    send(tab, "#wb-ask-go", "받아오기를 시킴", 4600)


RUNS = [
    *(Run("admin", "pc", act) for act in (old_address, filters, find, details, expiry, collect, backfill)),
    *(Run("cs_manager", "pc", act) for act in (old_address, filters, collect)),
    *(Run("accounting", "pc", act) for act in (find, details)),
    Run("admin", "tablet", details),
    *(Run("admin", "phone", act) for act in (phone_history, phone_manage)),
    Run("cs_manager", "phone", phone_manage),
]
