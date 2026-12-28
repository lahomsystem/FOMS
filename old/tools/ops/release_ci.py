"""커밋 하나의 GitHub 자동 검사가 모두 끝날 때까지 기다린다.

방금 푸시한 커밋은 검사가 하나씩 늦게 나타난다. 먼저 나타난 것만 보고 통과로 판단하지 않도록, 적어도 몇 개가 있어야 하는지 받는다.
"""

from __future__ import annotations

import json
import time

from tools.harness.ci_watch import all_completed, failures, gh_ready, resolve_ref, run_gh

LOOK_EVERY_SECONDS = 20


def wait_for_checks(commit: str, least: int, minutes: float) -> int:
    """모두 통과하면 0, 하나라도 실패하면 1, 커밋을 찾지 못하면 2, gh 를 쓸 수 없으면 3, 시간이 지나면 4."""
    ready, why = gh_ready()
    if not ready:
        print(why)
        return 3
    # gh 는 줄인 커밋 번호를 받으면 오류 없이 빈 목록을 준다. 그래서 40자로 바꿔 조회한다.
    sha = commit if len(commit) == 40 else resolve_ref(commit)
    if not sha:
        print(f"{commit} 을 이 저장소에서 찾지 못했다. git fetch 를 먼저 하거나 커밋 번호 40자를 모두 적는다.")
        return 2
    print(f"{sha[:9]} 의 자동 검사가 {least}개 이상 나타나 모두 끝날 때까지 기다린다. 길어야 {minutes:g}분")
    runs, shown, end = [], "", time.monotonic() + minutes * 60
    while True:
        runs = _list_checks(sha) or runs
        now = " · ".join(sorted(f"{run['workflowName']} {run['conclusion'] or run['status']}" for run in runs))
        if now != shown:
            print(time.strftime("%H:%M:%S"), now)
            shown = now
        is_done = len(runs) >= least and all_completed(runs)
        if is_done or time.monotonic() >= end:
            return _conclude(runs, least, is_done)
        time.sleep(LOOK_EVERY_SECONDS)


def _list_checks(sha: str) -> list[dict]:
    """그 커밋의 자동 검사 목록. 조회하지 못했으면 이유를 보여 주고 빈 목록을 돌려준다. 다음 차례에 다시 조회한다."""
    code, out, error = run_gh(
        ["run", "list", "--commit", sha, "--limit", "50", "--json", "databaseId,status,conclusion,workflowName"]
    )
    if code != 0:
        print(time.strftime("%H:%M:%S"), f"GitHub 를 조회하지 못했다. 잠시 뒤 다시 조회한다: {error.strip()[:160]}")
        return []
    return json.loads(out)


def _conclude(runs: list[dict], least: int, is_done: bool) -> int:
    """결과를 보여 주고 종료 코드를 정한다."""
    completed = [run for run in runs if run["status"] == "completed"]
    failed = failures(completed)
    if failed:
        print("실패한 검사가 있다. 이유는 이 명령으로 본다:")
        for run in failed:
            print(f"  gh run view {run['databaseId']} --log-failed   ({run['workflowName']} {run['conclusion']})")
        return 1
    if is_done:
        print(f"성공: 검사 {len(runs)}개가 모두 통과했다.")
        return 0
    print(f"시간이 다 됐다. 검사 {len(runs)}개 가운데 {len(completed)}개가 끝났다.")
    if all_completed(runs):
        print(f"문서만 고친 커밋은 검사가 {least}개보다 적을 수 있다. 그럴 때는 --least {len(runs)} 를 붙인다.")
    return 4
