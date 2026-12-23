"""실제 화면을 띄워, 기능 목록(feature_list.py)에 빠진 것이 없는지 하나씩 맞춰 본다.

    python -X utf8 -W ignore tools/qa/screen_features.py "정산 · 완료" --data phone_sheets --as admin --urls <주소 목록 파일>

주소 목록의 꼴은 same_styles.py 와 같다. 장면마다 세 가지를 본다.
1. 화면에 있는 단추 · 입력 칸 · 링크(지금 안 보이는 것도). 이 구역이나 다른 구역의 템플릿 · JS 에 적힌 것이어야 한다.
2. 이 구역의 JS 가 화면에서 실제로 듣는 움직임. 목록의 'JS 듣는 움직임'에 있어야 한다.
3. 이 구역의 JS 가 실제로 부른 주소. 목록의 'JS 부르는 주소'에 있어야 한다.
종료 코드: 0 빠진 것 없음 · 1 목록에 없는 것이 있음 · 2 화면을 못 띄움.
"""
from __future__ import annotations

import argparse
import datetime
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.areas import area_of, is_product, tracked  # noqa: E402
from tools.qa.before_after import read_list  # noqa: E402
from tools.qa.feature_list import HANDED, ROOT, Element, elements, made_elements, script_rows  # noqa: E402
from tools.qa.fixtures import FixtureServer  # noqa: E402
from tools.qa.same_styles import Browser, Scene  # noqa: E402

#: 화면의 스크립트보다 먼저 들어가, 누가 무엇을 듣고 어디를 부르는지 적는다.
WATCH = r"""(() => {
  const seen = window.__qaSeen = [];
  const who = () => (new Error().stack.split('\n').slice(3).map(l => (l.match(/\/static\/(js\/[^?:)]+)/) || [])[1]).find(Boolean)) || '';
  const listen = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (type, ...rest) { seen.push(['듣는 움직임', who(), type]); return listen.call(this, type, ...rest); };
  const ask = window.fetch;
  window.fetch = function (url, ...rest) { seen.push(['부르는 주소', who(), String(url && url.url || url).replace(location.origin, '')]); return ask.call(this, url, ...rest); };
})()"""

COLLECT = r"""() => ({
  calls: window.__qaSeen || [],
  handed: [...document.querySelectorAll('*')].flatMap(el => el.getAttributeNames().filter(n => n.startsWith('data-')).map(n => [n, el.getAttribute(n)])).filter(([, v]) => v.startsWith('/')),
  els: [...document.body.querySelectorAll('button,a,form,input,select,textarea,summary,dialog,[role=button],[role=tab],[role=switch],[role=checkbox],[role=menuitem],[role=link],[role=slider],[onclick],[onchange],[contenteditable]')].map(el => ({
    tag: el.tagName.toLowerCase(), id: el.id, classes: [...el.classList], data: el.getAttributeNames().filter(n => n.startsWith('data-')),
    text: ([...el.childNodes].filter(n => n.nodeType === 3).map(n => n.data).join(' ') || el.getAttribute('aria-label') || '').trim().replace(/\s+/g, ' '),
    name: el.getAttribute('name') || ''}))})"""


class WatchingBrowser(Browser):
    """누가 무엇을 듣고 부르는지 적는 브라우저."""

    def _open_context(self, pw: Any, scene: Scene) -> Any:
        context = super()._open_context(pw, scene)
        context.add_init_script(WATCH)
        return context


def tokens(element: Element) -> set[str]:
    """글에 적힌 요소를 알아보는 표지: #id · .class · data-이름 · name."""
    marks = element.marks
    return ({"#" + marks["id"]} if marks.get("id") else set()) | {"." + c for c in re.findall(r"[\w-]+", marks.get("class", ""))} | {
        k for k in marks if k.startswith("data-")} | ({"name=" + marks["name"]} if marks.get("name") else set())


