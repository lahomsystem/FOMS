"""정산 화면의 실무 탭: 서버가 이상한 답을 주거나 늦게 줄 때. 묶음은 `settlement.py` 의 RUNS 가 부른다.

정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

import json
from typing import Any

from tools.qa.behave.settlement_moves import delay_answers
from tools.qa.behave.settlement_ops import (
    ALL, ANY_CHANNEL, CLEAR, CONFIRM, CSV, ISSUE, NAVER, OPS, PENDING, SUBMIT, bucket, part, write_issue,
)
from tools.qa.behave.tab import Tab

ROWS = "**/api/settlement/rows*"
SAVES = ("**/payment-confirm", "**/settlement/issue")
RETRY = part("retry")
#: 목록을 읽을 때나 저장할 때나 올 수 있는 답. (이름, 상태, 본문). 상태 0 은 끊김이다.
REFUSALS = (
    ("500", 500, '{"success":false,"error":"시험 오류"}'),
    ("message 칸", 400, '{"success":false,"message":"시험 메시지"}'),
    ("error 가 묶음", 400, '{"success":false,"error":{"message":"속 메시지"}}'),
    ("글 아님", 502, "<html>"),
    ("200 인데 글 아님", 200, "<html>"),
    ("끊김", 0, ""),
    ("막힘", 403, '{"success":false}'),
    ("200 인데 거절", 200, '{"success":false,"error":"거절"}'),
    ("로그인 풀림", 401, ""),
)
ODD_LISTS = (
    ("빈 답", 200, '{"success":true,"data":null}'),
    ("빈 자료", 200, '{"success":true,"data":{}}'),
    ("깨진 줄", 200, '{"success":true,"data":{"rows":[null],"total_count":1}}'),
)
AGES = (("LE7", "7일 이하"), ("D8_30", "8~30일"), ("D31_60", "31~60일"), ("D61_90", "61~90일"), ("D91_PLUS", "91일 이상"))


def made_row(number: int | str, naver: dict[str, Any] | None = None, **over: Any) -> dict[str, Any]:
    """지어낸 주문 한 줄. `over` 로 준 칸만 바꾼다."""
    return {"order_id": number, "customer_name": f"시험손님{number}", "channel": "NAVER", "channel_label": "네이버", "completion_date": "2026-03-05",
            "shipping_price": 1234000, "deposit": 100000, "deposit_confirmed": True, "balance": 1134000, "overpaid": 0, "paid": False,
            "receivable": True, "elapsed_days": 3, "aging": "LE7", "aging_label": "7일 이하", "cash_receipt_state": "issued",
            "settlement_issued": False, "naver_settlement": naver, **over}


EMPTY_FIELDS = dict.fromkeys(("customer_name", "channel", "channel_label", "completion_date", "shipping_price", "deposit", "balance", "overpaid",
                              "elapsed_days", "aging", "aging_label", "cash_receipt_state"))
#: 빈 칸 · 음수 · 큰 수 · 처음 보는 값이 든 줄.
ODD_ROWS = [
    made_row(1, {"status": "SETTLED", "settle_complete_date": "2026-12-01", "pay_settle_amount": 1234000}),
    made_row(2, {"status": "PENDING", "settle_expect_date": "2026-12-22", "pay_settle_amount": 5}, **EMPTY_FIELDS, deposit_confirmed=False),
    made_row(3, {"status": "UNMATCHED"}, customer_name='시험,"손님"\n다', channel="X", channel_label="X", completion_date="2026-3-5", balance=0,
             overpaid=70000, elapsed_days=0, cash_receipt_state="requested", settlement_issued=True),
    made_row(4, {"status": "OTHER", "pay_settle_amount": 1}, paid=True, settlement_issued=True),
    made_row(5, {"status": "SETTLED", "pay_settle_amount": 0}, elapsed_days=8, aging="D8_30", shipping_price=None),
    made_row(6, {"status": "PENDING", "settle_expect_date": "곧"}, elapsed_days=31, aging="D31_60", channel_label=None),
    made_row(7, elapsed_days=60, aging="D31_60", aging_label=None),
    made_row(8, elapsed_days=61, aging="D61_90"),
    made_row(9, elapsed_days=12345, aging="D91_PLUS", balance=-1, receivable=False),
    made_row(10, elapsed_days=200, aging="D91_PLUS", channel="", channel_label=""),
    made_row("가-11", elapsed_days=-3),
]
ODD_PAGE = {
    "filters": {"period": "all", "settlement": "all", "channel": "all", "aging": None}, "page": 5, "per_page": 60, "total_count": 1234,
    "total_pages": 10, "as_of": "2026-12-16", "rows": ODD_ROWS,
    "totals": {"receivable_count": 1200, "balance": 123456789, "overpaid": 70000, "unknown_completion_count": 4},
    "aging_summary": [{"code": code, "label": label, "count": n, "amount": n * 98765} for n, (code, label) in enumerate(AGES)],
    "aging_options": [{"code": code, "label": label} for code, label in AGES]}
MADE_PAGES = {
    "온갖 줄": ODD_PAGE,
    "줄 없음": {**ODD_PAGE, "rows": [], "total_count": 0, "total_pages": 0, "page": 1, "totals": {}, "aging_summary": ODD_PAGE["aging_options"]},
    "거른 채": {**ODD_PAGE, "filters": {"period": "x", "settlement": "pending", "channel": "NAVER", "aging": "ZZ"}, "page": 1, "total_pages": 2,
              "totals": {"receivable_count": 0, "balance": 0, "overpaid": 0}, "as_of": None},
}


def ops_refused_lists(tab: Tab) -> None:
    """목록을 못 받은 채로 받기를 눌러 보고, 다시 시도한다."""
    for name, status, body in (*REFUSALS, *ODD_LISTS):
        tab.new_page(OPS, lambda opened: opened.answer(ROWS, status, body))
        tab.snap(f"답 {name}", 0)
        tab.download(CSV, f"받기 {name}")
        tab.real_answer(ROWS)
        if tab.visible(RETRY).count():
            tab.click(RETRY, name=f"다시 시도 {name}")


def ops_refused_after_good(tab: Tab) -> None:
    """목록을 잘 보다가 끊긴다."""
    tab.go(OPS)
    tab.answer(ROWS, 500, REFUSALS[0][2])
    tab.click(PENDING, name="보다가 실패")
    tab.download(CSV, "실패한 뒤 받기")
    tab.click(PENDING, name="실패한 뒤 같은 단추")
    tab.real_answer(ROWS)
    tab.click(RETRY)


def ops_refused_saves(tab: Tab) -> None:
    for name, status, body in REFUSALS:
        tab.new_page(OPS)
        for address in SAVES:
            tab.answer(address, status, body)
        tab.click(CONFIRM, name=f"입금 확인 {name}")
        tab.press(ISSUE)
        write_issue(tab, "1000", "가")
        tab.click(SUBMIT, name=f"청구 {name}")
        tab.click(PENDING, name=f"안내가 지워짐 {name}")


def ops_made_lists(tab: Tab) -> None:
    """지어낸 목록을 보여 주고 이 목록의 단추를 모두 누른다."""
    for name, page in MADE_PAGES.items():
        body = json.dumps({"success": True, "data": page}, ensure_ascii=False)
        tab.new_page(OPS, lambda opened: opened.answer(ROWS, 200, body))
        tab.snap(name, 0)
        tab.download(CSV, f"받기 {name}")
        for address in SAVES:
            tab.answer(address, 200, '{"success":true,"data":{}}')
        for target in (CONFIRM, ISSUE, "tr:nth-child(2) [data-settlement-ops-issue]", '[data-settlement-ops-page="6"]',
                       '[data-settlement-ops-page="1"]', bucket("D8_30"), CLEAR):
            if tab.visible(target).count():
                tab.click(target)


def ops_late_lists(tab: Tab) -> None:
    """먼저 물은 답이 나중에 오거나, 나중에 끊긴다."""
    tab.go(OPS)
    delay_answers(tab, "settlement/rows", 1500)
    tab.click(PENDING, name="기다리는 중", ms=100)
    tab.click(NAVER, name="먼저 물은 답이 늦게 옴", ms=2500)
    tab.page.evaluate("""() => {
      const ask = window.fetch; let late = true;
      window.fetch = async (...asked) => {
        if (!late || !String(asked[0]).includes('settlement/rows')) return ask(...asked);
        late = false;
        await new Promise(done => setTimeout(done, 1500));
        throw new TypeError('늦게 끊김');
      };
    }""")
    tab.click(ANY_CHANNEL, name="기다리는 중", ms=100)
    tab.click(ALL, name="먼저 물은 것이 늦게 끊김", ms=2500)


SCENES = (ops_refused_lists, ops_refused_after_good, ops_refused_saves, ops_made_lists, ops_late_lists)
