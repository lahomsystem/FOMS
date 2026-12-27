"""고치기 전과 뒤에 화면의 모양 · 글 · 눌렀을 때의 움직임이 그대로인지 비교한다.

    python -X utf8 tools/qa/same_styles.py --old <옛 코드 폴더> --new <새 코드 폴더> --data phone_sheets --as admin \\
        (--urls <주소 목록 파일> | --leave <구역 화면 주소> | --enter <구역 화면 주소> | --through <주소 목록 파일>)
        [--sizes pc,tablet,phone] [--db pg] [--new-env 이름=값] [--must-run foms/areas/...]
        [--without '#지운-창']

주소 목록은 한 줄에 하나씩 적는다. 눌러야 나오는 화면은 누를 곳(CSS 선택자)을 `>>` 로 잇는다:
    /erp/shipment?date=2026-12-24
    @shipper /erp/shipment >> .ship-row >> #ship-sheet-tab-photo
`가기:<주소>` 는 메뉴를 누른 것처럼 셸로 그 탭에 간다. 셸이 화면을 갈아 끼우지 않고 새 문서를 열었으면 그렇게 적는다:
    /erp/dashboard >> 가기:/erp/measurement
`--leave` 는 구역 화면을 떠난 뒤 다른 탭의 모양을, `--enter` 는 다른 탭에서 셸로 들어온 구역 화면의 모양을 보는 장면을 저절로
만든다(`leaving.py`). `--through` 는 목록에서 눌러야 나오는 줄만 골라, 다른 탭을 모두 거쳐 들어온 뒤에 누른다. `가기:` 가 든 장면은 앞 화면의 CSS 가 남아 규칙 목록이 다를 수 있으므로, 요소의 모양 · 글 · 보낸 요청이
같으면 같다고 한다.

다섯 가지를 본다.
1. 화면에 걸린 규칙 목록(조건 · 선택자 · 선언). 마우스를 올렸을 때처럼 지금 안 보이는 모양까지 잡는다.
2. 모든 요소의 계산된 모양(::before · ::after 포함)과 요소에 든 글 · 입력 값.
3. 화면이 보낸 저장 요청(GET 이 아닌 것)의 주소와 내용, 우리 서버가 거절한 요청(404 같은 것), 스크립트 오류.
4. 상태를 바꾼 화면: 움직임을 켰을 때의 값, 인쇄할 때 · 글자와 화면 크기를 바꿨을 때 · 기기가 어두운 화면일 때의 모양(`motion.py` · `states.py`).
5. 끝난 뒤 DB 의 모든 줄과 밖으로 나간 일.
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
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.before_after import (PC_UA, Client, add_common_arguments, clean, compare_leftovers,  # noqa: E402
                                   print_line_report, read_list, running_pair)
from tools.qa.cdn_shelf import send  # noqa: E402
from tools.qa.compare_server import STEP_HEADER  # noqa: E402
from tools.qa.leaving import GO, entering_scenes, go_by_shell, leaving_scenes, through_scenes  # noqa: E402
from tools.qa.motion import compare_motion, read_motion  # noqa: E402
from tools.qa.states import ROUGH, STATES, in_state  # noqa: E402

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
STILL = "*,*::before,*::after{animation:none!important;transition:none!important}"

#: 화면에 걸린 규칙을 하나씩 keep(글, 선택자) 에 넘긴다.
EACH_RULE = r"""
  const eachRule = keep => {
    const walk = (list, where) => { for (const r of list) {
      if (r.styleSheet) walk(r.styleSheet.cssRules, where + r.media.mediaText);
      else if (r.selectorText !== undefined) keep(where + ' ' + r.selectorText + ' { ' + r.style.cssText + ' }', r.selectorText);
      else if (r.cssRules && r.type !== CSSRule.KEYFRAMES_RULE) walk(r.cssRules, where + ' @' + (r.conditionText || r.name || ''));
      else keep(where + ' ' + r.cssText, '');
    } };
    for (const s of document.styleSheets) {
      try { walk(s.cssRules, s.media.mediaText); } catch (e) { keep('못 읽음 ' + s.href, ''); }
    }
  };"""

READ_ELEMENTS = r"""
  const els = [];
  // 변수는 브라우저마다 나오는 차례가 달라 규칙 목록으로만 본다. 나머지 이름은 모든 요소가 같아서 한 번만 훑는다
  const names = [...getComputedStyle(document.documentElement)].filter(p => !p.startsWith('--'));
  const print = (el, pseudo) => {
    const cs = getComputedStyle(el, pseudo); let h = 2166136261;
    if (pseudo && cs.content === 'none') return 0;
    const exact = names.map(p => cs.getPropertyValue(p)).join('\n').replaceAll(location.origin, '');
    const look = rough ? exact.replace(/\d+\.\d+px/g, found => Math.round(parseFloat(found)) + 'px') : exact;
    for (let i = 0; i < look.length; i++) h = Math.imul(h ^ look.charCodeAt(i), 16777619);
    return h >>> 0;
  };
  const text = el => [...[...el.childNodes].filter(n => n.nodeType === 3).map(n => n.data.trim()), el.type === 'password' ? '' : el.value ?? '',
    el.checked ? '골라짐' : '', el.disabled ? '막힘' : ''].filter(x => x !== '').join(' ');
  for (const el of document.body.querySelectorAll('*')) {
    if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || el.tagName === 'LINK') continue;
    const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 3).join('.') : '';
    els.push([el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : ''), print(el), print(el, '::before'), print(el, '::after'), text(el)]);
  }"""

COLLECT = r"""rough => {""" + EACH_RULE + READ_ELEMENTS + r"""
  const rules = [];
  eachRule(text => rules.push(text.replaceAll(location.origin, '')));
  return {rules, els};
}"""
ELEMENTS = "rough => {" + READ_ELEMENTS + " return els; }"

DETAIL = r"""(wanted) => {""" + EACH_RULE + r"""
  const all = [...document.body.querySelectorAll('*')].filter(el => !['SCRIPT', 'STYLE', 'LINK'].includes(el.tagName));
  const read = (el, pseudo) => { const cs = getComputedStyle(el, pseudo || null);
    return [...cs].filter(p => !p.startsWith('--')).map(p => [(pseudo || '') + ' ' + p, cs.getPropertyValue(p).replaceAll(location.origin, '')]); };
  const rules = wanted.map(() => []);
  eachRule((text, selector) => selector && wanted.forEach((i, n) => {
    const plain = selector.replace(/::?(before|after)\b/g, '') || '*';
    try { if (all[i]?.matches(plain)) rules[n].push(text.replaceAll(location.origin, '')); } catch (e) { /* 이 브라우저가 못 읽는 선택자 */ }
  }));
  return wanted.map((i, n) => ({rules: rules[n], look: all[i]
    ? Object.fromEntries([...read(all[i]), ...read(all[i], '::before'), ...read(all[i], '::after')]) : {}}));
}"""


@dataclass(frozen=True)
class Scene:
    """주소 하나를 열고 차례로 누른 뒤의 화면."""

    who: str
    path: str
    clicks: tuple[str, ...]
    size: str
    step: int
    #: 읽을 때만 바꿔 둘 상태(`states.py`). 빈 글이면 평소 화면이다.
    state: str = ""

    @property
    def text(self) -> str:
        return f"{self.size:<6} " + " >> ".join((self.path, *self.clicks))

    @property
    def leaves(self) -> bool:
        """셸로 탭을 옮겨 다닌 장면인가. 앞 화면의 CSS 가 남는 것 자체는 다름으로 치지 않는다."""
        return any(step.startswith(GO) for step in self.clicks)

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
        page.add_style_tag(content=STILL)
        page.wait_for_timeout(SETTLE_MS)
        stuck, reopened = self._walk(page, scene.clicks)
        for selector in self.without:
            page.locator(selector).evaluate_all("found => found.forEach(el => el.remove())")
        with in_state(page, scene.state):
            seen = page.evaluate(script, arg)
        more = self._read_more(page) if script is COLLECT else {}
        page.close()
        return {"seen": seen, "sent": sorted(clean(x, self.base) for x in sent), "stuck": stuck, "reopened": reopened, **more}

    def _read_more(self, page: Any) -> dict[str, Any]:
        """화면을 새로 열지 않고 상태만 바꿔 가며 더 읽는다. 이 뒤로는 누르지 않으므로 다음 동작에 영향이 없다."""
        states = {}
        for name in STATES:
            with in_state(page, name):
                states[name] = page.evaluate(ELEMENTS, name in ROUGH)
        return {"motion": read_motion(page, STILL), "states": states}

    def _walk(self, page: Any, clicks: tuple[str, ...]) -> tuple[str, list[str]]:
        """차례로 누르고 간다. (못 누른 까닭, 셸로 갔는데 새 문서로 열린 주소들)을 돌려준다."""
        reopened = []
        for step in clicks:
            if step.startswith(GO):
                stuck, fresh = go_by_shell(page, step.removeprefix(GO))
                if fresh:
                    reopened.append(step.removeprefix(GO))
                    page.add_style_tag(content=STILL)
            else:
                stuck = press(page, step)
            if stuck:
                return stuck, reopened
            page.wait_for_timeout(SETTLE_MS)
        return "", reopened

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


def elements(seen: list[list], browser: Browser) -> list[list]:
    """요소 목록. 글에서는 실행할 때마다 바뀌는 것을 지운다."""
    return [[*el[:4], clean(el[4], browser.base)] for el in seen]


def looks(seen: list[list]) -> list[list]:
    """견줄 때 볼 것: 태그 · id · 모양 · 글. 클래스 이름은 보지 않는다.

    `style="…"` 를 클래스로 바꾼 요소는 이름표만 다르고 모양은 같다. 그것까지 다르다고 하면 진짜 다른 것이 묻힌다.
    """
    return [[one[0].split(".", 1)[0], *one[1:]] for one in seen]


def explain(scene: Scene, browsers: list[Browser], left: list, right: list, moved: list[int]) -> list[str]:
    """달라진 요소마다 어떤 글과 모양이 달라졌는지. 떠난 뒤의 장면이면 한쪽에만 걸린 규칙도 적는다."""
    if not moved:
        return []
    was, now = both(browsers, [(scene, DETAIL, moved)])[0]
    out = []
    for i, a, b in zip(moved, was["seen"], now["seen"]):
        before, after = a["look"], b["look"]
        changed = [f"{k.strip()}: {before[k]} -> {after.get(k)}" for k in before if before[k] != after.get(k)]
        if left[i][4] != right[i][4]:
            changed.insert(0, f"글: {left[i][4][:80]} -> {right[i][4][:80]}")
        out.append(f"{left[i][0][:70]} | " + ("; ".join(changed[:4])[:240] or "다시 열었을 때는 같았다(늦게 뜨는 요소일 수 있으니 한 번 더 돌릴 것)"))
        if scene.leaves:
            out += [f"  걸린 규칙 {line[:200]}" for line in compare_rules(a["rules"], b["rules"])[1]]
    return out


def reopened_note(old: list[str], new: list[str]) -> str:
    """셸로 갔는데 새 문서가 열렸으면 요약 뒤에 붙일 말."""
    if old == new:
        return f" · 새 문서로 열림 {', '.join(old)}" if old else ""
    return f" · 한쪽만 새 문서로 열림: 옛 화면 {', '.join(old) or '없음'} · 새 화면 {', '.join(new) or '없음'}"


def differing(left: list[list], right: list[list]) -> list[int]:
    """모양이나 글이 다른 요소의 차례."""
    return [i for i, (a, b) in enumerate(zip(looks(left), looks(right))) if a != b]


def alike(pair: tuple, browsers: list[Browser]) -> bool:
    """규칙 목록을 뺀 나머지가 모두 같은가."""
    old, new = ([looks(elements(els, browser)) for els in (one["seen"]["els"], *one["states"].values())] for one, browser in zip(pair, browsers))
    return old == new and all(pair[0][key] == pair[1][key] for key in ("sent", "reopened", "motion"))


def compare_states(scene: Scene, pair: tuple, browsers: list[Browser], known: set[int], show: int) -> tuple[str, list[str]]:
    """상태를 바꿔 읽은 것들의 (요약 뒤에 붙일 말, 다른 것). 평소 화면에서도 다른 요소(known)는 세기만 하고 다시 적지 않는다."""
    note, lines = "", []
    for name in pair[0]["states"]:
        left, right = (elements(one["states"][name], browser) for one, browser in zip(pair, browsers))
        moved = differing(left, right)
        count = len(moved) + abs(len(left) - len(right))
        note += f" · {name} {count:,} 다름" if count else f" · {name} 같음"
        fresh = [i for i in moved if i not in known][:show]
        lines += [f"{name} {line}" for line in explain(replace(scene, state=name), browsers, left, right, fresh)]
        if len(left) != len(right):
            lines.append(f"{name} 요소 {len(left):,}개 -> {len(right):,}개")
    return note, lines


def compare_scene(scene: Scene, pair: tuple, browsers: list[Browser], show: int) -> tuple[bool, str, list[str]]:
    """장면 하나를 비교해 (같은가, 한 줄 요약, 다른 것)을 돌려준다."""
    for _ in range(3):  # 늦게 뜨는 요소 때문에 한 번 어긋날 수 있다. 진짜로 다르면 네 번 모두 다르다
        if alike(pair, browsers):
            break
        pair = both(browsers, [(scene, COLLECT, None)])[0]
    old, new = pair
    if old["stuck"] or new["stuck"]:
        return False, f"누르지 못함: 옛 화면 {old['stuck'] or '눌림'} · 새 화면 {new['stuck'] or '눌림'}", []
    left, right = (elements(one["seen"]["els"], browser) for one, browser in zip(pair, browsers))
    rules, lines = compare_rules(old["seen"]["rules"], new["seen"]["rules"])
    # 떠난 뒤에는 앞 화면의 규칙이 통째로 남아 목록이 길다. 달라진 요소에 걸린 것만 explain 이 적는다
    lines = [] if scene.leaves else lines[:show]
    lines += [f"보낸 요청 {sign} {x[:200]}" for sign, a, b in (("-", old, new), ("+", new, old)) for x in a["sent"] if x not in b["sent"]]
    moved = differing(left, right)
    motion, unlike = compare_motion(old["motion"], new["motion"], [one[0] for one in left], show)
    states, unlike_too = compare_states(scene, pair, browsers, set(moved), show)
    same = alike(pair, browsers) and not lines
    lines += unlike + unlike_too
    rules += f" · {motion}{states}" + reopened_note(old["reopened"], new["reopened"])
    if len(left) != len(right):
        return same, f"요소 수 {len(left):,} -> {len(right):,} · {rules}", lines
    lines += explain(scene, browsers, left, right, moved[:show])
    return same, f"요소 {len(left):,} 가운데 {len(moved)} 다름 · {rules}", lines


def listed_scenes(args: argparse.Namespace) -> list[str]:
    """옵션이 고른 장면을 주소 목록의 꼴로."""
    if args.leave:
        return leaving_scenes(args.leave)
    if args.enter:
        return entering_scenes(args.enter)
    return through_scenes(read_list(args.through)) if args.through else read_list(args.urls)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_common_arguments(ap)
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--urls", help="주소 목록 파일")
    what.add_argument("--leave", metavar="주소", help="이 화면을 떠난 뒤 다른 탭의 모양을 견준다")
    what.add_argument("--enter", metavar="주소", help="다른 탭에서 셸로 들어온 이 화면의 모양을 견준다")
    what.add_argument("--through", metavar="파일", help="다른 탭을 모두 거쳐 들어온 뒤, 이 주소 목록에서 눌러야 나오는 화면을 견준다")
    ap.add_argument("--sizes", default="pc,tablet,phone")
    ap.add_argument("--without", action="append", default=[], metavar="선택자", help="양쪽 화면에서 빼고 비교할 부분")
    args = ap.parse_args(argv)
    try:
        wanted = [(size, line) for size in args.sizes.split(",") for line in listed_scenes(args)]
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
