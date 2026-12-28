"""옛 화면과 새 화면에서 똑같이 누르고 적어, 화면에 남은 것 · 서버로 보낸 것 · 오류가 같은지 견준다.

    python -X utf8 tools/qa/same_actions.py completion --old . --new . --new-env FOMS_NEW_AREAS=completion \\
        --must-run foms/areas/completion --data completion --clock 2026-12-16T14:00:00+09:00 [--only pc_search,admin-pc-alerts] [--dump 폴더]

첫 인자는 `tools/qa/behave/` 의 장면 파일 이름이다. 파일마다 `LOOK`(무엇을 적을지)과 `RUNS`(어느 계정이 어느 크기에서 무엇을 할지)가 있다.
한 묶음마다 한 줄을 찍는다: 같음 · 다름 · 빈 장면(본 것이 거의 없음) · 멈춤(하다가 오류가 남). 뒤의 셋은 모두 실패다.
컴퓨터가 바빠 어긋났을 수도 있으므로, 다른 묶음은 서버를 새로 띄워 두 번까지 더 해 보고 같아지면 몇 번째에 같아졌는지 적는다.
종료 코드: 0 같음 · 1 다른 것이 있음 · 2 서버가 못 뜸 · 로그인 실패.
"""
from __future__ import annotations

import argparse
import importlib
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from itertools import zip_longest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.before_after import (  # noqa: E402
    add_common_arguments, changed_lines, clean, compare_leftovers, print_line_report, running_pair)
from tools.qa.behave.tab import MISSED, SCENE, Look, Run, Tab  # noqa: E402
from tools.qa.fixture_browser import open_context  # noqa: E402

STOPPED = MISSED + "멈춤 "
#: 어긋난 묶음을 더 해 보는 횟수. 진짜로 다르면 세 번 모두 다르다.
MORE_TRIES = 2


@dataclass(frozen=True)
class Record:
    """한 묶음을 한쪽 화면에서 하고 적은 것."""

    lines: list[str]
    saw_area: bool

    def count(self, mark: str) -> int:
        return sum(line.startswith(mark) for line in self.lines)

    @property
    def misses(self) -> list[str]:
        return [line for line in self.lines if line.startswith(MISSED)]


def play(server: Any, clock: str, look: Look, runs: list[Run]) -> list[Record]:
    """서버 하나에서 묶음을 차례로 한다. 묶음마다 브라우저를 새로 연다."""
    from playwright.sync_api import Error as PlaywrightError
    from playwright.sync_api import sync_playwright

    out = []
    with sync_playwright() as pw:
        for run in runs:
            context = open_context(pw, server, run.who, run.size)
            tab = Tab(context, server.base_url, clock, look)
            try:
                run.act(tab)
            except PlaywrightError as err:
                tab.log.append(STOPPED + " ".join(clean(str(err), server.base_url)[:600].split()))
            out.append(Record(tab.log, tab.saw_area))
            context.browser.close()
    return out


def play_both(servers: list[Any], clock: str, look: Look, runs: list[Run]) -> list[tuple[Record, Record]]:
    """옛 화면과 새 화면에서 함께 하고 묶음마다 짝지어 돌려준다."""
    with ThreadPoolExecutor(2) as pool:
        return list(zip(*pool.map(lambda server: play(server, clock, look, runs), servers)))


def verdict(old: Record, new: Record) -> str:
    """같음 · 다름 · 멈춤 · 빈 장면. 양쪽이 같아도 본 것이 거의 없으면 같다고 하지 않는다."""
    if old.lines != new.lines:
        return "다름"
    if old.count(STOPPED):
        return "멈춤"
    scenes = old.count(SCENE)
    return "빈 장면" if scenes < 3 or len(old.misses) >= scenes or not old.saw_area else "같음"


def scenes_of(lines: list[str]) -> list[tuple[str, list[str]]]:
    """기록을 (장면 이름, 줄)로 나눈다. 못 누른 줄은 바로 앞 장면에 붙는다."""
    out: list[tuple[str, list[str]]] = [("시작하기 전", [])]
    for line in lines:
        if line.startswith(SCENE):
            out.append((line.removeprefix(SCENE), []))
        else:
            out[-1][1].append(line)
    return out


