"""고치기 전과 뒤에 화면의 모양 · 글 · 눌렀을 때의 움직임이 그대로인지 비교한다.

    python -X utf8 tools/qa/same_styles.py --old <옛 코드 폴더> --new <새 코드 폴더> --data phone_sheets --as admin \\
        --urls <주소 목록 파일> [--sizes pc,tablet,phone] [--db pg] [--new-env 이름=값] [--must-run foms/areas/...]
        [--without '#지운-창']

주소 목록은 한 줄에 하나씩 적는다. 눌러야 나오는 화면은 누를 곳(CSS 선택자)을 `>>` 로 잇는다:
    /erp/shipment?date=2026-12-24
    @shipper /erp/shipment >> .ship-row >> #ship-sheet-tab-photo

네 가지를 본다.
1. 화면에 걸린 규칙 목록(조건 · 선택자 · 선언). 마우스를 올렸을 때처럼 지금 안 보이는 모양까지 잡는다.
2. 모든 요소의 계산된 모양(::before · ::after 포함)과 요소에 든 글 · 입력 값.
3. 화면이 보낸 저장 요청(GET 이 아닌 것)의 주소와 내용, 우리 서버가 거절한 요청(404 같은 것), 스크립트 오류.
4. 끝난 뒤 DB 의 모든 줄과 밖으로 나간 일.
종료 코드: 0 같음 · 1 다른 것이 있거나 누르지 못한 곳이 있음 · 2 서버가 못 뜸 · 로그인 실패.
같은 규칙이 두 번 있다가 한 번이 된 것은 다름으로 치지 않는다(겹친 CSS 를 합치면 그렇게 된다).
일부러 지운 부분이 있으면 `--without` 에 그 선택자를 적는다. 요소 수가 다르면 나머지를 견주지 못하므로, 양쪽에서 빼고 비교한다.
"""
from __future__ import annotations

import argparse
import datetime
import os
import re
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.before_after import (PC_UA, Client, add_common_arguments, clean, compare_leftovers,  # noqa: E402
                                   print_line_report, read_list, running_pair)
from tools.qa.cdn_shelf import send  # noqa: E402
from tools.qa.compare_server import STEP_HEADER  # noqa: E402

#: 부트스트랩과 글꼴이 빠지면 실제 화면과 다르므로 이 바깥 주소만 연다. 지도 · 로그 수집은 막는다.
CDN = ("https://cdn.jsdelivr.net/", "https://cdnjs.cloudflare.com/", "https://fonts.googleapis.com/", "https://fonts.gstatic.com/")
#: 화면이 스스로 재서 보내는 속도 기록. 잴 때마다 값이 다르므로 보내지도 비교하지도 않는다.
MEASURING = ("/api/foms/rum",)
SETTLE_MS = 900
#: 화면 하나가 뜨기를 기다리는 시간. 컴퓨터가 바쁘면 30초(기본값)를 넘기고, 그러면 비교 전체가 멈춘다.
LOAD_LIMIT_MS = 240_000
#: 단추 하나를 누르려고 기다리는 시간. 넘으면 맨 위에 있는지 직접 보고 누른다
PRESS_LIMIT_MS = 10_000
#: Windows 는 연결 번호를 16,384개만 나눠 주고, 한 번 쓴 번호는 2분 동안 다시 주지 않는다. 화면 하나가 200개쯤 쓴다.
BUSY_PORTS = 10_000
PAGES_PER_CHECK = 5

