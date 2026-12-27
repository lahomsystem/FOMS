"""생산 화면을 여는 법과 카드를 고르는 법. 장면은 `production_floor.py` 와 그 옆 `production_floor_steps.py` · `production_floor_pen.py` 에 있다."""
from __future__ import annotations

import json
from contextlib import suppress
from typing import Any

from tools.qa.behave.tab import Tab

HOME, SHEET = "/erp/production/home", "/erp/production/sheet/"
MARKS = "/api/production/part-marks"
#: 저장 요청을 보내고 받은 답을 [번호, 거절한 까닭] 으로 돌려준다.
SEND = """async ([method, url, body]) => {
    const answer = await fetch(url, {method, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)});
    return [answer.status, (await answer.json()).error || ''];
}"""
RUN, CLOSE = "[data-pp-modal] .foms-prod-change-modal__foot [data-pp-modal-run]", "[data-pp-modal-close]"
YES, NO = "[data-foms-sheet-confirm-yes]", ".foms-btn[data-foms-sheet-confirm-no]"
REASON, REASON_OK = "[data-foms-reason-detail]", "[data-foms-reason-submit]"
#: 확인 창이 막 열리면 잘못 누른 것을 잠깐(0.4 ~ 0.8초) 버린다.
GUARD = 1100
#: 현장 알람과 급한 알림이 없다는 답, 종에 붙는 숫자의 답.
QUIET = {"**/api/production/alarms/pending": {"data": {"urgent": [], "notices": []}}, "**/erp/api/notifications/pending-urgent*": {"data": {"items": []}},
         "**/erp/api/notifications/badge*": {"count": 0}}
#: 화면을 한 쪽씩 끝까지 내렸다가 맨 위로 올린다. 남은 공정 탭은 고른 줄로 굴린 자리도 줄을 받는 때에 따라 달라 함께 되돌린다.
SWEEP = """async () => {
  for (let top = 0; top < document.documentElement.scrollHeight; top += innerHeight / 2) {
    scrollTo(0, top);
    await new Promise((done) => requestAnimationFrame(() => setTimeout(done, 30)));
  }
  scrollTo(0, 0);
  document.querySelector('[data-foms-prod-home]')?.scrollTo(0, 0);
  await new Promise((done) => setTimeout(done, 200));
}"""
#: 저장 번호를 늘 같게 만든다. 서버가 저장 요청의 지문을 남기므로 번호가 다르면 DB 도 달라진다. 번호는 주소마다 다르고, 한 장면 안에서는 하나씩 커진다.
#: 천천히 받는 그림은 바로 받게 한다. 그림 높이와 굴린 자리가 받는 때에 따라 달라지지 않게 하려는 것이고, 받은 뒤에는 표시를 제자리로 돌려 둔다.
STEADY = """Math.random = () => 0.5;
if (window.crypto) window.crypto.randomUUID = () => {
  const turn = Number(localStorage.getItem('qa-turn') || 0) + 1;
  localStorage.setItem('qa-turn', String(turn));
  const place = [...(location.pathname + location.search)].reduce((sum, letter) => (sum * 31 + letter.charCodeAt(0)) >>> 0, 7);
  return `${place.toString(16).padStart(8, '0')}-0000-4000-8000-${String(turn).padStart(12, '0')}`;
};
const soon = (image) => {
  if (image.loading !== 'lazy' || image.complete && image.naturalWidth) return;
  const back = () => { image.loading = 'lazy'; };
  image.addEventListener('load', back, { once: true });
  image.addEventListener('error', back, { once: true });
  image.loading = 'eager';
};
new MutationObserver((changes) => changes.forEach((change) => change.addedNodes.forEach((node) => {
  if (node instanceof HTMLImageElement) soon(node);
  else if (node instanceof Element) node.querySelectorAll('img').forEach(soon);
}))).observe(document, { childList: true, subtree: true });"""