def differences(old: Record, new: Record, show: int) -> list[str]:
    """어느 장면에서 어떤 줄이 다른지. 다른 줄은 `show` 개까지만."""
    out: list[str] = []
    left = show
    for (name, was), (name_now, now) in zip_longest(scenes_of(old.lines), scenes_of(new.lines), fillvalue=("없음", [])):
        changed = [line for line in changed_lines(was, now) if not line.startswith("@@")]
        if (changed or name != name_now) and left > 0:
            out.append(SCENE + (name if name == name_now else f"{name} / {name_now}"))
            out += ["  " + line for line in changed[:left]]
            left -= len(changed)
    return out


def judge(name: str, tries: list[tuple[Record, Record]], show: int) -> bool:
    """한 묶음의 결과를 찍고, 실패면 True. `tries` 는 해 본 차례대로의 (옛 기록, 새 기록)이다."""
    old, new = tries[-1]
    said = verdict(old, new)
    print(f"{said} {name}: 장면 {old.count(SCENE)} · 줄 {len(old.lines):,}/{len(new.lines):,} · 보냄 {old.count('보냄')}"
          f" · 못 누름 {len(old.misses)}/{len(new.misses)}" + (f" · {len(tries)}번째에 같아짐" if said == "같음" and len(tries) > 1 else ""), flush=True)
    for line in old.misses[:6]:
        print("     옛", line[:300])
    for line in differences(*(tries[-1] if said == "다름" else tries[0]), show):
        print("    ", line)
    return said != "같음"


def dump(folder: str, run: Run, pair: tuple[Record, Record]) -> None:
    """두 기록을 글 파일로 남긴다."""
    Path(folder).mkdir(parents=True, exist_ok=True)
    for side, record in zip(("old", "new"), pair):
        Path(folder, f"{run.name.replace(' ', '_')}_{side}.txt").write_text("\n".join(record.lines), encoding="utf-8")


def compare(look: Look, runs: list[Run], args: argparse.Namespace) -> int:
    """묶음마다 견주고 다른 것의 수를 돌려준다. 어긋난 묶음은 처음 자료에서 다시 하도록 서버를 새로 띄워 더 해 본다."""
    tries: dict[Run, list[tuple[Record, Record]]] = {run: [] for run in runs}
    bad = 0
    for n in range(1 + MORE_TRIES):
        left = [run for run in runs if not n or tries[run][-1][0].lines != tries[run][-1][1].lines]
        if not left:
            break
        with running_pair(args) as servers:
            for run, pair in zip(left, play_both(servers, args.clock, look, left)):
                tries[run].append(pair)
            if not n:
                bad = compare_leftovers(servers, args.show) + print_line_report(servers[1], args.must_run)
    for run in runs:
        if args.dump:
            dump(args.dump, run, tries[run][0])
        bad += judge(run.name, tries[run], args.show)
    return bad


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script", help="tools/qa/behave/ 의 장면 파일 이름")
    add_common_arguments(ap)
    ap.add_argument("--only", default="", help="함수 이름이나 계정-크기-함수(쉼표로 여럿, * 는 아무 글)")
    ap.add_argument("--dump", default="", metavar="폴더", help="두 기록을 글 파일로 남길 곳")
    args = ap.parse_args(argv)
    scenes = importlib.import_module(f"tools.qa.behave.{args.script}")
    only = set(filter(None, args.only.split(",")))
    runs = [run for run in scenes.RUNS if run.chosen(only)]
    if unknown := sorted(name for name in only if not any(run.chosen({name}) for run in runs)):
        ap.error(f"{args.script} 에 없는 묶음입니다: {', '.join(unknown)}")
    try:
        bad = compare(scenes.LOOK, runs, args)
    except (RuntimeError, LookupError) as err:
        print(err)
        return 2
    print(f"\n비교 {len(runs)} · 다름 {bad}")
    return 1 if bad or not runs else 0


if __name__ == "__main__":
    raise SystemExit(main())
