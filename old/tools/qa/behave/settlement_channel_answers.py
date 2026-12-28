"""정산 화면의 네이버 정산 탭: 요약 탭의 알림 띠, 서버의 거절, 늦은 답. 묶음은 `settlement.py` 의 RUNS 가 부른다.

자료의 모양이 이상한 답은 `settlement_channel_shapes.py`, 동기화를 지켜보는 일은 `settlement_channel_sync.py` 에 있다.
정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import re
from typing import Any

from tools.qa.behave.settlement_channel import BASIS, CHANNEL, LAST_MONTH, MENU, OPEN, SYNC, UNIT, ledger
from tools.qa.behave.settlement_moves import PAGE, delay_answers
from tools.qa.behave.tab import Tab

STRIP = re.compile(r"/api/settlement/channel\?.*view=strip")
BOARD = re.compile(r"/api/settlement/channel\?(?!.*view=strip)")
OPEN_FROM_STRIP = ".s-ch-strip-open"
#: 서버의 진짜 답에서 바꿀 것. {묶음: {칸: 값}} 이고 묶음이 빈 글이면 맨 바깥 칸이다.
ODD_STRIPS: dict[str, dict[str, dict[str, Any]]] = {
    "그대로": {},
    "오래됨": {"sync": {"stale": True, "never": False, "last_ok_at": "2026-12-10T01:00:00+00:00"}},
    "받은 적 없음": {"sync": {"never": True}},
    "음수와 빈 칸": {"sync": {"stale": False}, "strip": {"settled_amount": -1234567, "expected_amount": None, "exception_count": 1234}},
    "다른 채널": {"": {"channel": "X몰", "basis_label": ""}},
    "큰 금액": {"strip": {"settled_amount": 1234567890, "expected_amount": -987654321}},
}
#: (이름, 상태, 본문). 상태 0 은 끊김이다.
REFUSED_STRIPS = (
    ("500", 500, '{"success":false,"error":"x"}'),
    ("글 아님", 200, "<html>"),
    ("끊김", 0, ""),
    ("띠 자료 없음", 200, '{"success":true,"data":{"sync":{}}}'),
)
REFUSALS = (
    ("500", 500, '{"success":false,"error":"시험 오류"}'),
    ("message 칸", 400, '{"success":false,"message":"다른 글"}'),
    ("500 인데 까닭 없음", 500, '{"success":false}'),
    ("글 아님", 502, "<html>"),
    ("200 인데 글 아님", 200, "<html>"),
    ("막힘", 403, '{"success":false,"error":"x"}'),
    ("로그인 풀림", 401, "{}"),
    ("끊김", 0, ""),
    ("빈 답", 200, '{"success":true,"data":null}'),
    ("success 칸 없음", 200, '{"data":{}}'),
)


def with_changes(answer: dict[str, Any], changes: dict[str, dict[str, Any]]) -> dict[str, Any]:
    for group, values in changes.items():
        (answer["data"][group] if group else answer["data"]).update(values)
    return answer


def channel_strip(tab: Tab) -> None:
    """요약 탭의 네이버 띠. 띠를 누르면 네이버 정산 탭이 열린다."""
    for name, changes in ODD_STRIPS.items():
        tab.new_page(PAGE, lambda opened: opened.edit_answer(STRIP, lambda answer: with_changes(answer, changes)))
        tab.snap(f"띠 {name}", 0)
        if name in ("그대로", "음수와 빈 칸"):
            tab.click(OPEN_FROM_STRIP)
    for name, status, body in REFUSED_STRIPS:
        tab.new_page(PAGE, lambda opened: opened.answer(STRIP, status, body))
        tab.snap(f"띠 {name}", 0)


def channel_refusals(tab: Tab) -> None:
    """처음부터 거절될 때와 잘 보다가 거절될 때. 풀린 뒤에는 단위나 기간을 바꾸면 다시 나온다."""
    for name, status, body in REFUSALS:
        tab.new_page(CHANNEL, lambda opened: opened.answer(BOARD, status, body))
        tab.snap(f"답 {name}", 0)
        tab.real_answer(BOARD)
        tab.pick(UNIT, "week", f"풀린 뒤 단위 {name}")
        tab.answer(BOARD, status, body)
        tab.pick(UNIT, "month", f"보다가 {name}")
        if tab.visible(ledger("commission")).count():
            tab.press(ledger("commission"))
        tab.real_answer(BOARD)
        tab.click(LAST_MONTH, name=f"풀린 뒤 기간 {name}")


def channel_late_answers(tab: Tab) -> None:
    """먼저 물은 답이 나중에 온다. 장부를 바꾸다 되돌아오기도 한다."""
    tab.go(CHANNEL)
    delay_answers(tab, "settlement/channel?", 1800)
    tab.pick(UNIT, "week", "받는 중", 30)
    tab.pick(UNIT, "month", "먼저 물은 답이 늦게 옴", 2500)
    delay_answers(tab, "settlement/channel?", 1200)
    tab.click(ledger("commission"), name="수수료 받는 중", ms=30)
    tab.click(ledger("case"), name="받기 전에 건별로", ms=50)
    tab.snap("수수료 답이 온 뒤", 1800)
    tab.click(ledger("commission"), name="다시 수수료")


def open_slowly(tab: Tab) -> None:
    """요약에서 네이버 탭을 여는데 답이 늦게 온다."""
    tab.new_page(PAGE)
    delay_answers(tab, "settlement/channel?", 1500)
    tab.click(OPEN, name="답이 오기 전", ms=100)


def channel_before_first_answer(tab: Tab) -> None:
    """첫 답이 오기 전에 이것저것 누른다."""
    open_slowly(tab)
    tab.click(MENU, name="답이 오기 전 차림표", ms=100)
    tab.page.keyboard.press("Escape")
    tab.pick(BASIS, "pay", "답이 오기 전 축", 50)
    tab.snap("답이 온 뒤", 2200)
    open_slowly(tab)
    tab.click(SYNC, name="답이 오기 전 동기화", ms=100)
    tab.snap("답이 온 뒤", 1800)
    open_slowly(tab)
    tab.press(ledger("exceptions"), ms=100)
    tab.forget()  # 이때 옛 화면에서만 스크립트 오류가 난다. 그 뒤의 화면이 같은지만 본다
    tab.snap("답이 오기 전 예외", 0)
    tab.snap("답이 온 뒤", 1800)


SCENES = (channel_strip, channel_refusals, channel_late_answers, channel_before_first_answer)
