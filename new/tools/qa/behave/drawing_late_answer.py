"""저장한 답이 늦게 오는 동안 화면을 떠나 보는 손. 도면 구역의 누르는 장면이 함께 쓴다. 도면의 옛 코드를 지울 때 함께 지운다."""
from __future__ import annotations

from tools.qa.behave.tab import Tab

_HOLD = """road => {
  const send = window.fetch.bind(window);
  const gate = new Promise(open => { window.qaLetGo = open; });
  window.fetch = async (...given) => {
    const said = await send(...given);
    if (String(given[0]?.url || given[0]).includes(road)) await gate;
    return said;
  };
}"""


def hold_answer(tab: Tab, road: str) -> None:
    """주소에 `road` 가 든 요청의 답을 `let_go` 때까지 화면에 넘기지 않는다. 서버는 그대로 저장한다."""
    tab.page.evaluate(_HOLD, road)


def let_go(tab: Tab, name: str, ms: int = 4000) -> None:
    """잡아 둔 답을 넘기고 화면이 어떻게 되는지 적는다. 그사이 문서를 새로 읽었으면 넘길 것이 없다."""
    held = tab.page.evaluate("() => { const open = window.qaLetGo; if (open) open(); return Boolean(open); }")
    tab.note("답을 기다리던 문서", "그대로 있음" if held else "떠남")
    tab.snap(name, ms)
