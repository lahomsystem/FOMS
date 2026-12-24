"""정산 화면의 탭마다 함께 쓰는 동작: 탭과 기간 단추, 다른 화면에 갔다 오기, 답 늦추기.

정산 구역의 옛 코드를 지울 때 함께 지운다.
"""
from __future__ import annotations

from tools.qa.behave.tab import Tab

PAGE, AWAY = "/erp/settlement", "/erp/completion"
FOLLOW = """path => {
  const link = document.createElement('a');
  link.href = path; document.body.append(link); link.click(); link.remove();
}"""
WATCH = """hosts => {
  window.__draws = {};
  for (const one of hosts) for (const host of document.querySelectorAll(one))
    new MutationObserver(() => { window.__draws[one] = (window.__draws[one] || 0) + 1; }).observe(host, {childList: true});
}"""
DELAY = """([part, waits]) => {
  const ask = window.fetch;
  window.fetch = async (...asked) => {
    const answer = await ask(...asked);
    if (String(asked[0]).includes(part) && waits.length) await new Promise(done => setTimeout(done, waits.shift()));
    return answer;
  };
}"""


def tab_button(name: str) -> str:
    return f'[data-settlement-tab="{name}"]'


def preset(name: str) -> str:
    return f'[data-settlement-preset="{name}"]'


def type_dates(tab: Tab, first: str, last: str) -> None:
    """기간의 두 칸에 날짜를 넣고 칸을 벗어난다."""
    tab.page.locator("[data-settlement-date-from]").fill(first)
    tab.page.locator("[data-settlement-date-to]").fill(last)
    tab.key("Tab", f"날짜 {first}~{last}")


def delay_answers(tab: Tab, part: str, *waits: int) -> None:
    """주소에 `part` 가 든 요청의 답을 차례로 그만큼(밀리초) 늦춘다. 정해 둔 수가 다하면 늦추지 않는다."""
    tab.page.evaluate(DELAY, [part, list(waits)])


def count_draws(tab: Tab, *hosts: str) -> None:
    """이 자리들을 다시 그릴 때마다 센다. 한 번이면 될 일을 두 번 그리는지 본다."""
    tab.page.evaluate(WATCH, list(hosts))


def note_draws(tab: Tab) -> None:
    tab.note("다시 그린 수", tab.page.evaluate("Object.entries(window.__draws).sort()"))


def let_shell_swap(tab: Tab) -> None:
    """셸이 정산 화면도 본문만 갈아 끼우게 한다. 지금은 셸의 목록에 정산이 없어 통째로 읽지만, 들어가더라도 같아야 한다."""
    tab.page.evaluate("path => { window.FOMS_ERP_SHELL.FRAGMENT_READY_PATHS.push(path); }", PAGE)


def follow(tab: Tab, path: str, ms: int = 3500) -> None:
    """화면 안의 링크를 누른 것처럼 옮겨 간다."""
    tab.page.evaluate(FOLLOW, path)
    tab.page.wait_for_timeout(ms)


def leave(tab: Tab) -> None:
    """다른 화면으로 옮겨 가고, 그 화면이 보낸 것은 버린다."""
    follow(tab, AWAY)
    tab.forget()


def mark_document(tab: Tab) -> None:
    """이 문서에 표시를 남긴다. 화면을 통째로 다시 읽으면 사라진다."""
    tab.page.evaluate("window.__same = 1")


def note_document(tab: Tab) -> None:
    """표시해 둔 문서에 그대로 있는지(셸이 본문만 갈아 끼웠는지)와 지금 주소를 적는다."""
    tab.note("표시해 둔 문서 · 주소", tab.page.evaluate("[window.__same === 1, location.pathname]"))
