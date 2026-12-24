"""정산 화면의 제품별 탭: 서버가 이상한 답을 주거나 늦게 줄 때. 묶음은 `settlement.py` 의 RUNS 가 부른다.

정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from typing import Any

from tools.qa.behave.settlement_moves import PAGE, delay_answers, preset
from tools.qa.behave.settlement_products import FAMILY, OPEN, PRODUCTS, ROOT, SCALE, SUMMARY, note_tooltips, open_year, sorter
from tools.qa.behave.tab import Tab

SALES = "**/api/settlement/products*"
RETRY = f"{ROOT} [data-products-retry]"
#: (이름, 상태, 본문). 상태 0 은 끊김이다.
ODD_ANSWERS = (
    ("500", 500, '{"success":false,"error":"시험 오류"}'),
    ("500 인데 까닭 없음", 500, '{"success":false}'),
    ("글 아님", 502, "<html>"),
    ("200 인데 글 아님", 200, "<html>"),
    ("끊김", 0, ""),
    ("막힘", 403, '{"success":false}'),
    ("빈 답", 200, '{"success":true,"data":null}'),
    ("200 인데 거절", 200, '{"success":false,"data":{}}'),
    ("빈 자료", 200, '{"success":true,"data":{}}'),
    ("깨진 자료", 200, '{"success":true,"data":{"families":5}}'),
    ("칸이 빠진 자료", 200, '{"success":true,"data":{"families":[null,{"code":"A"}],"period":{"A":{}},"unmapped_top":[null],"trend":{"months":["2026-12"]}}}'),
)
#: 이름에 태그 · 따옴표 · 이미 바뀐 글자가 섞인 글.
NASTY = "<img src=x onerror=alert(1)>\"'&amp;'"
NASTY_CODE, NASTY_SERIES = 'Q"<[1]', 'Z"<new'


def _cell(amount: int) -> dict[str, int]:
    return {"expected": amount, "actual": amount // 2, "expected_items": 3, "actual_items": 1}


def with_nasty_names(answer: dict[str, Any]) -> dict[str, Any]:
    """이름마다 `NASTY` 를 붙이고, 시리즈가 많고 금액이 큰 제품군 하나를 지어내 더한다."""
    data = answer["data"]
    for family in data["families"]:
        family["label"] += NASTY
    for n, one in enumerate(data["series"]):
        one["label"] += f'<{n}>"'
    codes = [one["code"] for one in data["series"]][:8]
    data["families"].append({"code": NASTY_CODE, "label": NASTY})
    data["period"][NASTY_CODE] = {
        "expected": 987654321, "actual": 123456789, "expected_items": 12, "actual_items": 5, "expected_orders": 7, "actual_orders": 3,
        "expected_raw": 999999999, "actual_raw": 0, "general": {"expected": 500000000, "actual": 60000000},
        "lahom": {"expected": 400000000, "actual": 60000000}, "naver": {"expected": 87654321, "actual": 3456789},
        "series": {**{code: _cell((n + 1) * 9000000) for n, code in enumerate(codes)}, NASTY_SERIES: _cell(120000000), "BASIC": _cell(55000000)}}
    data["top_names"] = {code: [[f"{NASTY}{n}", 9 - n] for n in range(3)] for code in data["period"]}
    data["unmapped_top"] = [[NASTY, 5, 1234567], ['시험품목 "따옴표"', 1, 0], [None, None, None], ["<script>x</script>", 2, 99]]
    data["coverage"] = {"items_total": 1234, "items_other": 56, "revenue_other_share": 0.0789}
    data["allocation_check"] = {"orders": 4321, "sum_shipping": 1234567, "sum_raw_items": 7654321}
    return answer


def products_odd_answers(tab: Tab) -> None:
    for name, status, body in ODD_ANSWERS:
        tab.new_page(PRODUCTS, lambda opened: opened.answer(SALES, status, body))
        tab.snap(f"답 {name}", 0)
        tab.real_answer(SALES)
        if tab.visible(RETRY).count():
            tab.click(RETRY, name=f"다시 시도 {name}")


def products_late_failure(tab: Tab) -> None:
    """잘 보다가 실패하고, 실패한 채 탭을 오가고, 다시 시도한다. 끝에는 먼저 물은 답이 나중에 온다."""
    tab.go(PRODUCTS)
    tab.answer(SALES, 500, '{"success":false,"error":"두 번째 오류"}')
    tab.click(preset("this_year"), name="보다가 실패")
    tab.click(SUMMARY)
    tab.click(OPEN, name="실패한 채 돌아옴")
    tab.click(RETRY, name="또 실패")
    tab.real_answer(SALES)
    tab.click(RETRY, name="풀린 뒤")
    tab.go(PAGE)
    tab.click(OPEN)
    delay_answers(tab, "settlement/products", 1800)
    tab.click(preset("last_month"), name="받는 중", ms=100)
    tab.click(preset("this_year"), name="먼저 물은 답이 늦게 옴", ms=2800)


def products_nasty_names(tab: Tab) -> None:
    open_year(tab, lambda opened: opened.edit_answer(SALES, with_nasty_names))
    tab.snap("올해", 0)
    note_tooltips(tab)
    tab.click_each(FAMILY, 12, ms=200)
    for name, value in (("sort", "actual"), ("sort", "orders"), ("ch", "expected"), ("se", "expected"), ("tr", "expected"), ("tr", "actual")):
        tab.click(sorter(name, value), ms=200)
        note_tooltips(tab)
    tab.click(SCALE)


SCENES = (products_odd_answers, products_late_failure, products_nasty_names)