COLLECT = r"""() => {
  const rules = [], els = [];
  const walk = (list, where) => { for (const r of list) {
    if (r.styleSheet) walk(r.styleSheet.cssRules, where + r.media.mediaText);
    else if (r.selectorText !== undefined) rules.push(where + ' ' + r.selectorText + ' { ' + r.style.cssText + ' }');
    else if (r.cssRules && r.type !== CSSRule.KEYFRAMES_RULE) walk(r.cssRules, where + ' @' + (r.conditionText || r.name || ''));
    else rules.push(where + ' ' + r.cssText);
  } };
  for (const s of document.styleSheets) {
    try { walk(s.cssRules, s.media.mediaText); } catch (e) { rules.push('못 읽음 ' + s.href); }
  }
  const print = (el, pseudo) => {
    const cs = getComputedStyle(el, pseudo); let h = 2166136261;
    if (pseudo && cs.content === 'none') return 0;
    for (const p of cs) { if (p.startsWith('--')) continue;  // 변수는 브라우저마다 나오는 차례가 달라 규칙 목록으로만 본다
      const v = cs.getPropertyValue(p).replaceAll(location.origin, '');
      for (let i = 0; i < v.length; i++) h = Math.imul(h ^ v.charCodeAt(i), 16777619); h = Math.imul(h ^ 31, 16777619); }
    return h >>> 0;
  };
  const text = el => [...[...el.childNodes].filter(n => n.nodeType === 3).map(n => n.data.trim()), el.type === 'password' ? '' : el.value ?? '',
    el.checked ? '골라짐' : '', el.disabled ? '막힘' : ''].filter(x => x !== '').join(' ');
  for (const el of document.body.querySelectorAll('*')) {
    if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || el.tagName === 'LINK') continue;
    const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 3).join('.') : '';
    els.push([el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : ''), print(el), print(el, '::before'), print(el, '::after'), text(el)]);
  }
  return {rules: rules.map(r => r.replaceAll(location.origin, '')), els};
}"""

DETAIL = r"""(wanted) => {
  const all = [...document.body.querySelectorAll('*')].filter(el => !['SCRIPT', 'STYLE', 'LINK'].includes(el.tagName));
  const read = (el, pseudo) => { const cs = getComputedStyle(el, pseudo || null);
    return [...cs].filter(p => !p.startsWith('--')).map(p => [(pseudo || '') + ' ' + p, cs.getPropertyValue(p).replaceAll(location.origin, '')]); };
  return wanted.map(i => all[i] ? Object.fromEntries([...read(all[i]), ...read(all[i], '::before'), ...read(all[i], '::after')]) : {});
}"""



@dataclass(frozen=True)
class Scene:
    """주소 하나를 열고 차례로 누른 뒤의 화면."""

    who: str
    path: str
    clicks: tuple[str, ...]
    size: str
    step: int

    @property
    def text(self) -> str:
        return f"{self.size:<6} " + " >> ".join((self.path, *self.clicks))

    @classmethod
    def parse(cls, line: str, who: str, size: str, step: int) -> "Scene":
        """주소 목록의 한 줄을 읽는다. 꼴이 다르면 ValueError."""
        found = re.fullmatch(r"(?:@(\w+)\s+)?(/\S*)((?:\s+>>\s+.+)?)", line.strip())
        if not found:
            raise ValueError(f"주소 목록을 읽지 못했습니다: {line}")
        clicks = tuple(x.strip() for x in found[3].split(" >> ") if x.strip())
        return cls(found[1] or who, found[2], clicks, size, step)


def wait_for_ports() -> None:
    """쓰고 난 연결 번호가 많이 쌓였으면 풀릴 때까지 기다린다(Windows 만).

    비교를 여럿 함께 돌리면 번호가 바닥나고, 그러면 화면이 `ERR_NO_BUFFER_SPACE` 로 열리지 않아 비교 전체가 멈춘다.
    """
    while os.name == "nt":
        table = subprocess.run(["netstat", "-an", "-p", "TCP"], capture_output=True, check=False).stdout
        if table.count(b"TIME_WAIT") < BUSY_PORTS:
            return
        time.sleep(10)


PRESS_IF_ON_TOP = """el => {
  el.scrollIntoView({block: "center"});
  const box = el.getBoundingClientRect();
  const top = document.elementFromPoint(box.left + box.width / 2, box.top + box.height / 2);
  if (!top || !el.contains(top)) return false;
  top.dispatchEvent(new MouseEvent("click", {bubbles: true, cancelable: true, view: window}));
  return true;
}"""


