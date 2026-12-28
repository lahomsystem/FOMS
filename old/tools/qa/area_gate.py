"""구역 하나를 다 만들었을 때 돌리는 확인을 한 번에 돌리고, 끝에 표 하나와 종료 코드 하나로 알린다.

    python -X utf8 tools/qa/area_gate.py <구역 폴더> [<구역 폴더> …] [--tables <옮길 표 폴더>] [--compare]
                                         [--skip 이름,이름] [--only 이름,이름] [--jobs N] [--out <로그 폴더>]

확인
    clean_area   깨끗한 코드의 기준
    same_code    옮긴 파이썬이 옛것과 같은가. 다르면 까닭과 시험이 적혀 있는가(적는 법은 moved_same.py 맨 위)
    same_script  옮긴 화면 스크립트도 마찬가지로
    same_template  옮긴 템플릿이 옛것과 같은가. '다름' 과 '없어짐' 에는 까닭과 시험이 적혀 있어야 하고, 적은 것은 '한 번 볼 것' 으로 알린다
    same_css     옮긴 CSS 도 마찬가지로
    in_step      옛 코드만 고치고 새 코드는 안 고친 곳이 없는가
    ruff         파이썬 문법과 안 쓰는 이름
    npm_check    타입 검사
    npm_build    화면 묶음 만들기
    npm_test     화면 스크립트 시험
    area_tests   구역 시험을 옛 코드와 새 코드로
    new_areas    구역의 이름과 층, 스위치의 규칙
    smoke        deploy 와 달라진 파일에 닿는 시험
    compare      옛 화면과 새 화면 견주기. 오래 걸려서 --compare 를 줄 때만 돌린다

하나가 실패해도 나머지를 끝까지 돌린다. 명령이 찍은 글은 확인마다 로그 하나에 그대로 남는다.
종료 코드: 0 모두 통과 · 1 하나라도 실패 · 2 쓰는 법이 틀림.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.move_table import TableError  # noqa: E402
from tools.qa.moved_same import NOTE, SUFFIXES, tables_of  # noqa: E402

PASSED, FAILED, NO_TOOL, SKIPPED = "통과", "실패", "도구 없음", "건너뜀"
#: 앞 묶음이 끝나야 다음 묶음을 돌린다. 시험은 npm_build 가 만든 묶음을 읽고, 견주기는 컴퓨터를 혼자 쓴다.
#: smoke 를 area_tests 와 함께 돌리면 큰 시험의 줄 서기에서 서로를 기다리기만 한다.
STAGES = (
    ("clean_area", "same_code", "same_script", "same_template", "same_css", "in_step", "ruff", "npm_check", "npm_build"),
    ("npm_test", "area_tests", "new_areas"),
    ("smoke",),
    ("compare",),
)
NAMES = tuple(name for stage in STAGES for name in stage)
#: 저장소에 아직 없을 수 있는 도구. 없으면 돌리지 않았다고 적고, 실패로 치지 않는다.
MAY_BE_MISSING = {"in_step": "tools/qa/in_step.py"}
TAIL = 12
Command = tuple[str, ...]


@dataclass(frozen=True)
class Outcome:
    """확인 하나를 돌린 결과."""

    name: str
    state: str
    seconds: float = 0
    log: Path | None = None


class WrongUse(ValueError):
    """쓰는 법이 틀렸다."""


def commands(areas: list[str], tables: Path | None, out: Path) -> dict[str, tuple[Command, ...]]:
    """확인마다 돌릴 명령. 여럿이면 차례로 모두 돌린다."""
    python = (sys.executable, "-X", "utf8")
    same = (*python, "tools/qa/moved_same.py", *areas, *(("--tables", str(tables)) if tables else ()), "--kind")
    return {
        "clean_area": ((*python, "tools/qa/clean_area.py", *areas),),
        "same_code": ((*same, "py"),),
        "same_script": ((*same, "ts"),),
        "same_template": ((*same, "html"),),
        "same_css": ((*same, "css"),),
        "in_step": ((*python, "tools/qa/in_step.py"),),
        "ruff": ((*python, "-m", "ruff", "check", "."),),
        "npm_check": (("npm", "run", "check"),),
        "npm_build": (("npm", "run", "build"),),
        "npm_test": (("npm", "test"),),
        "area_tests": ((*python, "tools/qa/area_tests.py", *areas),),
        "new_areas": ((*python, "-m", "pytest", "tests/domains/test_new_areas.py", "-q", "-p", "no:cacheprovider"),),
        "smoke": ((*python, "tools/harness/smoke_select.py", "--run"),),
        "compare": tuple((*python, "tools/qa/compare_area.py", area, ".", "all", "--here", "3", "--out", str(out / f"compare-{area}")) for area in areas),
    }


def run_check(name: str, todo: tuple[Command, ...], root: Path, out: Path) -> Outcome:
    """확인 하나를 돌리고, 명령이 찍은 글을 로그에 그대로 남긴다."""
    if name in MAY_BE_MISSING and not (root / MAY_BE_MISSING[name]).is_file():
        return Outcome(name, NO_TOOL)
    log, start = out / f"{name}.log", time.monotonic()
    with log.open("wb") as where:
        codes = [_run(command, root, where.fileno()) for command in todo]
    return Outcome(name, FAILED if any(codes) else PASSED, time.monotonic() - start, log)


def _run(command: Command, root: Path, log: int) -> int:
    os.write(log, f"$ {' '.join(command)}\n".encode())
    # 윈도우의 npm 은 npm.cmd 라서 이름만으로는 켜지지 않는다.
    program = shutil.which(command[0])
    if not program:
        os.write(log, f"{command[0]} 를 찾지 못했습니다\n".encode())
        return 1
    env = {**os.environ, "PYTHONUTF8": "1"}
    return subprocess.run([program, *command[1:]], cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT, check=False).returncode


def run_all(names: list[str], todo: dict[str, tuple[Command, ...]], root: Path, out: Path, jobs: int) -> list[Outcome]:
    """고른 확인을 묶음 차례대로 돌린다. 한 묶음 안에서는 ``jobs`` 개씩 함께 돌린다."""
    def one(name: str) -> Outcome:
        outcome = run_check(name, todo[name], root, out)
        print(f"  {name} {outcome.state} {outcome.seconds:.0f}초", flush=True)
        return outcome

    done: list[Outcome] = []
    for stage in STAGES:
        with ThreadPoolExecutor(jobs) as pool:
            done += pool.map(one, [name for name in stage if name in names])
    return done


def lines_of(outcome: Outcome) -> list[str]:
    return outcome.log.read_text(encoding="utf-8", errors="replace").rstrip().splitlines() if outcome.log else []


def report(outcomes: list[Outcome]) -> list[str]:
    """실패한 것의 로그 끝, 알림, 표, 마지막 한 줄."""
    failed = [one for one in outcomes if one.state == FAILED]
    out = [line for one in failed for line in ("", f"== {one.name} 로그 끝", *lines_of(one)[-TAIL:])]
    if notes := [f"  {one.name}: {line.removeprefix(NOTE)}" for one in outcomes for line in lines_of(one) if line.startswith(NOTE)]:
        out += ["", "알림", *notes]
    out += ["", "이름 · 결과 · 걸린 시간 · 로그", *(f"  {one.name} · {one.state} · {one.seconds:.0f}초 · {one.log or '-'}" for one in outcomes)]
    counts = [f"{state} {sum(one.state == state for one in outcomes)}" for state in (PASSED, FAILED, NO_TOOL, SKIPPED)]
    return [*out, "", " · ".join(counts)]


def chosen(only: str, skip: str, compare: bool) -> list[str]:
    """돌릴 확인의 이름.

    Raises:
        WrongUse: 모르는 이름이 있거나, 남는 것이 없다.
    """
    wanted, left_out = ({name.strip() for name in text.split(",") if name.strip()} for text in (only, skip))
    if unknown := (wanted | left_out) - {*NAMES}:
        raise WrongUse(f"모르는 확인: {', '.join(sorted(unknown))}. 쓸 수 있는 이름: {', '.join(NAMES)}")
    names = [name for name in NAMES if (not wanted or name in wanted) and name not in left_out and (name != "compare" or compare or name in wanted)]
    if not names:
        raise WrongUse("돌릴 확인이 하나도 없습니다")
    return names


def check_places(areas: list[str], tables: Path | None, root: Path) -> None:
    """없는 구역이나, 그 구역의 표가 하나도 없는 폴더를 적었으면 WrongUse."""
    for area in areas:
        if area != "core" and not any((root / place / area).is_dir() for place in ("foms/areas", "frontend")):
            raise WrongUse(f"없는 구역: {area} (foms/areas/{area} 도 frontend/{area} 도 없습니다)")
    if tables and not any(tables_of(areas, kind, root, tables) for kind in SUFFIXES):
        raise WrongUse(f"{tables} 에 이 구역의 표가 없습니다: {', '.join(areas)}")


def read_arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("areas", nargs="+", metavar="구역")
    parser.add_argument("--tables", type=Path, metavar="폴더", help="이 폴더의 표만 본다. 기본은 tools/qa/moves/ 의 모든 폴더")
    parser.add_argument("--compare", action="store_true", help="옛 화면과 새 화면 견주기까지 돌린다")
    parser.add_argument("--skip", default="", metavar="이름,이름", help="돌리지 않을 확인")
    parser.add_argument("--only", default="", metavar="이름,이름", help="이것만 돌린다")
    parser.add_argument("--jobs", type=int, default=max(1, min(3, (os.cpu_count() or 1) // 4)), metavar="N", help="함께 돌릴 수")
    parser.add_argument("--out", type=Path, metavar="폴더", help="로그를 둘 곳. 기본은 임시 폴더")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    args = read_arguments(argv)
    tables = args.tables and args.tables.resolve()
    try:
        names = chosen(args.only, args.skip, args.compare)
        check_places(args.areas, tables, root)
        if args.jobs < 1:
            raise WrongUse("--jobs 는 1 이상이어야 합니다")
    except (WrongUse, TableError) as err:
        print(err)
        return 2
    out = (args.out or Path(tempfile.mkdtemp(prefix="area-gate-"))).resolve()
    out.mkdir(parents=True, exist_ok=True)
    print(f"{' · '.join(args.areas)}: 확인 {len(names)}가지를 {args.jobs}개씩 돌립니다. 로그: {out}", flush=True)
    outcomes = run_all(names, commands(args.areas, tables, out), root, out, args.jobs)
    outcomes += [Outcome(name, SKIPPED) for name in NAMES if name not in names]
    print("\n".join(report(outcomes)))
    return int(any(one.state == FAILED for one in outcomes))


if __name__ == "__main__":
    raise SystemExit(main())
