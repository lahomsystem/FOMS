"""저장해 둔 배포로 되돌린다. 배포한 뒤에 문제가 생겼을 때 쓴다.

    python tools/ops/release_rollback.py --target production all --points var/before.json               # 무엇을 할지만 보여 준다
    python tools/ops/release_rollback.py --target production web WORKER --points var/before.json --yes  # 실제로 되돌린다

되돌아갈 배포는 새로 배포하기 전에 ``release_watch.py --target production points --save var/before.json`` 으로 저장해 둔다.
명령은 서비스마다 한 번만 보내고, 응답이 없어도 다시 보내지 않는다. 이 파일을 실행할 때마다 안전 장치가 먼저 묻는다.
되돌리기 전후에 확인할 것은 docs/plans/2026-12-22-clean-code-plan.md 의 '되돌리는 차례'에 있다.
종료 코드: 0 이상 없음 · 1 되돌릴 수 없거나 응답을 받지 못함 · 2 Railway 를 조회하지 못함(아무것도 보내지 않음).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import NamedTuple

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.ops.railway_api import (  # noqa: E402
    IN_FLIGHT, LIVE, TARGETS, RailwayError, commit_of, deployment, graphql, is_rollback,
)
from tools.ops.release_common import TRIES, Service, korean_time, list_services, print_korean, recent  # noqa: E402

# 안전 장치(tools/harness/guard_policy.py)는 실행하는 파일만 읽고, 그 안에 Railway 주소(backboard.railway.com)와 바꾸는
# 명령이 함께 있을 때만 실행 전에 묻는다. 되돌리기는 꼭 확인을 받고 해야 하므로, 따로 실행하는 파일로 두고 주소를 여기에도 적는다.
_ROLLBACK = "mutation($id: String!) { deploymentRollback(id: $id) }"


class Step(NamedTuple):
    """서비스 하나에서 할 일."""

    name: str
    told: str  # 보여 줄 설명
    possible: bool = False
    deployment: str = ""  # 되돌아갈 배포. 이미 그 버전으로 돌고 있으면 비어 있다


def rollback(target: str, names: list[str], points: dict[str, dict], send: bool) -> int:
    """저장해 둔 배포로 되돌린다. ``send`` 가 거짓이면 할 일만 보여 준다. 하나라도 되돌릴 수 없으면 아무것도 보내지 않는다."""
    print(f"되돌릴 서비스 ({target})")
    steps = []
    for service in _choose(names, list_services(target)):
        steps.append(_plan(target, service, points.get(service.name)))
        print(f"  {service.name:<10} {steps[-1].told}")
    if not all(step.possible for step in steps):
        print("되돌릴 수 없는 서비스가 있어 아무것도 보내지 않았다. 나머지만 되돌리려면 그 서비스 이름만 적는다.")
        return 1
    if not send:
        print("아직 아무것도 보내지 않았다. 이대로 되돌리려면 --yes 를 붙인다.")
        return 0
    accepted = [_send(step) for step in steps if step.deployment]
    print("네 서비스를 모두 되돌렸으면 release_watch.py 의 watch <되돌아간 커밋> 으로 지켜본다. 일부만 되돌렸으면 points 로 확인한다.")
    return 0 if all(accepted) else 1


def _choose(names: list[str], services: list[Service]) -> list[Service]:
    """이름으로 고른 서비스. 같은 서비스를 두 번 적어도 한 번만 고른다."""
    if "all" in names:
        return services
    by_name = {name: service for service in services for name in (service.key, service.name.lower())}
    unknown = [name for name in names if name.lower() not in by_name]
    if unknown:
        known = ", ".join(service.name for service in services)
        raise SystemExit(f"그런 서비스는 없다: {', '.join(unknown)} (쓸 수 있는 이름: {known}, all)")
    return list(dict.fromkeys(by_name[name.lower()] for name in names))


def _plan(target: str, service: Service, point: dict | None) -> Step:
    """그 서비스를 되돌릴 수 있는지 Railway 에서 확인하고, 할 일을 정한다."""
    if not point:
        return Step(service.name, "저장해 둔 배포가 없다")
    found = deployment(point["deployment"], tries=TRIES)
    if (found["environmentId"], found["serviceId"]) != (TARGETS[target].environment, service.id):
        return Step(service.name, f"저장해 둔 배포가 {target} 의 {service.name} 배포가 아니다")
    if not found["canRollback"]:
        return Step(service.name, "Railway 가 이 배포로는 되돌릴 수 없다고 한다")
    commit = commit_of(found)
    rows = recent(target, service, 20)
    now = next((row for row in rows if row["status"] in LIVE or row["status"] in IN_FLIGHT), {})
    # 되돌리면 같은 커밋으로 새 배포가 생긴다. 응답을 못 받아 다시 실행했을 때 두 번 되돌리지 않게 그 배포도 알아본다.
    if now.get("id") == found["id"] or (is_rollback(now) and commit_of(now) == commit):
        return Step(service.name, f"이미 {commit[:9]} 이다({now['status']}). 보낼 것이 없다", possible=True)
    told = f"{commit[:9]} (배포한 때 {korean_time(found['createdAt']):%m-%d %H:%M})로 되돌린다"
    if now:
        told += f". 지금은 {commit_of(now)[:9]} {now['status']}"
    return Step(service.name, told, possible=True, deployment=found["id"])


def _send(step: Step) -> bool:
    """되돌리기 명령을 한 번 보낸다. Railway 가 받았으면 참."""
    try:
        accepted = bool(graphql(_ROLLBACK, {"id": step.deployment})["deploymentRollback"])
    except RailwayError as exc:
        print(f"  {step.name}: 응답을 받지 못했다({exc}). 이미 실행됐을 수 있으니 다시 보내지 말고 points 로 먼저 확인한다.")
        return False
    print(f"  {step.name}: {'되돌리기 명령을 보냈다' if accepted else 'Railway 가 되돌리기 명령을 받아들이지 않았다'}")
    return accepted


def _read_points(path: str) -> dict[str, dict]:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise argparse.ArgumentTypeError(f"파일을 읽지 못했다: {path} ({type(exc).__name__})") from exc


def main(argv: list[str] | None = None) -> int:
    """명령줄에서 실행할 때 시작하는 곳."""
    # 옵션을 줄여 쓴 --y 가 --yes 로 읽혀 실제로 되돌려 버리는 일이 없게 한다.
    parser = argparse.ArgumentParser(description="저장해 둔 배포로 되돌립니다.", allow_abbrev=False)
    parser.add_argument("--target", choices=sorted(TARGETS), required=True, help="되돌릴 서버. 꼭 적는다")
    parser.add_argument("services", nargs="+", metavar="서비스", help="web · WORKER · SIDEFX · FOMS-cron 가운데 하나 이상, 또는 all")
    parser.add_argument("--points", type=_read_points, required=True, metavar="파일", help="points --save 로 저장해 둔 파일")
    parser.add_argument("--yes", action="store_true", help="실제로 되돌린다. 없으면 무엇을 할지만 보여 준다")
    args = parser.parse_args(argv)
    try:
        return rollback(args.target, args.services, args.points, send=args.yes)
    except RailwayError as exc:
        print(f"Railway 를 조회하지 못해 아무것도 보내지 않았다: {exc}")
        return 2


if __name__ == "__main__":
    print_korean()
    raise SystemExit(main())
