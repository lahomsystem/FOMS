"""배포할 때 쓰는 도구 모음. 모두 조회만 하고 서버를 바꾸지 않는다.

    python tools/ops/release_watch.py --target production points --save var/before.json    # 배포 전: 되돌아갈 배포 저장
    python tools/ops/release_watch.py --target production ci <커밋>                        # 배포 전: 자동 검사가 끝날 때까지 기다리기
    python tools/ops/release_watch.py --target production watch <커밋>                     # 배포 중: 네 서비스와 화면 지켜보기
    python tools/ops/release_watch.py --target production check --file /static/새파일.js    # 배포 뒤: 화면 · 파일 · 로그 확인
    python tools/ops/release_watch.py --target production night-job                        # 다음 날 아침: 밤 작업 확인
    python tools/ops/release_watch.py --target production night-areas                      # 구역을 켜기 전: 며칠 밤 내리 같았는지

var/ 는 git 이 무시하는 폴더다. 되돌리기는 서버를 바꾸는 일이라 따로 있다: tools/ops/release_rollback.py
종료 코드: 0 이상 없음 · 1 문제 있음 · 2 조회하지 못했거나 명령을 잘못 적음 · 3 gh 를 쓸 수 없음 · 4 아직 끝나지 않음.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.ops.railway_api import TARGETS, RailwayError  # noqa: E402
from tools.ops.release_ci import wait_for_checks  # noqa: E402
from tools.ops.release_common import print_korean  # noqa: E402
from tools.ops.release_logs import check_logs, night_areas, night_job  # noqa: E402
from tools.ops.release_pages import check_files_on_every_server, check_pages  # noqa: E402
from tools.ops.release_points import points  # noqa: E402
from tools.ops.release_rollout import watch  # noqa: E402


def check(target: str, files: list[str]) -> int:
    """배포한 뒤에 확인할 것을 차례로 본다. 앞에서 문제가 나와도 끝까지 본다."""
    results = [check_pages(target)]
    if files:
        results.append(check_files_on_every_server(target, files))
    results.append(check_logs(target))
    print("성공: 이상 없다." if all(results) else "실패: 위에 문제가 있다.")
    return 0 if all(results) else 1


def _commit(said: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{7,40}", said):
        raise argparse.ArgumentTypeError(f"커밋 번호가 아니다: {said}")
    return said


def _static_file(said: str) -> str:
    """Git Bash 는 '/static/…' 을 'C:/Program Files/Git/static/…' 으로 바꿔 넘긴다. 원래대로 되돌린다."""
    _before, found, path = said.replace("\\", "/").partition("static/")
    if not found:
        raise argparse.ArgumentTypeError(f"/static/ 아래 파일이 아니다: {said}")
    return f"/static/{path}"


def _parser() -> argparse.ArgumentParser:
    # --target 은 하위 명령 앞에 적어도 되고 뒤에 적어도 된다.
    place = argparse.ArgumentParser(add_help=False)
    place.add_argument("--target", choices=sorted(TARGETS), default=argparse.SUPPRESS, help="확인할 서버. 꼭 적는다")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, parents=[place],
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="명령")

    def add(name: str, told: str) -> argparse.ArgumentParser:
        return commands.add_parser(name, help=told, description=told, parents=[place])

    add("points", "지금 돌고 있는 배포와, 되돌릴 수 있는지").add_argument(
        "--save", type=Path, metavar="파일", help="되돌릴 때 쓸 수 있게 저장할 파일",
    )
    watching = add("watch", "네 서비스가 그 커밋으로 바뀔 때까지 지켜보면서 화면을 5초마다 호출해 본다")
    watching.add_argument("commit", type=_commit, metavar="커밋")
    watching.add_argument("--minutes", type=float, default=25, metavar="분", help="길어야 몇 분 볼지(기본 25)")
    add("check", "화면과 파일 · 배포 직전 검사 · 새로 생긴 오류를 확인한다").add_argument(
        "--file", action="append", type=_static_file, default=[], metavar="/static/…",
        help="여러 번 호출해 어느 서버에서나 나오는지 확인할 새 파일. 여러 개면 --file 을 여러 번 적는다",
    )
    add("night-job", "새벽 2시 밤 작업이 지금 버전으로 끝났는지 확인한다")
    add("night-areas", "새벽마다 옛 화면과 새 화면을 견준 결과로, 구역마다 며칠 밤 내리 같았는지 센다")
    checks = add("ci", "그 커밋의 자동 검사가 모두 끝날 때까지 기다린다")
    checks.add_argument("commit", type=_commit, metavar="커밋")
    checks.add_argument("--least", type=int, default=4, metavar="개수", help="검사가 적어도 몇 개 있어야 하는지(기본 4)")
    checks.add_argument("--minutes", type=float, default=40, metavar="분", help="길어야 몇 분 기다릴지(기본 40)")
    return parser


def main(argv: list[str] | None = None) -> int:
    """명령줄에서 실행할 때 시작하는 곳."""
    parser = _parser()
    args = parser.parse_args(argv)
    if "target" not in args:
        parser.error("--target staging 이나 --target production 을 꼭 적는다")
    try:
        if args.command == "points":
            return points(args.target, args.save)
        if args.command == "watch":
            return watch(args.target, args.commit, args.minutes)
        if args.command == "check":
            return check(args.target, args.file)
        if args.command == "night-job":
            return night_job(args.target)
        if args.command == "night-areas":
            return night_areas(args.target)
        return wait_for_checks(args.commit, args.least, args.minutes)
    except RailwayError as exc:
        print(f"Railway 를 조회하지 못했다: {exc}")
        return 2


if __name__ == "__main__":
    print_korean()
    raise SystemExit(main())
