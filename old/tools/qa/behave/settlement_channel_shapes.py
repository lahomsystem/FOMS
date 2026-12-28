"""정산 화면의 네이버 정산 탭: 자료의 모양이 이상할 때. 빈 칸 · 음수 · 큰 수 · 처음 보는 값을 진짜 답에 끼워 넣는다.

모양마다 네 장부를 모두 열고, 풍선말을 짚고, 보류 칸을 편다. 묶음은 `settlement.py` 의 RUNS 가 부른다. 정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from typing import Any, Callable

from tools.qa.behave.settlement_channel import CHANNEL, HOLDBACK, ledger, note_tooltips
from tools.qa.behave.settlement_channel_answers import BOARD
from tools.qa.behave.tab import Tab

Data = dict[str, Any]
Change = Callable[[Data], Any]
#: 앞 기간과 견주는 네 금액.
COMPARED = ("settled_amount", "expected_amount", "commission_total", "holdback_amount")


def put(*path: str, **values: Any) -> Change:
    """`path` 를 따라 들어간 묶음에서 이 칸들만 바꾼다."""
    def change(data: Data) -> None:
        for name in path:
            data = data[name]
        data.update(values)
    return change


def each(*path: str, every: int = 1, make: Callable[[int, Data], Data]) -> Change:
    """`path` 를 따라 들어간 목록에서 `every` 줄마다 하나씩, 몇째인지와 그 줄로 바꿀 칸을 만든다."""
    def change(data: Any) -> None:
        for name in path:
            data = data[name]
        for n, row in enumerate(data[::every]):
            row.update(make(n, row))
    return change


def both(*changes: Change) -> Change:
    return lambda data: [change(data) for change in changes]


def pages(page: int, count: int) -> Change:
    return put("ledger", "pagination", page=page, pages=count, total=count * 60)


def before(share: float) -> Change:
    """앞 기간의 금액을 이번 기간의 `share` 만큼으로."""
    return lambda data: data["kpi"].update(prev={name: (data["kpi"].get(name) or 0) * share for name in COMPARED})


SYNC = {
    "받은 적 없음": put("sync", never=True),
    "받은 적 없고 자료도 없음": both(put("sync", never=True), put(daily=[], waterfall=[], deposit_channels=[], exceptions=[]),
                         put("ledger", rows=[], groups=[])),
    "실패하고 성공한 적 없음": put("sync", never=False, failed=True, last_ok_at=None, last_error=None, last_run_at=None),
    "실패하고 오래됨": put("sync", failed=True, stale=True, last_ok_at="2026-12-14T20:30:00+00:00", stale_after_hours=26, last_error="오류 <글>"),
    "실패했지만 새것": put("sync", failed=True, stale=False, last_ok_at="2026-12-16 04:59:30"),
    "오래됨": put("sync", failed=False, stale=True, stale_after_hours=None, last_ok_at="2026-12-01T15:05:00+09:00"),
    "상태 없음": put("sync", failed=False, stale=False, status=None, last_ok_at="2026-12-16T15:05:00Z"),
    "시각이 이상함": put("sync", failed=False, stale=False, last_ok_at="x", last_run_at=None),
    "받은 구간 모름": put("sync", failed=False, coverage_from=None, coverage_to=None, rolling_days=None, final_before=None, vat_available_to=None),
    "받은 구간보다 앞": put("sync", never=False, coverage_from="2026-12-20", coverage_to=None),
    "받은 구간보다 하루 앞": put("sync", never=False, coverage_from="2026-12-02"),
}
CHARTS = {
    "날짜 없음": put(daily=[], daily_prev=[]),
    "모두 0": each("daily", make=lambda n, row: {"normal": 0, "quick": 0, "deduction_restore": 0}),
    "음수": each("daily", make=lambda n, row: {
        "normal": -100000 * (n % 3), "quick": 250000 if n % 2 else -5000, "settle_amount": -1000 * n, "completed": False,
        "settled_amount": 5000 if n % 4 else 0, "expected_amount": -3000}),
    "앞 기간이 큼": each("daily_prev", every=3, make=lambda n, row: {"settle_amount": 90000000}),
    "앞 기간 없음": put(daily_prev=[]),
    "하루뿐": lambda data: data.update(daily=data["daily"][:1], daily_prev=data["daily_prev"][:1]),
    "구성 없음": put(waterfall=[]),
    "구성이 음수": each("waterfall", make=lambda n, row: {"amount": -row["amount"]}),
    "구성이 0": each("waterfall", make=lambda n, row: {"amount": 0}),
    "입금 통장 여럿": put(deposit_channels=[
        {"method": "charge_amt", "method_label": "", "amount": -5000, "count": 1}, {"method": None, "amount": None, "count": 0},
        {"method": "ACCOUNT", "bank_type": "KB", "account_no_masked": "***1", "depositor_name": "시험", "amount": 12345678, "count": 1200}]),
    "합이 맞음": put(reconcile={"daily_total": 100, "case_total": 100, "diff": 0}),
    "차이를 모름": put(reconcile={"daily_total": 100, "case_total": 0, "diff": None}),
    "견줄 것 없음": put(reconcile={"daily_total": 0, "case_total": 0, "diff": 0}),
}
FEES = {
    "수수료 없음": put(commission={"by_type": [], "total": 0, "max_interlock": {"amount": None, "cap": None}}),
    "수수료 여덟 가지": put(commission={
        "by_type": [{"type": f"T{n}", "label": None if n % 2 else f"종류{n}", "amount": -1000 * (8 - n), "share": [0.5, None, 0.2, -0.1][n % 4]} for n in range(8)],
        "total": -36000, "max_interlock": {"amount": 30, "cap": 90}}),
    "수수료 한도 넘음": put("commission", max_interlock={"amount": 200, "cap": 90}),
    "부가세 없음": put(vat={"available_to": None, "rows": []}),
    "부가세가 음수": put(vat={"available_to": "2026-11-30", "final": True, "rows": [{"date": "2026-11-01", "total_sales": -5, "other": None}],
                         "total": {"total_sales": -5}}),
}
LEDGERS = {
    "줄 없음": put("ledger", rows=[], groups=[], totals=None),
    "줄은 없고 묶음만": put("ledger", rows=[]),
    "스무 쪽의 열째": pages(10, 20),
    "스무 쪽의 끝": pages(20, 20),
    "두 쪽": pages(1, 2),
    "아홉 쪽의 넷째": pages(4, 9),
    "축을 되돌림": put("ledger", "axis", supported=False, excluded=1234, shifted_out=5, basis="complete", label="정산 완료일 기준"),
    "축에서 빠진 줄": put("ledger", "axis", excluded=2, basis="expect"),
    "원본이 이상함": each("ledger", "rows", make=lambda n, row: {
        "raw": None if n % 2 else {"b": None, "a": {"x": [1, 2]}, "c": 0, "가": False},
        "match_status": ["UNMATCHED", None, "matched", "NA"][n % 4], "product_name": "" if n % 3 else "<b>표</b>"}),
}
ODD_KINDS = (("SYNC_FAILED", "동기화 실패"), ("UNMATCHED", None), ("COUNT_MISMATCH", "a"), ("AMOUNT_DIFF", "b"), ("UNLINKED", "c"),
             ("negative", "d"), ("RETRO", "e"), ("HOLD", "f"), (None, None))
MANY_EXCEPTIONS = put(exceptions=[
    {"kind": kind, "label": label, "date": "2026-12-01" if n % 2 else None, "amount": [-5, None, 1000][n % 3], "age_days": [0, None, 91][n % 3],
     "action_url": ["/a", "//x.y", "https://x", None, "/"][n % 5]} for n, (kind, label) in enumerate(ODD_KINDS)])
NUMBERS = {
    "예외 없음": put(exceptions=[]),
    "예외 아홉 가지": MANY_EXCEPTIONS,
    "예외 합계 없음": both(MANY_EXCEPTIONS, lambda data: data.pop("exception_totals", None), put("kpi", unmatched_count=0)),
    "예외가 묵은 정도 모름": both(MANY_EXCEPTIONS, put("kpi", unmatched_aging=None, unmatched_count=3)),
    "숫자를 모름": lambda data: data["kpi"].update({name: None for name in data["kpi"] if name != "prev"}),
    "앞 기간이 0": put("kpi", prev={"settled_amount": 0, "expected_amount": -5, "commission_total": 0, "holdback_amount": None}),
    "앞 기간과 같음": before(1),
    "앞 기간의 두 배": before(0.5),
    "보류 없음": put("holdback", rows=[], count=0, balance=None),
    "앞 기간의 이름 없음": put("range", prev={}),
}


def show(tab: Tab, shapes: dict[str, Change]) -> None:
    for name, change in shapes.items():
        def edited(answer: Data) -> Data:
            if answer.get("data"):
                change(answer["data"])
            return answer

        tab.new_page(CHANNEL, lambda opened: opened.edit_answer(BOARD, edited))
        tab.snap(f"{name} case", 300)
        for book in ("commission", "vat", "exceptions"):
            tab.click(ledger(book), name=f"{name} {book}")
        note_tooltips(tab)
        tab.click(HOLDBACK, name=f"{name} 보류 칸")


def shapes_sync(tab: Tab) -> None:
    show(tab, SYNC)


def shapes_charts(tab: Tab) -> None:
    show(tab, CHARTS)


def shapes_fees(tab: Tab) -> None:
    show(tab, FEES)


def shapes_ledgers(tab: Tab) -> None:
    show(tab, LEDGERS)


def shapes_numbers(tab: Tab) -> None:
    show(tab, NUMBERS)


SCENES = (shapes_sync, shapes_charts, shapes_fees, shapes_ledgers, shapes_numbers)
