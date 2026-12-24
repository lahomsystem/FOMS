"""U15 할 일 대본 돌리기 — 사람이 일을 끝내는 길을 그대로 눌러 보고, 끝 모습에 닿는지 본다(설계서 [H4]).

    python tools/qa/run_scenario.py <대본.json> [--base <주소> [--user <이름> --password <비번>]] [--viewport pc] [--shot <사진>]

대본(JSON)에 적는 것
    name         대본 이름
    who          누가 무슨 일을 하는 길인지(한 줄)
    data         준비물 서버 이름(`tools/qa/fixtures/<이름>.py`). `--base` 를 주면 쓰지 않는다.
    login        true 면 준비물 서버(또는 `--user`)로 로그인한다. 기본 true
    start        시작 화면 주소(예: /brain/ask)
    viewport     화면 크기 이름(pc · tablet · tablet-portrait · phone). 기본 pc
    max_presses  누름 수 상한
    steps        누를 것 목록. 하나는 {"press": "<탭 · 단추 · 링크 글자 또는 css=선택자>", "expect": "<누른 뒤 보여야 할 글자>"}
                 (expect 는 없어도 된다. 누른 뒤 화면이 달라져야 하는 것은 늘 본다)
    done         끝났다고 볼 화면 모습. 적은 것이 모두 맞아야 한다:
                 text(보이는 글자) · css(보이는 요소) · field(이름표 · 안내 글에 그 글자가 든 보이는 입력칸)

끝 코드: 0 끝 모습에 닿음 · 1 못 닿음(누른 뒤 화면이 그대로 · 누를 것이 없음 · 누름 수 상한 넘음 · 끝 모습 아님) · 2 도구 오류.
준비물 서버는 바깥 연결이 막혀 있고, 실제 서비스(운영 · 스테이징)에는 붙지 않는다.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

from tools.qa import mockup_compare as mc  # noqa: E402
from tools.qa import mockup_extract as mx  # noqa: E402

OK, FAIL, ERROR = 0, 1, 2
FIND_WAIT_MS = 5000   # 누를 것이 늦게 뜰 수 있어 이만큼 되풀이해 찾는다
CHANGE_WAIT_MS = 3000  # 누른 뒤 화면이 달라질 때까지 기다리는 한도
POLL_MS = 250

# 화면 모습 지문: 주소(# 뒤는 뺀다 — 자리만 옮기는 링크는 화면이 바뀐 것이 아니다) + 보이는 입력칸 수 + 보이는 글자.
LOOK_JS = r"""() => {
  const vis = e => !e.checkVisibility || e.checkVisibility();
  const fields = [...document.querySelectorAll('input,textarea,select')].filter(vis).length;
  const text = (document.body.innerText || '').replace(/\s+/g, ' ').trim();
  return location.pathname + location.search + '|' + fields + '|' + text; }"""
# 끝 모습 확인: 글자 · 요소 · 입력칸. 칸은 이름표(label · aria-label) · 안내 글(placeholder) · name 에 그 글자가 든 것.
DONE_JS = r"""(want) => {
  const vis = e => !e.checkVisibility || e.checkVisibility();
  const out = {};
  if (want.text) out.text = (document.body.innerText || '').includes(want.text);
  if (want.css) out.css = [...document.querySelectorAll(want.css)].some(vis);
  if (want.field) {
    out.field = [...document.querySelectorAll('input,textarea,select')].filter(vis).some(e => {
      const labels = [...(e.labels || [])].map(l => l.innerText).join(' ');
      return [labels, e.getAttribute('aria-label'), e.getAttribute('placeholder'), e.getAttribute('name')]
        .some(s => (s || '').includes(want.field));
    });
  }
  return out; }"""


class ScenarioError(Exception):
    """대본이 틀렸거나 도구가 못 돌았다(끝 코드 2)."""


def load_scenario(path: str) -> dict[str, Any]:
    """대본 파일을 읽고 꼭 있어야 할 칸을 확인한다."""
    try:
        sc = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ScenarioError(f"대본을 읽지 못했습니다: {path} ({exc})") from exc
    if not isinstance(sc, dict):
        raise ScenarioError("대본은 JSON 객체여야 합니다")
    for key in ("start", "steps", "done", "max_presses"):
        if key not in sc:
            raise ScenarioError(f"대본에 '{key}' 가 없습니다")
    if not isinstance(sc["steps"], list) or not all(isinstance(s, dict) and s.get("press") for s in sc["steps"]):
        raise ScenarioError("steps 의 항목마다 press 가 있어야 합니다")
    if not isinstance(sc["done"], dict) or not (set(sc["done"]) & {"text", "css", "field"}):
        raise ScenarioError("done 에는 text · css · field 중 하나가 있어야 합니다")
    if not isinstance(sc["max_presses"], int) or sc["max_presses"] < 1:
        raise ScenarioError("max_presses 는 1 이상의 정수여야 합니다")
    return sc


def look(page: Any) -> str:
    """지금 화면 모습 지문. 화면이 넘어가는 중이면 잠깐 기다렸다가 다시 읽는다."""
    for _ in range(8):
        try:
            return page.evaluate(LOOK_JS)
        except Exception:  # noqa: BLE001 — 주소가 바뀌는 중이면 실행 맥락이 사라진다
            page.wait_for_timeout(POLL_MS)
    raise ScenarioError("화면을 읽지 못했습니다(계속 넘어가는 중)")


def wait_change(page: Any, before: str) -> bool:
    """누른 뒤 화면 모습이 달라질 때까지 기다린다. 한도 안에 안 달라지면 False."""
    waited = 0
    while True:
        if look(page) != before:
            return True
        if waited >= CHANGE_WAIT_MS:
            return False
        page.wait_for_timeout(POLL_MS)
        waited += POLL_MS


def press_one(page: Any, step: dict[str, Any], n: int) -> str | None:
    """대본 단계 하나를 누른다. 막히면 까닭 글을, 잘 됐으면 None 을 돌려준다."""
    label = step["press"]
    before = look(page)
    if not mc.press_with_wait(page, label, FIND_WAIT_MS):
        return f"{n}번째: 누를 것 '{label}' 이(가) 화면에 없습니다"
    if not wait_change(page, before):
        return f"{n}번째: '{label}' 을(를) 눌러도 화면이 그대로입니다(주소 {page.url})"
    expect = step.get("expect")
    if expect and expect not in page.inner_text("body"):
        return f"{n}번째: '{label}' 을(를) 누른 뒤 '{expect}' 글이 보이지 않습니다"
    return None


def check_done(page: Any, want: dict[str, Any]) -> list[str]:
    """끝 모습 가운데 안 맞는 것의 이름들."""
    got = page.evaluate(DONE_JS, {k: want[k] for k in ("text", "css", "field") if k in want})
    return [f"{k}={want[k]!r}" for k, ok in got.items() if not ok]


def walk(page: Any, sc: dict[str, Any]) -> tuple[int, str]:
    """대본을 따라 누르고 끝 모습을 본다. (끝 코드, 까닭 글)."""
    steps, limit = sc["steps"], sc["max_presses"]
    for n, step in enumerate(steps, 1):
        if n > limit:
            return FAIL, f"누름 수 상한 {limit}번을 넘었습니다(대본이 {len(steps)}번을 누르게 되어 있음)"
        problem = press_one(page, step, n)
        if problem:
            return FAIL, problem
        print(f"  {n}. '{step['press']}' 누름 → 화면이 달라짐", flush=True)
    missing = check_done(page, sc["done"])
    if missing:
        return FAIL, f"{len(steps)}번 눌렀지만 끝 모습에 닿지 못했습니다(없는 것: {', '.join(missing)})"
    return OK, f"{len(steps)}번 눌러 끝 모습에 닿았습니다"


def _open(page: Any, base: str, sc: dict[str, Any], creds: tuple[str, str] | None) -> None:
    """시작 화면을 연다. 바깥 주소(CDN 등)는 막는다 — 바깥 요청 0 이 준비물의 약속이다."""
    page.context.route(mc.OUTSIDE, lambda route: route.abort())
    if creds and sc.get("login", True):
        mc.login(page, base, *creds)
    page.goto(base.rstrip("/") + sc["start"])
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(mx.SETTLE_MS)


def run_on(base: str, sc: dict[str, Any], creds: tuple[str, str] | None, viewport: str, shot: str | None) -> tuple[int, str]:
    """주소 하나에서 대본을 돌린다."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        ctx = mx.make_context(pw, viewport)
        try:
            page = ctx.new_page()
            _open(page, base, sc, creds)
            code, why = walk(page, sc)
            if shot:
                page.screenshot(path=shot)
            return code, why
        finally:
            ctx.browser.close()


