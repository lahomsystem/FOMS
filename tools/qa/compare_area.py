"""한 구역의 옛 코드와 새 코드를 GitHub 에서 견주고, 갈래마다 한 줄로 답한다.

    python -X utf8 tools/qa/compare_area.py completion <새 코드 폴더> [api|screens|behave|all] [--only 'api-*,behave-pc'] [--out <결과 폴더>]
    python -X utf8 tools/qa/compare_area.py completion . all --here 3      GitHub 로 보내지 않고 이 컴퓨터에서 셋씩 돌린다

무엇을 견줄지는 `tools/qa/profiles/<구역>.py` 에 있다. 옛 코드와 새 코드는 같은 폴더에 있고 구역 스위치(FOMS_NEW_AREAS)로 가른다.
**폴더의 지금 모습이 공개 저장소의 임시 가지에 올라간다. `remote_run/run.py` 맨 위를 먼저 읽는다.**
작업 폴더는 받지 않는다. 커밋한 뒤 `git clone --shared <작업 폴더> <임시 폴더>` 로 뜬 사본을 준다.
`--here` 는 아무것도 올리지 않아서 작업 폴더도 받는다. 대신 도는 동안 그 폴더의 파일을 고치지 않는다. 클라우드 세션이 쓴다.
    api       같은 요청을 보내 답 · 저장한 것 · 밖으로 나간 일을 견준다
    screens   화면을 열고 눌러 규칙 · 모양 · 글을 견준다. 갈래 이름 끝에 크기가 붙는다
              셸로 갈아 끼우는 화면이면 떠난 뒤 다른 탭의 모양을 보는 `screens-leave-<크기>` 와, 다른 탭에서 들어온
              구역 화면의 모양을 보는 `screens-enter-<크기>` 가 저절로 더해진다. 장면 목록에 눌러야 나오는 화면이 있으면,
              다른 탭을 모두 거쳐 들어온 뒤에 누르는 `screens-through-<이름>-<크기>` 도 더해진다
    behave    차례로 눌러 가며 화면에 남은 것과 보낸 요청을 견준다. 본 것이 거의 없는 '빈 장면'도 다름으로 친다
갈래마다 '같음 · 다름 N · 못 돎' 과 다른 까닭을 찍는다. 무엇이 다른지는 <결과 폴더>/<갈래>/run.log 에 있다. 까닭은 이렇게 읽는다.
    화면 HTML      답이 HTML 인 주소의 뼈대(태그와 속성)나 글이 다르다. 까닭을 끝까지 찾는다. 클래스와 싣는 파일만 다른 화면은
                   '같음 … 뼈대와 글' 로 적고 넘긴다. 모양이 같은지는 screens 와 behave 만 안다.
                   그래서 화면 주소는 장면 목록에도 모두 적는다
    SQL 횟수       새 코드가 DB 를 더 많이 부른 주소. 답이 달라도 따로 센다. 줄어든 것은 run.log 에 `SQL 17->15` 로만 남는다
    CSS 규칙만     규칙은 달라도 요소마다 잰 모양은 모두 같다. 눈에 보이는 화면은 같다
    둘 다 못 누름  옛 화면에도 그 크기에는 없거나 가려진 단추. 새 코드 탓은 아니지만 견주지 못한 장면이다
    움직임 · 인쇄 · 크기 바꿈 · 어두운 화면  평소 모양은 같은데 그때만 다르다. 움직임은 animation · transition · scroll-behavior 의 값이다
    한쪽만 새 문서  셸로 다른 탭에 갈 때 한쪽만 화면을 갈아 끼우지 못하고 새 문서를 열었다
    내용           위의 어느 것도 아닌 다름(API 의 답 · 내려받은 파일 · 상태 · 머리글 · 화면의 글). 까닭을 끝까지 찾는다
종료 코드: 0 모두 같음 · 1 다르거나 못 돈 갈래가 있음 · 2 표에 없는 구역이나 갈래, 또는 작업 폴더를 줌.
"""
from __future__ import annotations

import argparse
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from fnmatch import fnmatch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from tools.qa.area_profiles import DAY, SIZES, AreaProfile, profile_of  # noqa: E402
from tools.qa.before_after import read_list  # noqa: E402
from tools.qa.fixtures import WHOLE_RECORDS_ENV  # noqa: E402
from tools.qa.leaving import leaving_scenes, through_scenes  # noqa: E402
from tools.qa.remote_run.run import Job, Result, default_out, run_remote, snapshot  # noqa: E402
from tools.qa.states import STATES  # noqa: E402

