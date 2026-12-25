"""다 읽은 화면의 상태만 잠깐 바꾼다: 인쇄할 때 · 글자와 화면 크기를 바꿨을 때 · 기기가 어두운 화면일 때.

이때만 걸리는 CSS 가 빠지면 평소 모양에는 나오지 않는다. 화면을 새로 열지 않고 상태만 바꿔 한 번 더 읽는다.
"""
from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

# templates/partials/shared/layout_head.html 이 <html> 에 붙이는 이름과 꼴 그대로다
RESIZE = """sizes => {
  const root = document.documentElement;
  for (const [name, value] of sizes) {
    if (value) { root.setAttribute(`data-${name}`, value); root.style.setProperty(`--${name}`, value); }
    else { root.removeAttribute(`data-${name}`); root.style.removeProperty(`--${name}`); }
  }
}"""
# 상태가 바뀐 것을 듣는 스크립트는 다음 그림을 그릴 때 돈다. `!important` 가 붙은 transition 은 화면을 멈춰 둔 CSS 를 이기고
# 돌기 때문에, 도중의 값을 읽지 않도록 끝으로 보낸다. 부모의 것이 끝나면 물려받는 자식의 것이 새로 시작되기도 한다
SETTLE = """async () => {
  const drawn = () => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done)));
  for (let turn = 0; turn < 10; turn += 1) {
    await drawn();
    const running = document.getAnimations().filter(one => one instanceof CSSTransition);
    if (!running.length) return;
    running.forEach(one => one.finish());
  }
}"""
# 글자 크기가 바뀌면 메뉴 높이를 잠깐 기다렸다가 다시 재는 화면이 있다(가장 긴 것이 0.25초). 재기 전과 잰 뒤를 섞어 읽지 않는다.
MEASURED_AGAIN_MS = 300


def _media(page: Any, on: bool) -> None:
    page.emulate_media(media="print" if on else "null")


def _sizes(page: Any, on: bool) -> None:
    page.evaluate(RESIZE, [["foms-fs", "1.3" if on else ""], ["foms-ui-zoom", "0.8" if on else ""]])
    page.wait_for_timeout(MEASURED_AGAIN_MS)


def _dark(page: Any, on: bool) -> None:
    page.emulate_media(color_scheme="dark" if on else "light")


STATES = {"인쇄": _media, "크기 바꿈": _sizes, "어두운 화면": _dark}
#: 화면을 줄이면 글자 너비의 소수점 아래가 같은 코드에서도 실행할 때마다 0.02픽셀쯤 흔들린다. 여기서는 픽셀을 반올림해 견준다.
ROUGH = ("크기 바꿈",)


@contextmanager
def in_state(page: Any, name: str) -> Iterator[None]:
    """그 상태로 바꿨다가 되돌린다. 이름이 빈 글이면 평소 그대로 둔다."""
    if not name:
        yield
        return
    STATES[name](page, True)
    page.evaluate(SETTLE)
    yield
    STATES[name](page, False)
    page.evaluate(SETTLE)