def press(page: Any, selector: str) -> str:
    """보이는 첫 번째 것을 누른다. 누르지 못하면 까닭을, 눌렀으면 빈 글을 돌려준다."""
    from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

    target = page.locator(selector).locator("visible=true")
    if not target.count():
        return f"{selector} 없음"
    try:
        target.first.click()
    except PlaywrightTimeoutError as err:
        # 휴대폰에서 화면이 옆으로 넘치면 Playwright 가 누를 자리를 잘못 짚는다. 맨 위에 있으면 눌림을 직접 보낸다
        if target.first.evaluate(PRESS_IF_ON_TOP):
            return ""
        cover = re.findall(r"(<[^>]+>).* intercepts pointer events", str(err))
        return f"{selector} 가려짐({cover[-1]})" if cover else f"{selector} 눌리지 않음"
    return ""


class Browser:
    """서버 하나를 여는 브라우저. 스레드마다 하나씩 쓴다."""

    def __init__(self, server: Any, clock: str, without: tuple[str, ...] = ()) -> None:
        """Args:
            server: 화면을 내주는 서버.
            clock: 화면의 시계를 멈춰 둘 시각.
            without: 재기 전에 화면에서 뺄 요소의 선택자.
        """
        self.server, self.base, self.without = server, server.base_url, without
        self.moment = datetime.datetime.fromisoformat(clock)
        self.cookies: dict[str, dict[str, str]] = {}

    def login(self, who: str) -> None:
        """계정 하나로 들어가 쿠키를 담아 둔다."""
        client = Client(self.base, PC_UA)
        if not client.login(*self.server.login_for(who)):
            raise RuntimeError(f"로그인 실패 {who} {self.server.tree}")
        self.cookies[who] = client.cookies

    def _open_context(self, pw: Any, scene: Scene) -> Any:
        from tools.qa.mockup_extract import make_context

        context = make_context(pw, scene.size)
        context.set_default_timeout(PRESS_LIMIT_MS)
        context.set_default_navigation_timeout(LOAD_LIMIT_MS)
        context.add_cookies([{"name": k, "value": v, "url": self.base} for k, v in self.cookies[scene.who].items()])
        return context

    def _route(self, route: Any, step: int) -> None:
        """우리 서버로 가는 요청에 차례 번호를 달고, 정해 둔 바깥 주소만 연다."""
        url = route.request.url
        if url.startswith(tuple(self.base + path for path in MEASURING)):
            route.abort()
        elif url.startswith(self.base):
            route.continue_(headers={**route.request.headers, STEP_HEADER: str(step)})
        elif url.startswith(("data:", "blob:", *CDN)):
            send(route)
        else:
            route.abort()

    def visit(self, jobs: list[tuple[Scene, str, Any]]) -> list[dict[str, Any]]:
        """(장면, 스크립트, 인자)마다 화면을 열고 눌러, 스크립트가 돌려준 값과 보낸 요청을 모은다."""
        from playwright.sync_api import sync_playwright

        out, contexts = [], {}
        with sync_playwright() as pw:
            for n, (scene, script, arg) in enumerate(jobs):
                if n % PAGES_PER_CHECK == 0:
                    wait_for_ports()
                key = (scene.who, scene.size)
                if key not in contexts:
                    contexts[key] = self._open_context(pw, scene)
                out.append(self._visit_one(contexts[key].new_page(), scene, script, arg))
        return out

    def _visit_one(self, page: Any, scene: Scene, script: str, arg: Any) -> dict[str, Any]:
        sent: list[str] = []
        page.on("request", lambda r: self._note_request(sent, r))
        page.on("response", lambda r: self._note_refusal(sent, r))
        page.on("pageerror", lambda err: sent.append(f"스크립트 오류 {err}"))
        page.route("**/*", lambda route: self._route(route, scene.step))
        page.clock.set_fixed_time(self.moment + datetime.timedelta(minutes=scene.step))
        page.emulate_media(reduced_motion="reduce")
        page.goto(self.base + scene.path, wait_until="load")
        page.add_style_tag(content="*,*::before,*::after{animation:none!important;transition:none!important}")
        page.wait_for_timeout(SETTLE_MS)
        stuck = ""
        for selector in scene.clicks:
            stuck = press(page, selector)
            if stuck:
                break
            page.wait_for_timeout(SETTLE_MS)
        for selector in self.without:
            page.locator(selector).evaluate_all("found => found.forEach(el => el.remove())")
        seen = page.evaluate(script, arg)
        page.close()
        return {"seen": seen, "sent": sorted(clean(x, self.base) for x in sent), "stuck": stuck}

    def _note_request(self, sent: list[str], request: Any) -> None:
        if request.method != "GET" and request.url.startswith(self.base) and not request.url.endswith(MEASURING):
            body = (request.post_data_buffer or b"").decode("utf-8", "replace")
            sent.append(f"{request.method} {request.url} {body}")

    def _note_refusal(self, sent: list[str], response: Any) -> None:
        if response.status >= 400 and response.url.startswith(self.base):
            sent.append(f"실패 {response.status} {response.url}")


