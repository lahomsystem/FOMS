"""화면이 어떻게 움직이는지를 정하는 값(animation · transition · scroll-behavior)을 읽어 견준다.

모양을 견줄 때는 움직임을 꺼 둔다. 그래서 새 코드가 움직임을 빠뜨려도 모양에는 나오지 않는다. 모양을 다 읽은 화면에서
잠깐 켜고 이 값만 더 읽는다. 여기서 읽는 값은 움직이는 도중에도 바뀌지 않는다.
"""
from __future__ import annotations

from typing import Any

NAMES = (*(f"animation-{part}" for part in ("name", "duration", "timing-function", "delay", "iteration-count", "direction", "fill-mode", "play-state")),
         *(f"transition-{part}" for part in ("property", "duration", "timing-function", "delay")), "scroll-behavior")
SPOTS = ("", "::before", "::after")

#: 값 묶음은 거의 다 같으므로 `looks` 에 한 번씩만 담고, 요소에는 그 번호 셋(자신 · 앞 · 뒤)만 둔다.
READ = r"""([still, names, spots]) => {
  const quiet = [...document.querySelectorAll('style')].filter(s => s.textContent === still);
  quiet.forEach(s => { s.disabled = true; });
  const numbers = new Map(), looks = [];
  const look = (el, spot) => {
    const cs = getComputedStyle(el, spot || null);
    const values = spot && cs.content === 'none' ? [] : names.map(name => cs.getPropertyValue(name)), key = values.join('|');
    if (!numbers.has(key)) { numbers.set(key, looks.length); looks.push(values); }
    return numbers.get(key);
  };
  const inside = [...document.body.querySelectorAll('*')].filter(el => !['SCRIPT', 'STYLE', 'LINK'].includes(el.tagName));
  const els = [...inside, document.documentElement, document.body].map(el => spots.map(spot => look(el, spot)));
  quiet.forEach(s => { s.disabled = false; });
  return {looks, els};
}"""


def read_motion(page: Any, still: str) -> list[list[list[str]]]:
    """요소마다 [자신, ::before, ::after] 의 값. 끝의 둘은 html 과 body 다. 없는 ::before · ::after 는 빈 목록이다.

    Args:
        page: 모양을 다 읽은 화면. 움직임이 잠깐 켜지므로 이 뒤로는 누르지 않는다.
        still: 움직임을 끄려고 화면에 넣어 둔 CSS. 읽는 동안만 끈다.
    """
    page.emulate_media(reduced_motion="no-preference")
    seen = page.evaluate(READ, [still, NAMES, SPOTS])
    page.emulate_media(reduced_motion="reduce")
    return [[seen["looks"][number] for number in one] for one in seen["els"]]


def _moves(values: list[str]) -> bool:
    if not values:
        return False
    now = dict(zip(NAMES, values))
    return now["animation-name"] != "none" or now["scroll-behavior"] != "auto" or bool(set(now["transition-duration"].split(", ")) - {"0s"})


def compare_motion(old: list, new: list, names: list[str], show: int) -> tuple[str, list[str]]:
    """(한 줄 요약, 달라진 요소와 값). 같으면 목록이 비어 있다."""
    if len(old) != len(new):
        return f"움직임 {abs(len(old) - len(new)):,} 다름", [f"움직임 요소 {len(old):,}개 -> {len(new):,}개"]
    moved = [i for i, (was, now) in enumerate(zip(old, new)) if was != now]
    if not moved:
        return f"움직임 {sum(any(map(_moves, one)) for one in old):,}개 같음", []
    names, lines = [*names, "html", "body"], []
    for i in moved[:show]:
        changed = [f"{spot} {name}: {was} -> {now}".strip() for spot, a, b in zip(SPOTS, old[i], new[i])
                   for name, was, now in zip(NAMES, a or [""] * len(NAMES), b or [""] * len(NAMES)) if was != now]
        lines.append(f"움직임 {names[i][:70]} | {'; '.join(changed)[:240]}")
    return f"움직임 {len(moved):,} 다름", lines
