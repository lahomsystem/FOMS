"""온톨로지 · 지도 · 뇌 보기(3D) · AI 직원 화면에서 하는 일.

뇌 보기는 그래픽 장치가 있는 PC 에서만 탭이 보인다. 견주는 컴퓨터에는 그래픽 장치가 없으므로 `with_graphics` 가
장치 이름만 바꿔 알려 준다. 그리는 일은 브라우저가 진짜로 한다.
"""
from __future__ import annotations

from tools.qa.behave.knowledge import LOOK, NEW_ADMIN, NEW_LEAD, PLAIN_ADMIN, PAGE, runs, visit
from tools.qa.behave.tab import Tab

__all__ = ["LOOK", "RUNS"]

CARD = f"{PAGE}/items/common/door"
#: three.js 를 받아 첫 그림을 그리기까지.
DRAWN_MS = 6000
#: 그래픽 장치가 없는 컴퓨터가 콘솔에 남기는 말. 돌릴 때마다 번호가 다르고 화면 코드와는 상관없다.
DRIVER_TALK = "GL Driver Message"
GRAPHICS = """(() => {
  const open = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind, wish) {
    return open.call(this, kind, wish && { ...wish, failIfMajorPerformanceCaveat: false });
  };
  for (const kind of [WebGLRenderingContext, WebGL2RenderingContext]) {
    const ask = kind.prototype.getParameter;
    kind.prototype.getParameter = function (what) { return what === 0x9246 || what === 0x1F01 ? 'QA Graphics' : ask.call(this, what); };
  }
})()"""


def onto(tab: Tab) -> None:
    """탭 셋과 연결을 따라가고, 이름으로 찾는다."""
    visit(tab, f"{PAGE}?tab=onto")
    for pane in ("props", "links", "overview"):
        tab.click(f"[data-onto-pane={pane}]")
    tab.click("[data-onto-pane=links]")
    tab.click("button.fb-onto-link[data-onto-kind]", ms=1200)
    tab.click("[data-onto-kind=home]", ms=1200)
    find = tab.visible("[data-ds-onto-find]")
    if find.count():
        for word in ("고객", "없는말", ""):
            find.first.fill(word)
            tab.snap(f"온톨로지 찾기 {word!r}")


def onto_side(tab: Tab) -> None:
    """휴대폰에서 옆 목록을 폈다 접는다."""
    visit(tab, f"{PAGE}?tab=onto")
    tab.click("[data-ds-onto-side-toggle]")
    tab.click("[data-ds-onto-side] [data-onto-kind]", 2, ms=1200)


def table_map(tab: Tab) -> None:
    """지도에서 표로 건너간다."""
    visit(tab, f"{PAGE}?tab=map")
    tab.click("[data-brain-open-table]", ms=1300)
    tab.back()


def brain3d(tab: Tab) -> None:
    """뇌 보기를 열어 이웃을 고르고, 처음 것으로 돌아왔다가 닫는다."""
    tab.context.add_init_script(GRAPHICS)
    tab.new_page(CARD)
    tab.click("#brain-card-brain3d-btn", name="뇌 보기", ms=DRAWN_MS)
    tab.note("그린 판", tab.page.locator("[data-brain3d-canvas] canvas").count())
    tab.click("[data-brain3d-pick]", ms=1800)
    tab.key("Escape", ms=1800, on="[data-brain3d-pick]")
    tab.click("#brain-card-main-btn", ms=1000)
    tab.note("닫은 뒤 그린 판", tab.page.locator("[data-brain3d-canvas] canvas").count())
    tab.log = [line for line in tab.log if DRIVER_TALK not in line]


def no_graphics(tab: Tab) -> None:
    """그래픽 장치가 없으면 주소로 불러도 뇌 보기가 나오지 않는다."""
    visit(tab, f"{CARD}#brain3d")
    tab.click("#brain-card-history-btn", ms=1000)
    tab.click("#brain-card-main-btn", ms=1000)


def lead_agents(tab: Tab) -> None:
    """AI 직원을 하나씩 본다. 지시문은 관리자만 연다."""
    visit(tab, f"{PAGE}?tab=agents")
    tab.click_each("[data-ds-agent]", 6, ms=900)
    tab.click("[data-ds-agents] summary", ms=300)


def agents(tab: Tab) -> None:
    """AI 직원을 하나씩 보고 지시문을 연다."""
    lead_agents(tab)
    tab.click("[data-ds-agents-prompt-open]", ms=1000)
    tab.click("[data-ds-agents-prompt-close]", ms=600)


def agent_settings(tab: Tab) -> None:
    """맡기는 단계를 바꾸고, 시험 설정을 저장하고, 시험을 다시 돌린다."""
    visit(tab, f"{PAGE}?tab=agents")
    tab.pick("[data-ds-agents-level]", 0, ms=1500)
    tab.visible("input[name=cap_usd]").first.fill("3")
    tab.click("form:has(input[name=cap_usd]) button", name="시험 설정 저장", ms=1500)
    tab.click("[data-ds-evals-fix-btn]", ms=1500)


RUNS = [
    *runs(NEW_ADMIN, "pc", onto, table_map, brain3d, no_graphics, agents, agent_settings),
    *runs(NEW_ADMIN, "tablet", onto), *runs(NEW_ADMIN, "phone", onto_side, agents),
    *runs(PLAIN_ADMIN, "pc", brain3d), *runs(NEW_LEAD, "pc", onto, lead_agents)]