URLS = Path(__file__).resolve().parent / "urls"
KINDS = ("api", "screens", "behave")
SAME, DIFFERENT, BROKEN = "같음", "다름", "못 돎"
#: 견주기 도구가 줄머리에 쓰는 판정. 첫째만 통과다.
VERDICTS = (SAME, DIFFERENT, "빈 장면", "멈춤")
#: 답이나 장면의 판정과 따로 적는 것. 다름으로 세지만 견준 장면의 수에는 넣지 않는다.
BESIDES = ("SQL ", "저장된 줄 ", "DB ", "밖으로 나간 일 ", "새 코드가 ")
#: 다른 까닭을 찾을 꼴. 위에서부터 처음 맞는 것 하나로 센다.
REASONS = (
    ("DB", r"^다름 DB "), ("밖으로 나간 일", r"^다름 밖으로 "), ("새 코드가 안 돎", r"^다름 새 코드가 "),
    ("저장한 것", r"^다름 저장된 줄 "), ("SQL 횟수", r"^다름 SQL "), ("화면 HTML", r"^다름 \d+ HTML "),
    ("한쪽만 못 누름", "누르지 못함.* 화면 눌림"), ("둘 다 못 누름", "누르지 못함"),
    ("보낸 요청", r"\n +보낸 요청 [-+] "),
    ("요소", r"요소 수 |요소 [\d,]+ 가운데 [1-9]"),
    ("움직임", r"움직임 [\d,]+ 다름"),
    *((name, rf"{name} [\d,]+ 다름") for name in STATES),
    ("한쪽만 새 문서", "한쪽만 새 문서로 열림"),
    ("CSS 규칙만", r"요소 [\d,]+ 가운데 0 다름 · 규칙 "),
)
#: 한꺼번에 보내면 같은 폴더의 git 이 서로 막는다. 하나를 보내고 쉬는 시간(초).
APART = 2


def command(tool: str, area: str, profile: AreaProfile, clock: str, *more: str) -> str:
    """옛 코드와 새 코드를 한 폴더에서 스위치로 갈라 견주는 명령."""
    return shlex.join(["python", "-u", "-X", "utf8", "-W", "ignore", *shlex.split(tool), "--old", ".", "--new", ".", "--data", profile.fixture,
                       "--as", "admin", "--clock", clock, "--new-env", f"FOMS_NEW_AREAS={area}", "--must-run", f"foms/areas/{area}", *more])


def presses_something(urls: str) -> bool:
    """그 장면 목록에 셸로 들어온 뒤 눌러 볼 줄이 있는가. 목록이 없는 것은 그 목록을 쓰는 갈래가 알린다."""
    listed = URLS / urls
    return listed.exists() and bool(through_scenes(read_list(str(listed))))


def jobs(area: str, profile: AreaProfile) -> dict[str, Job]:
    """표에 적힌 견주기를 GitHub 로 보낼 일로 바꾼다. {갈래 이름: 일}"""
    out: dict[str, Job] = {}

    def add(name: str, words: str, env: tuple[str, ...] = (), pg: bool = False) -> None:
        out[name] = Job(f"{area.replace('_', '-')}-{name}", words, env, pg)

    for run in profile.api:
        flags = [*(["--phone"] if run.phone else []), *(["--db", "pg"] if run.pg else [])]
        add(f"api-{run.name}", command("tools/qa/before_after.py", area, profile, run.clock, "--urls", f"tools/qa/urls/{run.urls}", *flags),
            run.env, run.pg)
    for run in profile.screens:
        left_out = [word for selector in run.without for word in ("--without", selector)]
        for size in run.sizes:
            add(f"screens-{run.name}-{size}", command("tools/qa/same_styles.py", area, profile, run.clock, "--sizes", size, "--show", "40",
                                                      "--urls", f"tools/qa/urls/{run.urls}", *left_out), run.env)
    dropped = {*profile.left_behind, *(one for run in profile.screens for one in run.without)}
    gone = [word for selector in sorted(dropped) for word in ("--without", selector)]
    for way in ("leave", "enter") if leaving_scenes(profile.page) else ():
        for size in SIZES:
            add(f"screens-{way}-{size}", command("tools/qa/same_styles.py", area, profile, DAY, "--sizes", size, "--show", "40",
                                                 f"--{way}", profile.page, *gone),
                (f"{WHOLE_RECORDS_ENV}=1",))
    for run in profile.screens:
        for size in run.sizes if presses_something(run.urls) else ():
            add(f"screens-through-{run.name}-{size}", command("tools/qa/same_styles.py", area, profile, run.clock, "--sizes", size, "--show", "40",
                                                              "--through", f"tools/qa/urls/{run.urls}", *gone),
                (*run.env, f"{WHOLE_RECORDS_ENV}=1"))
    for run in profile.behave:
        only = ["--only", ",".join(run.only)] if run.only else []
        add(f"behave-{run.name}", command(f"tools/qa/same_actions.py {run.script}", area, profile, run.clock, "--show", "25", *only), run.env)
    return out


def chosen(all_jobs: dict[str, Job], kind: str, only: str) -> list[Job]:
    """고른 갈래만. 하나도 없으면 있는 이름을 적어 LookupError."""
    shapes = only.split(",") if only else ["*"]
    kinds = KINDS if kind == "all" else (kind,)
    found = [job for name, job in all_jobs.items() if name.startswith(kinds) and any(fnmatch(name, shape) for shape in shapes)]
    if not found:
        raise LookupError(f"견줄 갈래가 없습니다. 있는 것: {', '.join(all_jobs) or '없음'}")
    return found


