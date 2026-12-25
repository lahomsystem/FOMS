"""코드의 한 곳을 일부러 틀리게 바꾼 사본에서 시험이 빨개지는지 본다. 그대로 초록이면 그 자리를 보는 시험이 없는 것이다.

    python -X utf8 tools/qa/wrong_copies.py make wrong.json foms/areas/completion/queries.py …      Python 은 목록을 저절로 만든다
    python -X utf8 tools/qa/wrong_copies.py try wrong.json --area completion [--tests 시험 …] [--only 정규식] [--part 1/4] [--jobs 2]

목록은 JSON 이고 TypeScript 는 손으로 적는다. `old` 를 `new` 로 바꾸며, 같은 글이 여럿이면 `nth` 째(0부터)를 바꾼다:
    [{"name": "저장하는 사이 또 누름", "file": "frontend/settlement/ops/actions.ts", "old": "if (board.busy) return;", "new": ""}]
시험을 주지 않으면 그 구역 것을 쓴다: .py 는 tools/qa/test_lists/<구역>.txt, .ts 는 tests/frontend/<구역>.
코드 폴더의 파일은 고치지 않는다. var/ 아래에 사본을 --jobs 개 만들어 거기서 고치고 돌린 뒤 지운다.
많으면 GitHub 에서 나눠 돌린다(목록은 --file 로 딸려 보낸다):
    python -X utf8 tools/qa/remote_run/run.py wrong-1 . --file wrong.json -- \\
        "python -X utf8 tools/qa/wrong_copies.py try ../wrong.json --area completion --part 1/4 --jobs 4"
한 곳마다 잡음 · 놓침 · 안 열림(고친 글이 문법에 맞는지 본다) · 못 찾음을 찍는다.
종료 코드: 0 놓친 것이 없음 · 1 놓치거나 바꿀 자리를 못 찾은 것이 있음 · 2 목록이 틀렸거나 고치지 않은 사본부터 시험이 빨갛다.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from queue import Queue
from typing import Iterator
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.area_profiles import profile_of  # noqa: E402
from tools.qa.area_tests import LISTS, environments, listed  # noqa: E402
from tools.qa.before_after import read_list  # noqa: E402
from tools.qa.wrong_list import Wrong, wrongs_in  # noqa: E402

#: 사본을 두는 곳. 코드 폴더 안이라야 사본의 TypeScript 시험이 node_modules 를 찾는다. git 은 var/ 를 보지 않는다.
COPIES = ROOT / "var" / "wrong_copies"
CAUGHT, MISSED, UNOPENED, LOST = "잡음", "놓침", "안 열림", "못 찾음"
#: 고치지 않은 사본의 시험을 기다리는 시간(초). 고친 사본은 그때 걸린 시간의 세 배까지 기다린다.
FIRST_LIMIT = 1800


@dataclass(frozen=True)
class Outcome:
    """시험을 한 번 돌린 결과. `unopened` 는 시험이 실패한 것이 아니라 파일이 아예 열리지 않은 것이다."""

    total: int
    failed: tuple[str, ...] = ()
    unopened: tuple[str, ...] = ()


def never_opened(case: ElementTree.Element) -> bool:
    """기록의 한 칸이 시험 하나가 아니라 통째로 열리지 않은 시험 파일인지."""
    error = case.find("error")
    return case.get("name", "").endswith(".test.ts") or (error is not None and error.get("message") == "collection failure")


def read_report(path: Path) -> Outcome:
    """시험 도구가 남긴 기록(JUnit)을 읽는다. 기록이 없으면 시험을 시작하지도 못한 것이다."""
    if not path.exists():
        return Outcome(0, unopened=("시험을 시작하지 못함",))
    cases = list(ElementTree.parse(path).iter("testcase"))
    bad = [case for case in cases if case.find("failure") is not None or case.find("error") is not None]
    names = {closed: tuple(case.get("name", "") for case in bad if never_opened(case) == closed) for closed in (False, True)}
    return Outcome(len(cases), names[False], names[True])


def verdict(got: Outcome) -> tuple[str, str]:
    """(잡음 · 안 열림 · 놓침, 덧붙일 말)"""
    if got.failed:
        return CAUGHT, f"{len(got.failed)}개 빨개짐 · " + " / ".join(name[:60] for name in got.failed[:2])
    if got.unopened:
        return UNOPENED, " / ".join(got.unopened[:2])
    return MISSED, f"시험 {got.total}개가 모두 초록"


def command(language: str, tests: list[str], report: Path) -> list[str]:
    """그 언어의 시험을 돌려 `report` 에 기록을 남기는 명령."""
    if language == ".py":
        return [sys.executable, "-X", "utf8", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", f"--junitxml={report}", *tests]
    return ["node", str(ROOT / "node_modules/vitest/vitest.mjs"), "run", "--reporter=junit", f"--outputFile={report}", *tests]


@dataclass
class Rig:
    """코드 사본 여럿과 거기서 돌릴 시험. 사본을 하나씩 빌려 한 곳을 고치고, 시험을 돌린 뒤 되돌려 놓는다."""

    copies: Queue[Path]
    tests: dict[str, list[str]]
    env: dict[str, str]
    limits: dict[str, float] = field(default_factory=dict)

    def run(self, copy: Path, language: str) -> Outcome:
        report = copy / "wrong_copies_report.xml"
        report.unlink(missing_ok=True)
        try:
            subprocess.run(command(language, self.tests[language], report), cwd=copy, env=self.env, capture_output=True, check=False,
                           timeout=self.limits.get(language, FIRST_LIMIT))
        except subprocess.TimeoutExpired:
            return Outcome(0, failed=("끝나지 않아 멈춤",))
        return read_report(report)

    def check_right(self, language: str) -> str:
        """고치지 않은 사본에서 시험이 모두 초록이면 빈 글, 아니면 까닭."""
        copy, began = self.copies.get(), time.monotonic()
        got = self.run(copy, language)
        self.copies.put(copy)
        self.limits[language] = 3 * (time.monotonic() - began) + 30
        print(f"고치지 않은 사본: {language} 시험 {got.total}개 · 실패 {len(got.failed) + len(got.unopened)}개", flush=True)
        return "" if got.total and not got.failed and not got.unopened else f"고치지 않은 사본부터 빨갛습니다: {verdict(got)}"

    def attempt(self, wrong: Wrong) -> tuple[str, str]:
        """한 곳을 고치고 시험을 돌린다. (판정, 덧붙일 말)"""
        copy = self.copies.get()
        path = copy / wrong.file
        right = path.read_bytes()
        try:
            path.write_bytes(wrong.applied(right.decode("utf-8").replace("\r\n", "\n")).encode("utf-8"))
            return verdict(self.run(copy, path.suffix))
        except LookupError as err:
            return LOST, str(err)
        finally:
            path.write_bytes(right)
            self.copies.put(copy)


@contextlib.contextmanager
def code_copies(count: int) -> Iterator[Queue[Path]]:
    """저장소에 올라갈 파일과 빌드한 화면 파일을 담은 사본을 만들고, 끝나면 지운다."""
    listing = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, check=True)
    names = [name for name in listing.stdout.decode("utf-8").split("\0") if (ROOT / name).is_file()]
    COPIES.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=COPIES, ignore_cleanup_errors=True) as folder:
        copies: Queue[Path] = Queue()
        for n in range(count):
            copy = Path(folder, str(n))
            for name in names:
                (copy / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / name, copy / name)
            if (ROOT / "static/dist").is_dir():
                shutil.copytree(ROOT / "static/dist", copy / "static/dist", dirs_exist_ok=True)
            copies.put(copy)
        yield copies


def load(path: Path) -> list[Wrong]:
    """목록을 읽는다. 없는 파일이 적혀 있으면 LookupError."""
    wrongs = [Wrong(**one) for one in json.loads(path.read_text(encoding="utf-8"))]
    if lost := sorted({wrong.file for wrong in wrongs if not (ROOT / wrong.file).is_file()}):
        raise LookupError(f"목록에 없는 파일이 적혀 있습니다: {', '.join(lost)}")
    return wrongs


def picked(wrongs: list[Wrong], only: str, part: str) -> list[Wrong]:
    """이름이 `only`(정규식)에 맞는 것 가운데 `part`(몇째/몇 몫)의 것."""
    nth, count = map(int, part.split("/"))
    return [wrong for wrong in wrongs if re.search(only, wrong.name)][nth - 1::count]


def try_all(rig: Rig, wrongs: list[Wrong], jobs: int) -> int:
    """한 곳씩 고쳐 돌리며 찍고, 놓친 것과 못 찾은 것을 끝에 모아 다시 보인다."""
    counts, again = Counter(), []
    with ThreadPoolExecutor(jobs) as pool:
        for wrong, (said, more) in zip(wrongs, pool.map(rig.attempt, wrongs)):
            print(f"{said:<4} {wrong.name} · {more}", flush=True)
            counts[said] += 1
            if said in (MISSED, LOST):
                again.append(f"{said:<4} {wrong.name}\n     - {wrong.old.strip()[:200]}\n     + {wrong.new.strip()[:200]}")
    if again:
        print("\n다시 볼 것\n" + "\n".join(again))
    print("\n" + " · ".join(f"{said} {counts[said]}" for said in (CAUGHT, MISSED, UNOPENED, LOST)))
    return int(bool(again))


def make(path: Path, files: list[str]) -> int:
    """Python 파일들에서 틀리게 바꿀 곳을 찾아 목록을 만든다."""
    wrongs = [wrong for file in files for wrong in wrongs_in(file, (ROOT / file).read_text(encoding="utf-8"))]
    path.write_text(json.dumps([asdict(wrong) for wrong in wrongs], ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"틀리게 바꿀 곳 {len(wrongs)}개를 {path} 에 적었습니다")
    return 0


def run(args: argparse.Namespace) -> int:
    """목록대로 돌린다. 고치지 않은 사본이 초록일 때만 시작한다."""
    wrongs = picked(load(args.list), args.only, args.part)
    languages = sorted({Path(wrong.file).suffix for wrong in wrongs})
    usual = {".py": listed(read_list(str(LISTS / profile_of(args.area).tests))), ".ts": [f"tests/frontend/{args.area}"]}
    env = {**environments([args.area])["새 코드"], "PYTHONDONTWRITEBYTECODE": "1"}
    with code_copies(args.jobs) as copies:
        rig = Rig(copies, {language: args.tests or usual[language] for language in languages}, env)
        for language in languages:
            if why := rig.check_right(language):
                raise LookupError(why)
        return try_all(rig, wrongs, args.jobs)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    kinds = ap.add_subparsers(dest="kind", required=True)
    maker = kinds.add_parser("make", help="Python 파일에서 목록을 만든다")
    maker.add_argument("list", type=Path)
    maker.add_argument("files", nargs="+")
    runner = kinds.add_parser("try", help="목록대로 고쳐 가며 시험을 돌린다")
    runner.add_argument("list", type=Path)
    runner.add_argument("--area", required=True, help="이 구역을 새 코드로 켜고 돌린다")
    runner.add_argument("--tests", nargs="+", default=[], help="돌릴 시험. 비우면 그 구역의 모두")
    runner.add_argument("--only", default="", help="이름이 이 정규식에 맞는 것만")
    runner.add_argument("--part", default="1/1", help="나눠 돌릴 때 몇째 몫인지(1/4)")
    runner.add_argument("--jobs", type=int, default=2, help="함께 돌릴 사본의 수")
    args = ap.parse_args(argv)
    try:
        return make(args.list, args.files) if args.kind == "make" else run(args)
    except LookupError as err:
        print(err)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