def steady(tab: Tab) -> None:
    """알람과 알림도 없다고 답한다. 알람 창은 화면을 가리고 [확인]을 누르면 다른 주문 화면으로 옮겨 가며, 종의 숫자는 늦게 온다."""
    tab.page.add_init_script(STEADY)
    for address, body in QUIET.items():
        tab.answer(address, 200, json.dumps({"success": True, "error": None, **body}))


def later(tab: Tab) -> None:
    """멈춰 둔 시계를 1초 뒤로 돌린다. 화면은 시계를 보고 두 번 누른 것을 버리므로 멈춘 채로는 확인 창이 풀리지 않는다."""
    tab.page.clock.set_fixed_time(tab.page.evaluate("Date.now()") / 1000 + 1)


def settle(tab: Tab) -> None:
    """늦게 받는 숫자와 그림을 기다리고, 끝까지 내렸다가 맨 위로 올린다. 카드는 화면에 들어와야 제 높이가 되어, 훑지 않으면 굴린 자리가 달라진다."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    with suppress(PlaywrightTimeoutError):
        tab.page.wait_for_load_state("networkidle", timeout=15000)
        tab.page.wait_for_function("[...document.images].every((image) => image.complete || !image.getClientRects().length)", timeout=15000)
    tab.page.evaluate(SWEEP)


def again(tab: Tab) -> None:
    """새로 열어도 저장한 그대로인지 본다."""
    tab.page.reload(wait_until="load")
    settle(tab)
    tab.snap("새로고침")


def click_and_wait(tab: Tab, target: str, name: str, ms: int = 2500) -> None:
    """누르면 화면을 새로 여는 단추. 늦게 오는 숫자까지 기다린 뒤 적는다."""
    if tab.press(target, ms=ms):
        settle(tab)
        tab.snap(name)


def show(tab: Tab, address: str, name: str) -> None:
    """태블릿에서 연다. 첫 화면을 먼저 열어 기기 표시를 남겨야 저장 단추가 나온다. """
    tab.new_page(HOME, steady)
    settle(tab)
    tab.forget()
    tab.page.goto(tab.base + address, wait_until="load")
    settle(tab)
    tab.snap(name)


def home(tab: Tab, query: str, name: str) -> None:
    show(tab, f"{HOME}?{query}", name)


def parts(tab: Tab, number: int, name: str = "") -> None:
    """그 주문이 있는 도면 카드 판."""
    home(tab, f"tab=parts&order={number}", name or f"도면 카드 {number}")


def mine(tab: Tab) -> None:
    """제가 맡은 도면만 모은 판. 시작한 카드는 날짜 판에서 이리로 옮겨 온다."""
    home(tab, "tab=mine", "내 공정")


def sheet(tab: Tab, number: int) -> None:
    show(tab, f"{SHEET}{number}", f"작업 시트 {number}")


def send(tab: Tab, name: str, path: str, body: Any) -> None:
    """화면을 거치지 않고 저장 요청을 보내고 답을 적는다. 다른 창에서 먼저 고친 것이 된다."""
    tab.note(name, tab.page.evaluate(SEND, ["POST", path, body]))


def key(number: int, page: int) -> str:
    return f"orders/{number}/drawing/{page}.png"


def card(number: int, page: int = 1) -> str:
    return f':is([data-pp-card], [data-pp-away])[data-order-id="{number}"][data-no="{page}"]'


def act(tab: Tab, where: str, action: str, name: str) -> None:
    """카드의 단추를 눌러 확인 창을 연다."""
    tab.click(f'{where} [data-pp-act="{action}"]', name=f"{name}: 창 열기", ms=GUARD)
    later(tab)


def save(tab: Tab, where: str, action: str, name: str) -> None:
    """카드의 단추를 누르고 확인 창에서 저장한다."""
    act(tab, where, action, name)
    tab.click(RUN, name=f"{name}: 저장", ms=1500)


def swap_body(tab: Tab, pattern: str, change: dict[str, Any]) -> None:
    """화면이 보내는 본문의 몇 칸을 바꿔 서버가 정말로 거절하게 한다."""
    tab.page.route(pattern, lambda route: route.continue_(post_data=json.dumps({**route.request.post_data_json, **change})))