def run(a: argparse.Namespace) -> int:
    """명령 한 번 — 대본을 읽고, 서버를 정하고, 돌리고, 결과를 찍는다."""
    sc = load_scenario(a.scenario)
    viewport = a.viewport or sc.get("viewport", "pc")
    print(f"대본: {sc.get('name', Path(a.scenario).stem)} — {sc.get('who', '')}", flush=True)
    if a.base:
        creds = (a.user, a.password) if a.user else None
        code, why = run_on(a.base, sc, creds, viewport, a.shot)
    elif sc.get("data"):
        from tools.qa.fixtures import FixtureServer

        with FixtureServer(sc["data"]) as srv:
            code, why = run_on(srv.base_url, sc, srv.login, viewport, a.shot)
            outside = srv.egress_requests()
        if outside:
            print(f"  (준비물 서버가 막은 바깥 요청 {len(outside)}건)", flush=True)
    else:
        raise ScenarioError("대본에 data 가 없으면 --base 로 주소를 줘야 합니다")
    print(("끝 모습에 닿음: " if code == OK else "끝 모습에 못 닿음: ") + why, flush=True)
    return code


def build_parser() -> argparse.ArgumentParser:
    """명령줄 규칙."""
    ap = argparse.ArgumentParser(description="할 일 대본을 화면에서 눌러 보고 끝 모습에 닿는지 본다.")
    ap.add_argument("scenario", help="대본 JSON 파일")
    ap.add_argument("--base", help="이미 떠 있는 주소(내 컴퓨터 · 시험용). 주면 준비물 서버를 띄우지 않는다")
    ap.add_argument("--user", help="--base 주소에 로그인할 이름(없으면 로그인하지 않는다)")
    ap.add_argument("--password", default="")
    ap.add_argument("--viewport", help="화면 크기 이름(대본 값을 덮는다)")
    ap.add_argument("--shot", help="끝난 화면 사진을 이 파일로 남긴다")
    return ap


def main(argv: list[str] | None = None) -> int:
    """진입점."""
    a = build_parser().parse_args(argv)
    try:
        return run(a)
    except ScenarioError as exc:
        print(f"도구 오류: {exc}", file=sys.stderr)
        return ERROR
    except Exception as exc:  # noqa: BLE001 — 서버가 못 뜨는 것 등은 '못 닿음'이 아니라 도구 오류다
        print(f"도구 오류: {type(exc).__name__}: {exc}", file=sys.stderr)
        return ERROR


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):
        _s.reconfigure(encoding="utf-8")
    raise SystemExit(main())
