"""구역의 새 코드를 켜고 견주기 장면을 돌려, 화면에 나온 요소 · 듣는 움직임 · 부른 주소 · 돈 서버 줄을 적어 둔다.

    python -X utf8 -W ignore tools/qa/feature_seen.py <구역 폴더 이름> --out <폴더> [--only 'behave-*,screens-main']

돌릴 것은 `tools/qa/profiles/<구역>.py` 에 적힌 `api` · `screens` · `behave` 이고, 갈래마다 파일 하나(`<갈래>.json`)를 남긴다.
옛 화면과 견주지는 않는다. 남긴 폴더는 `feature_match.py --seen` 이 읽어 기능 목록의 '확인' 칸을 채운다.
잠깐 나왔다 사라진 요소도 적는다. PostgreSQL 이 있어야 하는 갈래는 건너뛴다.
종료 코드: 0 모두 돌았음 · 1 하다가 멈춘 묶음이 있음 · 2 없는 구역이거나 서버가 못 뜸.
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
import urllib.request
from dataclasses import dataclass, field
from fnmatch import fnmatch
from pathlib import Path
from typing import Any, Callable

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.area_profiles import ApiRun, AreaProfile, BehaveRun, ScreenRun, profile_of  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다
from tools.qa.before_after import PC_UA, PHONE_UA, Client, Visit, read_list  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다
from tools.qa.behave.tab import Tab  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다
from tools.qa.compare_server import CLOCK_ENV, LINES_ENV, LINES_PATH  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다
from tools.qa.fixture_browser import open_context  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다
from tools.qa.fixtures import FixtureServer  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다
from tools.qa.same_styles import Browser, Scene  # noqa: E402 — 저장소 자리를 먼저 넣어야 불린다

URLS = Path(__file__).resolve().parent / "urls"

#: 화면의 스크립트보다 먼저 들어간다. 요소가 생기거나 속성이 바뀔 때마다 표지를 모아 `__qaSeen` 으로 넘긴다.
WATCH = r"""(() => {
  const told = new Set(), fresh = [];
  const tell = (kind, words) => { const key = kind + words.join('\u001f'); if (!told.has(key)) { told.add(key); fresh.push([kind, words]); } };
  const flush = () => { if (fresh.length) window.__qaSeen(fresh.splice(0)); };
  const words = el => {
    const out = ['<' + el.tagName.toLowerCase() + '>'];
    for (const {name, value} of el.attributes) {
      if (name === 'class') el.classList.forEach(one => out.push('class=' + one));
      else if (name.startsWith('data-')) out.push(name, name + '=' + value.slice(0, 80));
      else if (['id', 'name', 'href', 'action', 'aria-label', 'title', 'placeholder', 'role'].includes(name)) out.push(name + '=' + value.slice(0, 80));
    }
    const text = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.data).join(' ').trim().replace(/\s+/g, ' ');
    if (text) out.push('글=' + text.slice(0, 80));
    return out;
  };
  const note = el => { if (el.nodeType === 1) [el, ...el.querySelectorAll('*')].forEach(one => tell('elements', words(one))); };
  new MutationObserver(changes => {
    for (const change of changes) {
      if (change.type === 'attributes') tell('elements', words(change.target)); else change.addedNodes.forEach(note);
    }
    flush();
  }).observe(document, {subtree: true, childList: true, attributes: true});
  const listen = EventTarget.prototype.addEventListener;
  EventTarget.prototype.addEventListener = function (type, ...rest) {
    const from = new Error().stack.match(/\/static\/dist\/([\w-]+)\.js/);
    if (from) { tell('listens', [from[1], type]); queueMicrotask(flush); }
    return listen.call(this, type, ...rest);
  };
})()"""


@dataclass
class Seen:
    """한 갈래를 돌며 본 것. `label` 은 기능 목록에 적을 이름이다."""

    label: str
    elements: set[tuple[str, ...]] = field(default_factory=set)
    listens: set[tuple[str, ...]] = field(default_factory=set)
    calls: set[str] = field(default_factory=set)
    lines: dict[str, list[int]] = field(default_factory=dict)
    stopped: list[str] = field(default_factory=list)

    def watch(self, context: Any, base: str) -> Any:
        """그 브라우저가 여는 모든 화면을 지켜본다."""
        context.expose_binding("__qaSeen", lambda _source, found: self._take(found))
        context.add_init_script(WATCH)
        context.on("request", lambda request: self.called(request.method, request.url, base))
        return context

    def _take(self, found: list[tuple[str, list[str]]]) -> None:
        for kind, words in found:
            getattr(self, kind).add(tuple(words))

    def called(self, method: str, url: str, base: str) -> None:
        path = url.removeprefix(base)
        if path.startswith("/") and not path.startswith("/static/"):
            self.calls.add(f"{method} {path}")

    def save(self, path: Path) -> None:
        shown = {"label": self.label, "elements": sorted(self.elements), "listens": sorted(self.listens), "calls": sorted(self.calls), "lines": self.lines}
        path.write_text(json.dumps(shown, ensure_ascii=False), encoding="utf-8")


class WatchedBrowser(Browser):
    """장면 목록을 여는 브라우저에 지켜보는 눈을 단다."""

    def __init__(self, server: FixtureServer, clock: str, seen: Seen) -> None:
        super().__init__(server, clock)
        self.seen = seen

    def _open_context(self, pw: Any, scene: Scene) -> Any:
        return self.seen.watch(super()._open_context(pw, scene), self.base)


def ask(server: FixtureServer, run: ApiRun, seen: Seen) -> None:
    """주소 목록을 차례로 부른다."""
    clients: dict[str, Client] = {}
    for step, visit in enumerate(map(Visit.parse, read_list(str(URLS / run.urls))), 1):
        who = visit.who or "admin"
        if who not in clients:
            clients[who] = Client(server.base_url, PHONE_UA if run.phone else PC_UA)
            clients[who].login(*server.login_for(who))
        clients[who].send(visit, step)
        seen.called(visit.method, visit.path, server.base_url)


def look(server: FixtureServer, run: ScreenRun, seen: Seen) -> None:
    """장면 목록을 크기마다 연다."""
    wanted = [(size, line) for size in run.sizes for line in read_list(str(URLS / run.urls))]
    scenes = [Scene.parse(line, "admin", size, step) for step, (size, line) in enumerate(wanted, 1)]
    browser = WatchedBrowser(server, run.clock, seen)
    for who in {scene.who for scene in scenes}:
        browser.login(who)
    browser.visit([(scene, "() => null", None) for scene in scenes])


def act(server: FixtureServer, run: BehaveRun, seen: Seen) -> None:
    """눌러 보는 묶음을 차례로 한다. 묶음마다 브라우저를 새로 연다."""
    scenes = importlib.import_module(f"tools.qa.behave.{run.script}")
    with sync_playwright() as pw:
        for one in (one for one in scenes.RUNS if one.chosen(run.only)):
            context = seen.watch(open_context(pw, server, one.who, one.size), server.base_url)
            try:
                one.act(Tab(context, server.base_url, run.clock, scenes.LOOK))
            except PlaywrightError as err:
                seen.stopped.append(f"{one.name}: {' '.join(str(err).split())[:200]}")
            context.browser.close()


@dataclass(frozen=True)
class Job:
    """돌릴 갈래 하나. `label` 은 '답 · 화면 · 누르기' 뒤에 주소 목록이나 묶음의 이름을 붙인 것이다."""

    do: Callable[[FixtureServer, Any, Seen], None]
    run: Any
    label: str
    env: tuple[str, ...] = ()


def jobs(area: str, profile: AreaProfile) -> dict[str, Job]:
    """{갈래 이름: 일}"""
    return {**{f"api-{run.name}": Job(ask, run, f"답 {Path(run.urls).stem}", run.env) for run in profile.api if not run.pg},
            **{f"screens-{run.name}": Job(look, run, f"화면 {Path(run.urls).stem}", run.env) for run in profile.screens},
            **{f"behave-{run.name}": Job(act, run, f"누르기 {area}_{run.name}", run.env) for run in profile.behave}}


def watch_one(area: str, profile: AreaProfile, job: Job) -> Seen:
    """새 코드를 켠 서버를 띄워 한 갈래를 돌린다."""
    env = {CLOCK_ENV: job.run.clock, LINES_ENV: "foms", "FOMS_NEW_AREAS": area, **dict(one.split("=", 1) for one in job.env)}
    seen = Seen(job.label)
    with FixtureServer(profile.fixture, env=env) as server:
        job.do(server, job.run, seen)
        with urllib.request.urlopen(server.base_url + LINES_PATH, timeout=30) as answer:
            seen.lines = json.load(answer)
    return seen


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--only", default="*", help="돌릴 갈래. 쉼표로 여럿, * 는 아무 글")
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    stopped = 0
    try:
        profile = profile_of(args.area)
        for name, job in jobs(args.area, profile).items():
            if any(fnmatch(name, shape) for shape in args.only.split(",")):
                seen = watch_one(args.area, profile, job)
                seen.save(args.out / f"{name}.json")
                stopped += len(seen.stopped)
                ran = sum(map(len, seen.lines.values()))
                print(f"{name}: 요소 {len(seen.elements)} · 듣는 움직임 {len(seen.listens)} · 부른 주소 {len(seen.calls)} · 돈 줄 {ran}", flush=True)
                print("".join(f"     멈춤 {line}\n" for line in seen.stopped), end="", flush=True)
    except (RuntimeError, ValueError, LookupError) as err:
        print(err)
        return 2
    return 1 if stopped else 0


if __name__ == "__main__":
    raise SystemExit(main())
