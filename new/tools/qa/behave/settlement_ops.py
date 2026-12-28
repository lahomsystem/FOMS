"""정산 화면의 실무 탭: 거르기 · 쪽 넘기기 · 기간 · 자판 · 받기 · 청구 · 입금 확인. 묶음은 `settlement.py` 의 RUNS 가 부른다.

정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.settlement_moves import AWAY, PAGE, delay_answers, follow, leave, let_shell_swap, preset, tab_button, type_dates
from tools.qa.behave.tab import Tab

OPS = f"{PAGE}?tab=ops"
SECOND_PAGE = '[data-settlement-ops-page="2"]'


def part(name: str) -> str:
    return f"[data-settlement-ops-{name}]"


def chip(group: str, value: str) -> str:
    return f'[data-settlement-ops-filter="{group}"] [data-settlement-ops-value="{value}"]'


def bucket(code: str) -> str:
    """미수금이 며칠 묵었는지로 나눈 칸."""
    return f'[data-settlement-ops-bucket="{code}"]'


ALL, PENDING, ISSUED = (chip("settlement", value) for value in ("all", "pending", "issued"))
ANY_CHANNEL, NAVER, PLAIN = (chip("channel", value) for value in ("all", "NAVER", "일반"))
CSV, ISSUE, SUBMIT, CANCEL, CONFIRM, CLEAR = map(part, ("csv", "issue", "issue-submit", "issue-cancel", "confirm", "bucket-clear"))
DEPARTMENT, AMOUNT, REASON = (part(f"issue-{name}") for name in ("department", "amount", "reason"))


def ops_open_ways(tab: Tab) -> None:
    """요약에서 넘어오기와 주소로 바로 열기."""
    tab.go(PAGE)
    for name in ("ops", "summary", "ops", "analytics", "ops"):
        tab.click(tab_button(name))
    tab.go(OPS, "주소로 바로")
    tab.reload()


def ops_filters(tab: Tab) -> None:
    tab.go(OPS)
    for target in (PENDING, PENDING, ISSUED, NAVER, ALL, PLAIN, ANY_CHANNEL,
                   *map(bucket, ("LE7", "LE7", "D8_30", "D31_60", "D61_90", "D91_PLUS")), CLEAR, bucket("D91_PLUS"), PENDING, ALL,
                   SECOND_PAGE, '[aria-current="page"]', *['[aria-label="다음 페이지"]'] * 2, '[aria-label="이전 페이지"]'):
        tab.click(target)
    tab.download(CSV, "지금 쪽 받기")
    tab.click(NAVER)
    tab.download(CSV, "네이버만 받기")
    for target in (ANY_CHANNEL, SECOND_PAGE, bucket("D31_60")):
        tab.click(target)


def ops_periods(tab: Tab) -> None:
    """실무 탭을 보면서, 다른 탭에 있으면서, 처음 열기 전에 기간을 바꾼다."""
    tab.go(OPS)
    for target in (*map(preset, ("this_year", "last_month", "last_3_months", "this_month", "this_year")),
                   SECOND_PAGE, preset("last_3_months"), bucket("D31_60"), preset("this_year")):
        tab.click(target)
    for first, last in (("2026-10-01", "2026-10-31"), ("2026-10-31", "2026-10-01"), ("", "2026-12-31"), ("2001-01-01", "2001-01-02")):
        type_dates(tab, first, last)
    tab.download(CSV, "빈 목록 받기")
    for target in (tab_button("summary"), preset("this_year"), tab_button("ops")):
        tab.click(target)
    tab.go(PAGE)
    tab.click(preset("last_month"))
    tab.click(tab_button("ops"))


def ops_keys(tab: Tab) -> None:
    tab.go(OPS)
    tab.page.locator(ALL).focus()
    for n in range(14):
        tab.key("Tab", f"Tab {n}", ms=50)
    for target, key in ((PENDING, "Enter"), (NAVER, "Space"), (ANY_CHANNEL, "Enter"), (ALL, "Space"), (bucket("D8_30"), "Enter"),
                        (CLEAR, "Space"), (ISSUE, "Enter"), (CANCEL, "Enter")):
        tab.key(key, on=target)


def write_issue(tab: Tab, amount: str, reason: str, department: int = 1) -> None:
    """청구 양식의 세 칸을 채운다."""
    tab.page.locator(DEPARTMENT).select_option(index=department)
    tab.page.locator(AMOUNT).fill(amount)
    tab.page.locator(REASON).fill(reason)


def ops_issue_mistakes(tab: Tab) -> None:
    """칸을 빠뜨리거나 이상한 금액을 넣고 등록한다. 서버로 나가면 안 된다."""
    tab.go(OPS)
    tab.click(ISSUE, name="양식 열기")
    tab.click(SUBMIT, name="빈 채 등록")
    for amount, reason in (("", ""), ("0", ""), ("1500.7", ""), ("1500.7", "   ")):
        write_issue(tab, amount, reason)
        tab.click(SUBMIT, name=f"금액 {amount!r} · 사유 {reason!r}")
    tab.click(CANCEL)
    tab.click(ISSUE, name="다시 열기")
    tab.click('tr:nth-child(3) [data-settlement-ops-issue]', name="다른 줄로 열기")
    tab.click(PENDING, name="연 채 거르기")


def ops_issue(tab: Tab) -> None:
    """청구를 등록한다. 보내는 중에 Enter 와 입금 확인을 또 눌러 두 번 나가지 않는지 본다."""
    tab.go(OPS)
    tab.click(ISSUE, name="양식 열기")
    write_issue(tab, "15000", "  시험 청구  ")
    delay_answers(tab, "/issue", 2000, 2000)
    tab.click(SUBMIT, name="보내는 중", ms=200)
    tab.key("Enter", "보내는 중 Enter", ms=100, on=REASON)
    tab.click(CONFIRM, name="보내는 중 입금 확인", ms=100)
    tab.snap("등록 끝", 3000)
    tab.click(ISSUE, name="다음 건 열기")
    write_issue(tab, "-5", "음수", department=2)
    tab.key("Enter", "음수 Enter", ms=3000, on=REASON)


def ops_confirm(tab: Tab) -> None:
    """입금을 확인한다. 답이 늦는 사이에 한 번 더 누른다."""
    tab.go(OPS)
    tab.click(CONFIRM, name="입금 확인")
    tab.click(PENDING, name="확인한 뒤 거르기")
    delay_answers(tab, "payment-confirm", 1500, 1500)
    tab.click(CONFIRM, name="보내는 중", ms=100)
    tab.click(CONFIRM, name="보내는 중에 또 누름", ms=2500)


def handle(tab: Tab) -> None:
    for target in (tab_button("ops"), PENDING, ISSUE, preset("last_month")):
        tab.click(target)


def round_trips(tab: Tab) -> None:
    for n in range(3):
        follow(tab, PAGE)
        tab.snap(f"들어옴 {n}", 0)
        handle(tab)
        leave(tab)
    tab.page.go_back()
    tab.snap("뒤로", 3500)
    tab.click(ISSUED)


def ops_trips_by_shell(tab: Tab) -> None:
    tab.new_page(AWAY)
    let_shell_swap(tab)
    round_trips(tab)


def ops_trips_by_link(tab: Tab) -> None:
    tab.new_page(AWAY)
    round_trips(tab)


SCENES = (
    ops_open_ways, ops_filters, ops_periods, ops_keys, ops_issue_mistakes, ops_issue, ops_confirm, ops_trips_by_shell, ops_trips_by_link)