def both(browsers: list[Browser], jobs: list) -> list[tuple]:
    """옛 화면 · 새 화면에서 같은 일을 함께 시켜 짝지어 돌려준다."""
    with ThreadPoolExecutor(2) as pool:
        return list(zip(*pool.map(lambda b: b.visit(jobs), browsers)))


def compare_rules(old: list[str], new: list[str]) -> tuple[str, list[str]]:
    """규칙 목록의 차이를 한 줄로, 그리고 아예 사라졌거나 새로 생긴 규칙들.

    '차례까지 같음'이면 견본 화면에 없는 요소까지 모양이 같다. '차례만 바뀜'이면 견본 화면에 있는 요소만 확인된 것이다.
    """
    if old == new:
        return f"규칙 {len(old):,}개 차례까지 같음", []
    was, now = Counter(old), Counter(new)
    changed = ["- " + r for r in was if r not in now] + ["+ " + r for r in now if r not in was]
    fewer = sum((was - now).values()) - sum(was[r] for r in was if r not in now)
    more = sum((now - was).values()) - sum(now[r] for r in now if r not in was)
    # 같은 규칙이 여러 번이면 마지막 것이 이긴다. 마지막 자리의 차례가 바뀌면 화면이 달라질 수 있다
    last_old = [r for r in reversed(list(dict.fromkeys(reversed(old)))) if r in now]
    last_new = [r for r in reversed(list(dict.fromkeys(reversed(new)))) if r in was]
    swapped = [f"차례 바뀜: {b[:150]}" for a, b in zip(last_old, last_new) if a != b][:1]
    if was == now and not swapped:
        return f"규칙 {len(old):,}개는 같고 겹친 것의 차례만 바뀜(결과는 같음)", []
    changed += swapped
    return f"규칙 {len(old):,} -> {len(new):,} (사라지거나 생긴 것 {len(changed)} · 같은 규칙이 줄어든 것 {fewer} · 늘어난 것 {more})", changed


def elements(result: dict[str, Any], browser: Browser) -> list[list]:
    """요소 목록. 글에서는 실행할 때마다 바뀌는 것을 지운다."""
    return [[*el[:4], clean(el[4], browser.base)] for el in result["seen"]["els"]]


def looks(seen: list[list]) -> list[list]:
    """견줄 때 볼 것: 태그 · id · 모양 · 글. 클래스 이름은 보지 않는다.

    `style="…"` 를 클래스로 바꾼 요소는 이름표만 다르고 모양은 같다. 그것까지 다르다고 하면 진짜 다른 것이 묻힌다.
    """
    return [[one[0].split(".", 1)[0], *one[1:]] for one in seen]


