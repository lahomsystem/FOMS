"""스테이징에서 구역 스위치만 바꿔 가며, 같은 주소와 같은 화면을 옛 코드와 새 코드로 견준다.

    python -X utf8 tools/qa/stage_same.py completion [api|screen|both] [--sizes pc,tablet,phone] [--out <저장소 밖 폴더>]

**스테이징에는 실제 손님 자료가 있다.** 여기에는 가린 주소와 다른 줄의 수만 찍고, 받은 내용은 이 PC 의 결과 폴더에만 둔다.
다 본 뒤 그 폴더를 지운다. 저장소 안의 폴더는 받지 않는다. GitHub 로 보내 돌리지 않는다.
도는 동안에는 스테이징을 쓰는 사람 모두가 새 화면을 보게 된다. 끝나거나 멈추면 스위치를 옛 코드로 돌려놓는다.
화면이 보내는 저장 요청은 모두 막는다. 계정은 저장소 밖에 있다(`docs/guides/REAL_SERVER_TEST_ACCOUNT.md`).
옛 코드 → 새 코드 → 옛 코드로 세 번 본다. 그사이 누가 자료를 고쳐 달라진 것을 새 코드 탓으로 돌리지 않으려는 것이다.
답이 HTML 인 주소는 뼈대(태그와 속성)와 글을 견준다. 클래스와 싣는 파일만 다르면 '모양만 다른 화면'으로 세고, 모양은 screen 이 본다.
한 사람이 한 시간에 1,200번까지만 부를 수 있다. 넘으면 견주기를 멈추고, 풀릴 때까지 기다렸다가 스위치를 옛 코드로 돌려놓는다.
종료 코드: 0 같음 · 1 다른 것이 있음 · 2 로그인하지 못했거나 스위치가 안 바뀜 · 요청이 너무 잦아 막힘.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import tempfile
import time
from collections import Counter
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.area_profiles import SIZES, AreaProfile, profile_of  # noqa: E402
from tools.qa.before_after import PC_UA, PHONE_UA, Answer, Client, Visit, changed_lines, clean, is_html, read_list  # noqa: E402
from tools.qa.behave.tab import MISSED, SCENE  # noqa: E402
from tools.qa.bones import bones  # noqa: E402
from tools.qa.cdn_shelf import send  # noqa: E402
from tools.qa.fixture_browser import AreaSwitch, carry_cookies, still_page  # noqa: E402
from tools.qa.page_steps import Step, perform  # noqa: E402
from tools.qa.page_text import read, shows  # noqa: E402

BASE = "https://lahom-dev.up.railway.app"
SECRET = Path.home() / ".claude/projects/c--DEV-FOMS/secrets/claude_master.json"
URLS = Path(__file__).resolve().parent / "urls"
#: 요청이 잦다고 막혔을 때 다시 보내기 전에 쉬는 시간(초).
RESTS = (20, 20, 20)
#: 막힌 채로 스위치를 돌려놓을 때 쉬는 시간(초)과 해 보는 횟수. 제한은 한 시간이면 풀린다.
UNBLOCK_REST, UNBLOCK_TRIES = 300, 14
#: 스테이징은 일꾼이 여럿이라 스위치를 저마다 기억한다. 준비물 서버보다 조금 더 쉰다(초).
SLOWER = 1
#: 주소에서 가리지 않는 값: 고르는 말과 날짜. 나머지는 손님 이름이나 번호일 수 있다.
PLAIN = re.compile(r"[a-z_]{0,16}|\d{4}-\d\d(-\d\d)?")
#: 태블릿은 PC 화면을 본다. 휴대폰이라고 알리면 스테이징이 휴대폰 화면을 내준다.
VIEWS: dict[str, dict[str, Any]] = {
    "pc": {"viewport": {"width": 1920, "height": 1080}},
    "tablet": {"viewport": {"width": 1280, "height": 800}, "has_touch": True},
    "phone": {"viewport": {"width": 390, "height": 844}, "has_touch": True, "is_mobile": True, "user_agent": PHONE_UA}}
#: 급한 일을 알리는 띠는 이 화면과 상관없이 떴다 사라진다.
HIDE_URGENT = """(() => { const style = document.createElement('style'); style.textContent = '[class*="urgent"]{display:none !important}';
  const add = () => document.documentElement && document.documentElement.appendChild(style); add(); document.addEventListener('DOMContentLoaded', add); })()"""

Turn = Callable[[str], None]


class TooMany(RuntimeError):
    """요청이 너무 잦아 스테이징이 막았다. 막힌 답끼리는 늘 같으므로 더 견주면 '같음' 이라고 잘못 답한다."""

    def __init__(self) -> None:
        super().__init__("요청이 너무 잦아 스테이징이 막았습니다. 한 시간 뒤에 다시 돌려 주세요. api 와 screen 을 나눠 돌리면 덜 부릅니다")


class Reply(NamedTuple):
    """스테이징의 답 하나. 부를 때마다 바뀌는 것은 지웠다."""

    code: int
    body: str
    html: bool


class Stage(Client):
    """스테이징에 관리 계정으로 로그인한 연결. 요청이 잦다고 막히면(429) 쉬었다가 다시 보내고, 그래도 막히면 TooMany."""

    def __init__(self) -> None:
        super().__init__(BASE, PC_UA)
        secret = json.loads(SECRET.read_text(encoding="utf-8"))
        if not self.login(secret["username"], secret["staging"]["password"]):
            raise RuntimeError("스테이징에 로그인하지 못했습니다")

    def send(self, visit: Visit, step: int = 0) -> Answer:
        for seconds in (*RESTS, 0):
            answer = super().send(visit, step)
            if answer[0] != 429:
                return answer
            time.sleep(seconds)
        raise TooMany

    def ask(self, line: str) -> Reply:
        """주소 하나를 부른다. 읽기만 하는 POST 는 `POST 주소 {본문}` 으로 적는다."""
        code, heads, body = self.send(Visit.parse(line))
        return Reply(code, clean(body, BASE), is_html(heads, body))

    def get(self, path: str) -> tuple[int, str]:
        """(상태, 본문)."""
        return self.ask(path)[:2]


def masked(path: str) -> str:
    """주소의 값을 … 로 가린다. 손님 이름이나 번호가 찍히지 않게 한다."""
    return re.sub(r"=([^&]*)", lambda found: "=" + (found[1] if PLAIN.fullmatch(found[1]) else "…"), path)


def outline(line: str) -> str:
    """옮겨 적은 줄에서 글(주소에 % 로 바꿔 적은 글도)과 숫자를 가리고 모양을 뗀다."""
    return re.sub(r"\d", "0", re.sub(r"([가-힣]|%[0-9A-Fa-f]{2})+", "가", line.split("|모양=")[0]))[:150]


def changes(old: list[str], new: list[str]) -> list[str]:
    """달라진 줄만."""
    return [line for line in changed_lines(old, new) if not line.startswith("@@")]


def redrawn(old: Reply, new: Reply) -> bool:
    """새 틀로 다시 그린 화면인지. 상태가 달라졌으면 오류 화면으로 바뀐 것이라 아니다."""
    return old.code == new.code and old.html and new.html


def only_looks(new: Reply, *olds: Reply) -> bool:
    """옛 화면 가운데 하나와 뼈대와 글이 같고, 모양을 정하는 것만 다른 화면인지."""
    return any(redrawn(old, new) and bones(old.body) == bones(new.body) for old in olds)


def listed(profile: AreaProfile) -> list[str]:
    """표의 주소 목록에서 관리자가 그냥 여는 읽기 주소."""
    visits = [Visit.parse(line) for run in profile.api for line in read_list(str(URLS / run.urls))]
    return list(dict.fromkeys(visit.path for visit in visits if visit.method == "GET" and not visit.who and not visit.status))


def ask_each(stage: Stage, paths: list[str]) -> dict[str, Reply]:
    """주소마다 처음 쿠키로 묻는다. '내 담당만' 을 기억하는 쿠키가 섞이면 다음 주소의 목록이 통째로 달라 보인다."""
    start, replies = dict(stage.cookies), {}
    for path in paths:
        stage.cookies = dict(start)
        replies[path] = stage.ask(path)
    stage.cookies = start
    return replies


def compare_api(stage: Stage, turn: Turn, profile: AreaProfile, folder: Path) -> int:
    """같은 주소를 세 번 읽고, 새 코드의 답이 앞뒤 옛 코드의 답 어느 것과도 다른 주소를 센다."""
    turn("old")
    paths = profile.stage_addresses(stage.get) if profile.stage_addresses else listed(profile)
    answers = []
    for mode in ("old", "all", "old"):
        turn(mode)
        answers.append(ask_each(stage, paths))
    old, new, again = answers
    unlike = [path for path in paths if new[path] not in (old[path], again[path])]
    wrong = [path for path in unlike if not only_looks(new[path], old[path], again[path])]
    pages = [path for path in wrong if redrawn(old[path], new[path])]
    for path in wrong:
        was, now = old[path], new[path]
        rows = changes(*(bones(one.body) if path in pages else one.body.splitlines() for one in (was, now)))
        (folder / f"api_{paths.index(path)}.diff").write_text("\n".join([path, *rows]), encoding="utf-8")
        print(f"다름 {was.code} -> {now.code}{' HTML' if path in pages else ''} · {len(was.body):,}자 -> {len(now.body):,}자"
              f" · {len(rows)}줄  {masked(path)}", flush=True)
    moved = sum(old[path] != again[path] for path in paths)
    print(f"API: 비교 {len(paths)} · 다름 {len(wrong)} (화면 {len(pages)}) · 모양만 다른 화면 {len(unlike) - len(wrong)}"
          f" · 그사이 자료가 바뀐 주소 {moved}"
          f" · 상태 {dict(Counter(reply.code for reply in old.values()))}", flush=True)
    return len(wrong)


@dataclass(frozen=True)
class Walked:
    """화면 하나를 처음부터 끝까지 눌러 보고 적은 것. `blank` 는 본문을 하나도 못 적은 장면이다."""

    lines: list[str]
    missed: list[str]
    blank: list[str]


def open_page(browser: Any, stage: Stage, size: str, clock: str, troubles: list[str]) -> Any:
    """로그인한 빈 화면. 읽기만 내보내고, 오류와 실패한 응답을 `troubles` 에 모은다."""
    context = browser.new_context(service_workers="block", **VIEWS[size])
    carry_cookies(context, stage)
    context.add_init_script(HIDE_URGENT)
    page = still_page(context, clock)
    page.set_default_timeout(20_000)
    page.route("**/*", lambda route: send(route) if route.request.method == "GET" else route.abort())
    page.on("pageerror", lambda err: troubles.append(f"오류 {str(err)[:120]}"))
    page.on("response", lambda answer: troubles.append(f"실패 {answer.status} {masked(answer.url.removeprefix(BASE))[:120]}")
            if answer.status >= 400 and answer.url.startswith(BASE) else None)
    return page


def walk(page: Any, profile: AreaProfile, steps: list[Step], troubles: list[str]) -> Walked:
    """화면을 열고 차례로 누르며 적는다."""
    lines: list[str] = []
    missed: list[str] = []
    blank: list[str] = []

    def snap(name: str) -> None:
        page.wait_for_timeout(1500)
        if any(one.startswith("실패 429 ") for one in troubles):
            raise TooMany
        written = read(page, profile.screen(), BASE)
        if not shows(written):
            blank.append(name)
        lines.extend([SCENE + name, *written, *sorted(troubles)])
        troubles.clear()

    page.goto(BASE + profile.page, wait_until="load")
    page.wait_for_timeout(3000)
    page.evaluate("window.dispatchEvent(new Event('resize'))")
    snap("처음")
    for n, step in enumerate(steps):
        why = perform(page, step)
        if why:
            lines.append(MISSED + why)
            missed.append(f"{n} {step.name}")
        else:
            snap(f"{n} {step.name}")
    return Walked(lines, missed, blank)


def compare_screen(pw: Any, stage: Stage, turn: Turn, profile: AreaProfile, size: str, folder: Path) -> bool:
    """한 크기에서 세 번 눌러 보고, 새 화면이 앞뒤 옛 화면 어느 것과도 다르면 True."""
    turn("old")
    steps = profile.stage_steps(stage.get, size) if profile.stage_steps else list(profile.presses_for(size))
    clock, seen = datetime.datetime.now().astimezone().isoformat(), []
    for mode, name in (("old", "old"), ("all", "new"), ("old", "again")):
        turn(mode)
        browser, troubles = pw.chromium.launch(), []
        page = open_page(browser, stage, size, clock, troubles)
        seen.append(walk(page, profile, steps, troubles))
        page.screenshot(path=str(folder / f"{size}_{name}.png"))
        browser.close()
    old, new, again = seen
    rows = min(changes(old.lines, new.lines), changes(again.lines, new.lines), key=len)
    (folder / f"screen_{size}.diff").write_text("\n".join(rows), encoding="utf-8")
    print(f"화면 {size}: 장면 {sum(line.startswith(SCENE) for line in old.lines)} · 줄 {len(old.lines):,} · 못 한 것 {len(old.missed)}/{len(new.missed)}"
          f" · 다른 줄 {len(rows)} (옛 화면끼리 {len(changes(old.lines, again.lines))})", flush=True)
    for side, walked in (("옛 화면", old), ("새 화면", new)):
        for one in walked.missed:
            print(f"      {side}에서 못 한 것: {one}", flush=True)
        for one in walked.blank:
            print(f"      {side}에서 본문을 못 찾은 장면(표의 root 를 본다): {one}", flush=True)
    for row in rows[:6]:
        print("     ", outline(row), flush=True)
    return bool(rows or old.blank or new.blank)


def outside_repository(text: str) -> Path:
    """결과 폴더. git 저장소 안이면 받지 않는다(손님 자료가 공개 저장소에 올라갈 수 있다)."""
    folder = Path(text).resolve()
    if any((parent / ".git").exists() for parent in (folder, *folder.parents)):
        raise argparse.ArgumentTypeError("저장소 밖의 폴더를 주세요. 스테이징에서 받은 내용은 저장소에 두지 않습니다")
    return folder


def back_to_old(turn: Turn) -> None:
    """스위치를 옛 코드로 돌려놓는다. 막혀 있으면 풀릴 때까지 기다린다. 그냥 끝내면 모두가 새 화면을 보는 채로 남는다."""
    for _ in range(UNBLOCK_TRIES):
        try:
            turn("old")
        except TooMany:
            print(f"막혀서 스위치를 아직 못 돌려놓았습니다. {UNBLOCK_REST // 60}분 뒤에 다시 합니다. 끄지 말고 기다려 주세요", flush=True)
            time.sleep(UNBLOCK_REST)
        else:
            print("스위치를 옛 코드로 돌려놓았습니다", flush=True)
            return
    raise RuntimeError("스위치가 새 코드인 채입니다. /admin/area-switches 에서 '옛 코드'로 돌려 주세요")


def run(area: str, what: str, sizes: list[str], folder: Path) -> int:
    """고른 것을 견주고 다른 것의 수를 돌려준다. 어떻게 끝나든 스위치를 옛 코드로 돌려놓는다."""
    from playwright.sync_api import sync_playwright

    profile, bad = profile_of(area), 0
    stage = Stage()
    if profile.stage_enter:
        profile.stage_enter(stage)
    if profile.stage_page:
        profile = replace(profile, page=profile.stage_page(stage.get))
    boss = Stage() if profile.stage_enter else stage
    switch = AreaSwitch(boss, area, profile.page, profile.new_mark, viewer=stage)

    def turn(mode: str) -> None:
        switch.turn(mode, rest=lambda seconds: time.sleep(seconds + SLOWER))

    try:
        if what != "screen":
            bad += compare_api(stage, turn, profile, folder)
        if what != "api":
            with sync_playwright() as pw:
                bad += sum(compare_screen(pw, stage, turn, profile, size, folder) for size in sizes)
    finally:
        back_to_old(turn)
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area", metavar="구역")
    ap.add_argument("what", nargs="?", default="both", choices=("api", "screen", "both"))
    ap.add_argument("--sizes", default=",".join(SIZES))
    ap.add_argument("--out", type=outside_repository, metavar="폴더", help="받은 내용을 둘 곳. 기본은 이 PC 의 임시 폴더 아래")
    args = ap.parse_args(argv)
    folder = (args.out or Path(tempfile.gettempdir(), "foms-stage-same")) / args.area
    folder.mkdir(parents=True, exist_ok=True)
    try:
        bad = run(args.area, args.what, args.sizes.split(","), folder)
    except (LookupError, RuntimeError) as err:
        print(err)
        return 2
    print(f"받은 내용은 {folder} 에 있습니다. 다 본 뒤 지워 주세요.")
    return int(bad > 0)


if __name__ == "__main__":
    raise SystemExit(main())
