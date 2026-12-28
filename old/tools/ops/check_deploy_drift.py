"""머지됐는데 Railway 가 배포하지 않은 커밋을 찾는다 (읽기 전용).

2026-09-22 사건: PR #414 가 07:32:19Z 에 production 에 머지됐는데 Railway 가 배포를
만들지 않았다. 바로 앞(#412, 06:05)과 바로 뒤(#415, 07:45)는 2초 만에 배포됐고,
머지 커밋에 ``railway-app`` 체크수트도 생겼다 — **GitHub 은 이벤트를 보냈고 Railway 가
그 한 건을 흘렸다.** 저장소에는 아무 신호도 남지 않는다. CI 는 green 이고, 브랜치는
올라갔고, 아무도 실패를 보지 않는다. 그래서 1시간 13분 동안 운영이 옛 코드로 돌았다.

이 도구는 **브랜치 머리와 Railway 가 실제로 배포한 커밋을 대조**한다. 그 둘이 갈라져
있으면 누락이다. `ci_watch.py` 가 "CI 가 초록인가"를 보는 자리라면, 이 도구는
"그래서 그게 서버에 올라갔는가"를 본다 — 서로 다른 질문이고, 이번 건은 뒤엣것만 틀렸다.

읽기 전용이다. `railway link` 를 건드리지 않는다 — railway_api.py 의 표에 적힌 번호로 조회한다.

사용:
    python tools/ops/check_deploy_drift.py                 # 두 환경 모두
    python tools/ops/check_deploy_drift.py --target production
    python tools/ops/check_deploy_drift.py --json

종료 코드: 0=일치(또는 배포 진행 중) · 1=누락 발견 · 2=판정 불가(토큰·API·fetch 문제).
판정 불가를 0 으로 뭉개지 않는다 — 조용한 초록이 이번 사건의 본질이었다.

판정 전에 `git fetch origin deploy production` 을 한다(2026-11-02). 로컬 ref 가 낡으면
이미 더 새 배포로 덮인(REMOVED) 옛 머리를 "누락 — 0커밋 뒤"로 판정해, 50초 만에 끝난
운영 반영을 21분 헛기다리게 했다. 머리 배포가 REMOVED 여도 지금 LIVE 배포가 그 머리의
후손이면 일치다(설계서 docs/specs/2026-11-02-push-guard-effective-repo_SPEC.md F3).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.ops import railway_api  # noqa: E402
from tools.ops.railway_api import IN_FLIGHT, LIVE, RailwayError, commit_of  # noqa: E402


@dataclass(frozen=True)
class Target:
    label: str
    project: str
    git_ref: str


TARGETS: tuple[Target, ...] = (
    Target("production", "FOMS-PRODUCTION", "origin/production"),
    Target("staging", "FOMS-DEV", "origin/deploy"),
)


class Undetermined(RuntimeError):
    """판정 불가 — 초록으로 뭉개면 안 되는 상황."""


def _resolve(token: str, project_id: str, target: Target) -> tuple[str, str]:
    """(환경 번호, 웹 서비스 번호)."""
    railway = railway_api.TARGETS[target.label]
    services = railway_api.service_ids(project_id, token=token)
    name = railway.services["web"]
    if name not in services:
        raise Undetermined(f"{target.project} 에 서비스 '{name}' 가 없다 (있는 것: {sorted(services)})")
    return railway.environment, services[name]


def _deployments(
    token: str, project_id: str, environment_id: str, service_id: str
) -> list[dict[str, Any]]:
    return railway_api.deployments(project_id, environment_id, service_id, 20, token=token)


def _live_descendant(deployments: list[dict[str, Any]], head: str) -> str:
    """LIVE 배포 커밋이 head 의 후손(head 포함)이면 그 SHA, 아니면 빈 문자열."""
    for node in deployments:
        if (node.get("status") or "") not in LIVE:
            continue
        sha = commit_of(node)
        if not sha:
            continue
        proc = subprocess.run(
            ["git", "merge-base", "--is-ancestor", head, sha], capture_output=True, text=True
        )
        if proc.returncode == 0:
            return sha
    return ""


def _fetch(targets: list[Target]) -> None:
    """판정 전에 대상 브랜치를 받아 온다. 실패는 판정 불가(초록으로 뭉개지 않는다)."""
    branches = sorted({t.git_ref.split("/", 1)[1] for t in targets})
    try:
        proc = subprocess.run(
            ["git", "fetch", "-q", "origin", *branches],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise Undetermined(f"git fetch 실행 실패: {exc}") from exc
    if proc.returncode != 0:
        raise Undetermined(f"git fetch origin {' '.join(branches)} 실패: {proc.stderr.strip()[:200]}")


def _git(*args: str) -> str:
    proc = subprocess.run(
        ["git", *args], capture_output=True, text=True, encoding="utf-8", errors="replace"
    )
    if proc.returncode != 0:
        raise Undetermined(f"git {' '.join(args)} 실패: {proc.stderr.strip()[:200]}")
    return proc.stdout.strip()


@dataclass
class Result:
    label: str
    ok: bool
    undetermined: bool = False
    head: str = ""
    deployed: str = ""
    status: str = ""
    behind: int = 0
    missed: list[str] = field(default_factory=list)
    note: str = ""


def check(target: Target, token: str, project_ids: dict[str, str]) -> Result:
    project_id = project_ids[target.project]
    environment_id, service_id = _resolve(token, project_id, target)
    deployments = _deployments(token, project_id, environment_id, service_id)
    if not deployments:
        raise Undetermined(f"{target.label}: 배포 이력이 비어 있다")

    head = _git("rev-parse", target.git_ref)

    # 브랜치 머리가 배포 목록 어딘가에 있으면 Railway 는 그 커밋을 집었다.
    for node in deployments:
        if commit_of(node) == head:
            status = node.get("status") or "?"
            if status in LIVE or status in IN_FLIGHT:
                return Result(
                    target.label,
                    ok=True,
                    head=head,
                    deployed=head,
                    status=status,
                    note="배포 진행 중" if status in IN_FLIGHT else "",
                )
            newer = _live_descendant(deployments, head)
            if newer:
                return Result(
                    target.label, ok=True, head=head, deployed=newer, status="SUCCESS",
                    note=f"더 새 배포 {newer[:8]} 가 덮음",
                )
            break

    # 없으면 누락이다. 실제로 살아 있는 최신 배포와 견준다.
    live = next((n for n in deployments if (n.get("status") or "") in LIVE), deployments[0])
    live_sha = commit_of(live)
    behind = 0
    missed: list[str] = []
    if live_sha:
        try:
            behind = int(_git("rev-list", "--count", f"{live_sha}..{head}"))
            # 승격은 머지 커밋으로 들어오지만, deploy 는 직접 푸시가 많다.
            # 머지가 하나도 없으면 일반 커밋으로 떨어뜨린다(빈 목록이 제일 쓸모없다).
            missed = _git(
                "log", "--oneline", "--merges", "-5", f"{live_sha}..{head}"
            ).splitlines()
            if not missed:
                missed = _git("log", "--oneline", "-5", f"{live_sha}..{head}").splitlines()
        except Undetermined:
            # 배포된 커밋이 로컬에 없을 수 있다(fetch 가 뒤처짐). 그래도 누락 판정은 유효하다.
            behind = -1
    return Result(
        target.label,
        ok=False,
        head=head,
        deployed=live_sha,
        status=live.get("status") or "?",
        behind=behind,
        missed=missed,
        note=f"마지막 배포 {live.get('createdAt')}",
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--target", choices=[t.label for t in TARGETS], help="한 환경만 검사")
    parser.add_argument("--json", action="store_true", dest="as_json", help="JSON 출력")
    args = parser.parse_args(argv)

    targets = [t for t in TARGETS if not args.target or t.label == args.target]

    try:
        _fetch(targets)
        token = railway_api.read_token()
    except (Undetermined, RailwayError) as exc:
        print(f"[판정 불가] {exc}", file=sys.stderr)
        return 2

    project_ids = {t.project: railway_api.TARGETS[t.label].project for t in targets}
    results: list[Result] = []
    undetermined = False
    for target in targets:
        try:
            results.append(check(target, token, project_ids))
        except (Undetermined, RailwayError) as exc:
            undetermined = True
            results.append(Result(target.label, ok=False, undetermined=True, note=str(exc)))

    if args.as_json:
        print(json.dumps([r.__dict__ for r in results], ensure_ascii=False, indent=2))
    else:
        for r in results:
            if r.undetermined:
                print(f"[판정 불가] {r.label}: {r.note}")
                continue
            if r.ok:
                extra = f" ({r.note})" if r.note else ""
                print(f"[일치] {r.label}: {r.head[:8]} 배포됨 status={r.status}{extra}")
                continue
            behind = f"{r.behind}커밋" if r.behind >= 0 else "개수 불명(로컬에 없는 커밋)"
            print(f"[누락] {r.label}: 브랜치 {r.head[:8]} 인데 배포는 {r.deployed[:8] or '?'} — {behind} 뒤")
            if r.note:
                print(f"         {r.note}")
            for line in r.missed:
                print(f"         안 올라간 머지: {line}")
            print("         조치: Railway 대시보드에서 해당 커밋 배포, 또는 빈 커밋으로 재트리거")

    if undetermined:
        return 2
    return 0 if all(r.ok for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