def explain(scene: Scene, browsers: list[Browser], left: list, right: list, moved: list[int]) -> list[str]:
    """달라진 요소마다 어떤 글과 모양이 달라졌는지."""
    if not moved:
        return []
    was, now = both(browsers, [(scene, DETAIL, moved)])[0]
    out = []
    for i, a, b in zip(moved, was["seen"], now["seen"]):
        changed = [f"{k.strip()}: {a[k]} -> {b.get(k)}" for k in a if a[k] != b.get(k)]
        if left[i][4] != right[i][4]:
            changed.insert(0, f"글: {left[i][4][:80]} -> {right[i][4][:80]}")
        out.append(f"{left[i][0][:70]} | " + ("; ".join(changed[:4])[:240] or "다시 열었을 때는 같았다(늦게 뜨는 요소일 수 있으니 한 번 더 돌릴 것)"))
    return out


def compare_scene(scene: Scene, pair: tuple, browsers: list[Browser], show: int) -> tuple[bool, str, list[str]]:
    """장면 하나를 비교해 (같은가, 한 줄 요약, 다른 것)을 돌려준다."""
    for _ in range(3):  # 늦게 뜨는 요소 때문에 한 번 어긋날 수 있다. 진짜로 다르면 네 번 모두 다르다
        left, right = (elements(r, b) for r, b in zip(pair, browsers))
        if looks(left) == looks(right) and pair[0]["sent"] == pair[1]["sent"]:
            break
        pair = both(browsers, [(scene, COLLECT, None)])[0]
    left, right = (elements(r, b) for r, b in zip(pair, browsers))
    old, new = pair
    if old["stuck"] or new["stuck"]:
        return False, f"누르지 못함: 옛 화면 {old['stuck'] or '눌림'} · 새 화면 {new['stuck'] or '눌림'}", []
    rules, lines = compare_rules(old["seen"]["rules"], new["seen"]["rules"])
    lines = lines[:show]
    lines += [f"보낸 요청 {sign} {x[:200]}" for sign, a, b in (("-", old, new), ("+", new, old)) for x in a["sent"] if x not in b["sent"]]
    moved = [i for i, (a, b) in enumerate(zip(looks(left), looks(right))) if a != b]
    same = len(left) == len(right) and not moved and old["sent"] == new["sent"] and not lines
    if len(left) != len(right):
        return same, f"요소 수 {len(left):,} -> {len(right):,} · {rules}", lines
    lines += explain(scene, browsers, left, right, moved[:show])
    return same, f"요소 {len(left):,} 가운데 {len(moved)} 다름 · {rules}", lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_arguments(ap)
    ap.add_argument("--urls", required=True)
    ap.add_argument("--sizes", default="pc,tablet,phone")
    ap.add_argument("--without", action="append", default=[], metavar="선택자", help="양쪽 화면에서 빼고 비교할 부분")
    args = ap.parse_args(argv)
    try:
        wanted = [(size, line) for size in args.sizes.split(",") for line in read_list(args.urls)]
        scenes = [Scene.parse(line, args.who, size, step) for step, (size, line) in enumerate(wanted, 1)]
        with running_pair(args) as servers:
            browsers = [Browser(s, args.clock, tuple(args.without)) for s in servers]
            for who in dict.fromkeys(s.who for s in scenes):
                for browser in browsers:
                    browser.login(who)
            bad = 0
            for scene, pair in zip(scenes, both(browsers, [(s, COLLECT, None) for s in scenes])):
                same, summary, lines = compare_scene(scene, pair, browsers, args.show)
                bad += not same
                print(f"{'같음' if same else '다름'} {scene.text}  {summary}")
                for line in lines:
                    print("      ", line)
            bad += compare_leftovers(servers, args.show) + print_line_report(servers[1], args.must_run)
        return 1 if bad or not scenes else 0
    except (RuntimeError, ValueError, LookupError) as err:
        print(err)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