class Listed:
    """제품 전체의 템플릿 · JS 에 적힌 요소."""

    def __init__(self) -> None:
        self.by_tag: dict[str, list[tuple[set[str], str, str]]] = {}
        self.attached: set[str] = set()  # JS 가 나중에 붙이는 data-이름
        self.handed: set[str] = set()  # 템플릿이 주소를 담아 넘기는 data-이름
        for path in tracked(ROOT):
            if is_product(path) and path.endswith((".html", ".js")):
                text = (ROOT / path).read_text(encoding="utf-8-sig")
                script = path.endswith(".js")
                for element in [*elements(text), *(made_elements(text) if script else ())]:
                    self.by_tag.setdefault(element.tag, []).append((tokens(element), element.label or element.marks.get("aria-label", ""), path))
                self.handed |= {name for name, _ in HANDED.findall(text)}
                if script:
                    self.attached |= {row.name.split(" ", 1)[1] for row in script_rows(path) if row.kind == "JS 붙이는 표지"}

    def find(self, el: dict[str, Any]) -> str | None:
        """화면의 요소가 적힌 파일. 가장 많이 맞는 것을 고르되, 안 맞는 data-이름은 JS 가 붙이는 것이어야 한다."""
        marks = ({"#" + el["id"]} if el["id"] else set()) | {"." + c for c in el["classes"]} | set(el["data"]) | (
            {"name=" + el["name"]} if el["name"] else set())
        rows = self.by_tag.get(el["tag"], [])
        if not marks:
            return next((path for own, label, path in rows if label == el["text"] and not own), None)
        best = max(rows, key=lambda row: (len(marks & row[0]), row[1] == el["text"]), default=None)
        if best is None:
            return None
        extra = {m for m in marks - best[0] if m.startswith("data-") and not any(m == a or m.startswith(a + "-") for a in self.attached)}
        near = 2 * len(marks & best[0]) >= len(marks) or (el["text"] and best[1] == el["text"])
        return best[2] if near and not extra else None


def show(el: dict[str, Any]) -> str:
    """사람이 찾아갈 수 있게 요소를 한 줄로."""
    marks = ("#" + el["id"] if el["id"] else "") + "".join("." + c for c in el["classes"]) + "".join(f"[{d}]" for d in el["data"])
    return f"<{el['tag']}>{marks} {el['text'][:40]}"


def same_address(called: str, listed: str) -> bool:
    """실제로 부른 주소가 목록에 적힌 꼴과 맞는가. `${...}` 자리에는 무엇이든 온다."""
    fixed = [re.escape(part) for part in re.split(r"\$\{[^}]*\}?", listed.split("?")[0])]
    return re.match("[^?]*".join(fixed), called) is not None


def check(area: str, listed: Listed, seen: dict[str, Any], own: Counter) -> list[str]:
    """장면 하나에서 목록에 없는 것들."""
    missing = []
    for el in seen["els"]:
        path = listed.find(el)
        own["이 구역 요소"] += path is not None and area_of(path) == area
        own["다른 구역 요소"] += path is not None and area_of(path) != area
        if path is None:
            missing.append("요소 " + show(el))
    for kind, script, what in seen["calls"]:
        path = "static/" + script
        if not script or area_of(path) != area:
            continue
        own[kind] += 1
        rows = [row.name.split(" ", 1)[1] for row in script_rows(path) if row.kind == f"JS {kind}"]
        handed = kind == "부르는 주소" and any(what.split("?")[0] == value.split("?")[0] for value in
                                          (v for k, v in seen["handed"] if k in listed.handed))
        if not handed and not any(what == name or (kind == "부르는 주소" and same_address(what, name)) for name in rows):
            missing.append(f"{kind} {script} {what}")
    return missing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("area")
    ap.add_argument("--data", required=True)
    ap.add_argument("--as", dest="who", default="admin")
    ap.add_argument("--urls", required=True)
    ap.add_argument("--sizes", default="pc,tablet,phone")
    ap.add_argument("--clock", default=datetime.datetime.now().astimezone().isoformat(), help="화면을 멈춰 둘 시각")
    a = ap.parse_args(argv)
    wanted = [(size, line) for size in a.sizes.split(",") for line in read_list(a.urls)]
    own: Counter = Counter()
    missing: dict[str, str] = {}
    try:
        scenes = [Scene.parse(line, a.who, size, 0) for size, line in wanted]
        with FixtureServer(a.data) as server:
            browser = WatchingBrowser(server, a.clock)
            for who in dict.fromkeys(s.who for s in scenes):
                browser.login(who)
            results = browser.visit([(scene, COLLECT, None) for scene in scenes])
    except (RuntimeError, ValueError, LookupError) as err:
        print(err)
        return 2
    listed = Listed()
    for scene, result in zip(scenes, results):
        if result["missing"]:
            missing.setdefault("누를 곳이 없음 " + result["missing"], scene.text)
        for line in check(a.area, listed, result["seen"], own):
            missing.setdefault(line, scene.text)
    for line, where in missing.items():
        print(f"목록에 없음  {line}  ({where.strip()})")
    print(f"장면 {len(scenes)} · " + " · ".join(f"{k} {n}" for k, n in own.items()) + f" · 목록에 없음 {len(missing)}")
    return 1 if missing or not own["이 구역 요소"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
