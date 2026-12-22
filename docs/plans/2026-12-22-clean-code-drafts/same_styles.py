"""고치기 전과 뒤에 화면의 모양(CSS)이 그대로인지 비교한다.

    python -X utf8 same_styles.py --repo <저장소> --old <옛 코드 폴더> --new <새 코드 폴더> \
        --data phone_sheets --as admin --urls <주소 목록 파일> [--sizes pc,tablet,phone]

두 가지를 본다.
1. 화면에 걸린 규칙 목록(조건 · 선택자 · 선언). 마우스를 올렸을 때나 창을 열었을 때처럼 지금 안 보이는 모양까지 잡는다.
2. 모든 요소의 계산된 모양(::before · ::after 포함). 규칙 차례가 바뀌어 이기는 규칙이 달라진 것을 잡는다.
종료 코드: 0 같음 · 1 계산된 모양이 다르거나 규칙이 사라지고 생김 · 2 서버가 못 뜸 · 로그인 실패.
같은 규칙이 두 번 있다가 한 번이 된 것은 다름으로 치지 않는다(겹친 CSS 를 합치면 그렇게 된다).
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from before_after import PC_UA, Client

#: 부트스트랩과 글꼴이 빠지면 실제 화면과 다르므로 이 바깥 주소만 연다. 지도 · 로그 수집은 막는다.
CDN = ("https://cdn.jsdelivr.net/", "https://cdnjs.cloudflare.com/", "https://fonts.googleapis.com/", "https://fonts.gstatic.com/")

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
  for (const el of document.body.querySelectorAll('*')) {
    if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE' || el.tagName === 'LINK') continue;
    const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 3).join('.') : '';
    els.push([el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : ''), print(el), print(el, '::before'), print(el, '::after')]);
  }
  return {rules: rules.map(r => r.replaceAll(location.origin, '')), els};
}"""

DETAIL = r"""(wanted) => {
  const all = [...document.body.querySelectorAll('*')].filter(el => !['SCRIPT', 'STYLE', 'LINK'].includes(el.tagName));
  const read = (el, pseudo) => { const cs = getComputedStyle(el, pseudo || null);
    return [...cs].filter(p => !p.startsWith('--')).map(p => [(pseudo || '') + ' ' + p, cs.getPropertyValue(p).replaceAll(location.origin, '')]); };
  return wanted.map(i => all[i] ? Object.fromEntries([...read(all[i]), ...read(all[i], '::before'), ...read(all[i], '::after')]) : {});
}"""


class Browser:
    """서버 하나를 여는 브라우저. 스레드마다 하나씩 쓴다."""

    def __init__(self, server, who: str, make_context) -> None:
        self.base, self.make_context = server.base_url, make_context
        self.client = Client(self.base, PC_UA)
        if not self.client.login(*server.login_for(who)):
            raise RuntimeError(f"로그인 실패 {server.tree}")

    def visit(self, jobs: list[tuple[str, str, str, object]]) -> list:
        """(크기, 주소, 스크립트, 인자)마다 화면을 열고 스크립트가 돌려준 값을 모은다."""
        from playwright.sync_api import sync_playwright

        cookies = [{"name": c.name, "value": c.value, "url": self.base} for c in self.client.jar]
        out, contexts = [], {}
        with sync_playwright() as pw:
            for size, path, script, arg in jobs:
                if size not in contexts:
                    contexts[size] = self.make_context(pw, size)
                    contexts[size].add_cookies(cookies)
                    contexts[size].route("**/*", lambda r: r.continue_() if r.request.url.startswith((self.base, "data:", "blob:", *CDN)) else r.abort())
                page = contexts[size].new_page()
                page.emulate_media(reduced_motion="reduce")
                page.goto(self.base + path, wait_until="load")
                page.add_style_tag(content="*,*::before,*::after{animation:none!important;transition:none!important}")
                page.wait_for_timeout(900)
                out.append(page.evaluate(script, arg))
                page.close()
        return out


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


def main() -> int:
    ap = argparse.ArgumentParser()
    for name in ("--repo", "--old", "--new", "--urls"):
        ap.add_argument(name, required=True)
    ap.add_argument("--data", default="phone_sheets")
    ap.add_argument("--as", dest="who", default="admin")
    ap.add_argument("--sizes", default="pc,tablet,phone")
    ap.add_argument("--show", type=int, default=5)
    args = ap.parse_args()
    sys.path.insert(0, args.repo)
    from tools.qa.fixtures import FixtureServer
    from tools.qa.mockup_extract import make_context

    paths = [x.strip() for x in Path(args.urls).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]
    jobs = [(size, path, COLLECT, None) for size in args.sizes.split(",") for path in paths]
    servers = [FixtureServer(args.data, tree=str(Path(t).resolve())) for t in (args.old, args.new)]
    try:
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda s: s.start(), servers))
        browsers = [Browser(s, args.who, make_context) for s in servers]
        bad = 0
        for (size, path, _, _), (old, new) in zip(jobs, both(browsers, jobs)):
            for _ in range(3):  # 늦게 뜨는 요소 때문에 한 번 어긋날 수 있다. 진짜로 다르면 네 번 모두 다르다
                if old["els"] == new["els"]:
                    break
                old, new = both(browsers, [(size, path, COLLECT, None)])[0]
            left, right = old["els"], new["els"]
            rules, changed_rules = compare_rules(old["rules"], new["rules"])
            moved = [i for i, (a, b) in enumerate(zip(left, right)) if a != b]
            same = len(left) == len(right) and not moved and not changed_rules
            bad += not same
            count = f"요소 {len(left):,} 가운데 {len(moved)} 다름" if len(left) == len(right) else f"요소 수 {len(left):,} -> {len(right):,}"
            print(f"{'같음' if same else '다름'} {size:<6} {path}  {count} · {rules}")
            for line in changed_rules[: args.show]:
                print("      ", line[:200])
            if len(left) != len(right):
                continue
            for (a, b), i in zip(zip(*both(browsers, [(size, path, DETAIL, moved[: args.show])])[0]) if moved else [], moved):
                changed = [f"{k.strip()}: {a[k]} -> {b.get(k)}" for k in a if a[k] != b.get(k)]
                print("      ", left[i][0][:70], "|", "; ".join(changed[:4])[:200] or "다시 열었을 때는 같았다(늦게 뜨는 요소일 수 있으니 한 번 더 돌릴 것)")
        return 1 if bad else 0
    except RuntimeError as err:
        print(err)
        return 2
    finally:
        for server in servers:
            server.stop()


if __name__ == "__main__":
    raise SystemExit(main())