def findings(lines: list[str]) -> list[str]:
    """출력에서 견준 것 하나마다, 판정 줄과 거기 딸린 줄을 묶는다."""
    out: list[str] = []
    for line in lines:
        if line.startswith(VERDICTS):
            out.append(line)
        elif out and line.startswith("     "):
            out[-1] += "\n" + line
    return out


def reason(finding: str) -> str:
    """다른 까닭을 한 낱말로. 같으면 빈 글."""
    verdict = next(word for word in VERDICTS if finding.startswith(word))
    if verdict == SAME:
        return ""
    found = next((name for name, shape in REASONS if re.search(shape, finding)), "내용")
    return found if verdict == DIFFERENT else verdict


def judge(code: int, lines: list[str]) -> tuple[str, str]:
    """(같음 · 다름 · 못 돎, 까닭). 종료 코드와 줄이 함께 맞아야 같다고 한다."""
    found = findings(lines)
    scenes = [one for one in found if not one.split(" ", 1)[1].startswith(BESIDES)]
    why = Counter(filter(None, map(reason, found)))
    again = sum("번째에 같아짐" in one for one in scenes)
    seen = f"견줌 {len(scenes)}" + (f" · 다시 해서 같아짐 {again}" if again else "")
    if not scenes or (code and not why):
        return BROKEN, f"종료 코드 {code} · " + " ".join(lines[-4:])[:200]
    if why:
        return f"{DIFFERENT} {why.total()}", f"{seen} · " + " · ".join(f"{name} {n}" for name, n in why.most_common())
    return SAME, seen


def report(name: str, result: Result) -> str:
    """한 갈래의 결과를 찍고 판정을 돌려준다."""
    verdict, why = judge(result.code, result.lines)
    print(f"{verdict:<8} {name:<40} {why} · {result.minutes:.0f}분 · {result.url}", flush=True)
    return verdict


def run_here(job: Job, code: Path, out: Path) -> Result:
    """일 하나를 이 컴퓨터에서 돌리고 출력을 `out/<이름>/run.log` 에 모은다."""
    place = out / job.name
    shutil.rmtree(place, ignore_errors=True)
    place.mkdir(parents=True)
    log, began = place / "run.log", time.monotonic()
    _, *words = shlex.split(job.command)
    with log.open("wb") as file:
        done = subprocess.run([sys.executable, *words], cwd=code, env={**os.environ, **dict(pair.split("=", 1) for pair in job.env)},
                              stdout=file, stderr=subprocess.STDOUT, check=False)
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
    return Result(done.returncode, lines, (time.monotonic() - began) / 60, str(log), place)


def compare(work: list[Job], run: Callable[[Job], Result], at_once: int) -> list[str]:
    """갈래를 `at_once` 개씩 돌리고, 끝나는 대로 한 줄씩 찍어 판정을 모은다."""
    verdicts = []
    with ThreadPoolExecutor(at_once) as pool:
        sent = {}
        for job in work:
            sent[pool.submit(run, job)] = job.name
            time.sleep(APART)
        for future in as_completed(sent):
            try:
                verdicts.append(report(sent[future], future.result()))
            except RuntimeError as err:
                print(f"{BROKEN:<8} {sent[future]:<40} {err}", flush=True)
                verdicts.append(BROKEN)
    return verdicts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("area", metavar="구역")
    ap.add_argument("code", type=Path, metavar="새 코드 폴더")
    ap.add_argument("kind", nargs="?", default="all", choices=(*KINDS, "all"))
    ap.add_argument("--only", default="", metavar="갈래", help="돌릴 갈래(쉼표로 여럿, * 는 아무 글)")
    ap.add_argument("--out", type=Path, metavar="폴더", help="결과를 모을 곳. 기본은 이 PC 의 임시 폴더 아래")
    ap.add_argument("--here", type=int, default=0, metavar="N", help="GitHub 로 보내지 않고 이 컴퓨터에서 N개씩 돌린다")
    args = ap.parse_args(argv)
    code = args.code.resolve()
    out = args.out or default_out(code)
    try:
        work = chosen(jobs(args.area, profile_of(args.area)), args.kind, args.only)
        tree = "" if args.here else snapshot(code)
    except (LookupError, RuntimeError) as err:
        print(err)
        return 2
    if args.here:
        verdicts = compare(work, lambda job: run_here(job, code, out), args.here)
    else:
        verdicts = compare(work, lambda job: run_remote(job, code, out, tree), len(work))
    same = verdicts.count(SAME)
    broken = verdicts.count(BROKEN)
    print(f"\n갈래 {len(verdicts)} · 같음 {same} · 다름 {len(verdicts) - same - broken} · 못 돎 {broken} · 자세한 것은 {out}")
    return 0 if same == len(verdicts) else 1


if __name__ == "__main__":
    raise SystemExit(main())
