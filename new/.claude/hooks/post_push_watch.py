"""Claude Code PostToolUse(Bash) 훅: push 성공 후 CI 감시 게이트 주입.

stdin 으로 {"tool_name": "Bash", "tool_input": {"command": "..."},
"tool_response": {...}} 를 받는다. `git push`(또는 `gh pr merge`)가 성공했다고
판단되면 hookSpecificOutput.additionalContext 로 "[CI-GATE] ..." 리마인더를
주입해, 에이전트가 tools/harness/ci_watch.py 로 CI green 을 확인하도록 강제한다.

push 판정은 guard_policy.find_push_segments 를 재사용한다(argv 토큰 위치 기반).
따라서 `echo '...git push...'`·`python -c "..."` 같은 인용 페이로드나 부분문자열은
push 로 오탐하지 않고, `--dry-run` push 도 게이트하지 않는다. 브랜치 라우팅도
push 세그먼트의 인자 토큰에서 도출해 명령 문자열의 "production" 단어 오라우팅을 없앤다.

성능: push 아닌 Bash 명령엔 'push'/'merge' 문자열 음성 필터만 하고 무출력한다
(그때만 guard_policy 토크나이저 로드). push 실패(거부/error) 감지 시에도 주입하지
않는다(에이전트가 이미 에러를 본다). 실패는 fail-open + hook_log(묵시적 삼킴 금지).
"""
import os
import sys

_dir = os.path.dirname(os.path.abspath(__file__))
if _dir not in sys.path:
    sys.path.insert(0, _dir)
from shared_utils import (  # type: ignore[import-not-found]  # noqa: E402
    get_project_root,
    hook_log,
    read_stdin_json,
    write_stdout_json,
)

# push 거부/실패를 나타내는 출력 마커(하나라도 있으면 게이트 미주입)
_FAIL_MARKERS = (
    "[rejected]",
    "! [remote rejected]",
    "failed to push",
    "fatal:",
    "protected branch",
    "authentication failed",
    "permission denied",
)


def _might_push(command: str) -> bool:
    """빠른 음성 필터: 'push'/'merge' 문자열이 아예 없으면 push 아님(토크나이저 생략)."""
    lowered = command.lower()
    return "push" in lowered or "merge" in lowered


def _load_push_finder():
    """guard_policy.find_push_segments 를 tools/harness 경로에서 로드한다."""
    harness_dir = os.path.join(get_project_root(), "tools", "harness")
    if harness_dir not in sys.path:
        sys.path.insert(0, harness_dir)
    from guard_policy import find_push_segments  # type: ignore[import-not-found]

    return find_push_segments


def _push_route(command: str) -> str | None:
    """실제 push 세그먼트를 찾아 CI 감시 대상 브랜치를 반환한다.

    push 세그먼트가 없거나 전부 dry-run 이면 None(주입 안 함). production/main
    대상은 그대로다. 가지 이름을 적어 푸시했고 그것이 deploy 가 아니면 그 이름을
    돌려준다 — 그 가지 푸시에는 CI 가 돌지 않으므로 안내가 달라야 한다(2026-12-01:
    작업 가지 푸시마다 "push 감지 (deploy)" 라며 없는 CI 와 배포를 확인하라고 했다).
    가지를 적지 않았거나 HEAD 만 적은 푸시는 기본 deploy 로 본다.

    파라미터:
        command: 실행된 원본 명령 문자열.
    반환: "production"|"main"|"deploy"|<작업 가지 이름> 또는 None.
    """
    segments = [s for s in _load_push_finder()(command) if not s.get("dry_run")]
    if not segments:
        return None
    targets: set[str] = set()
    for seg in segments:
        if seg.get("kind") == "gh_merge":
            return "production"
        targets.update(seg.get("targets") or [])
    if "production" in targets:
        return "production"
    if "main" in targets:
        return "main"
    named = sorted(t for t in targets if t and t != "head")
    if named and len(named) == len(targets) and "deploy" not in named:
        return named[0]
    return "deploy"


def _response_text(tool_response) -> str:
    """tool_response(문자열/딕셔너리/리스트)에서 텍스트를 최대한 뽑아 합친다."""
    if isinstance(tool_response, str):
        return tool_response
    if isinstance(tool_response, dict):
        parts: list[str] = []
        for key in ("stdout", "stderr", "output", "content", "result"):
            value = tool_response.get(key)
            if isinstance(value, str):
                parts.append(value)
            elif isinstance(value, list):
                for item in value:
                    if isinstance(item, dict) and isinstance(item.get("text"), str):
                        parts.append(item["text"])
                    elif isinstance(item, str):
                        parts.append(item)
        return "\n".join(parts)
    return ""


def _push_failed(tool_response) -> bool:
    """push 가 실패했다고 판단되면 True(에러 플래그 또는 실패 마커)."""
    if isinstance(tool_response, dict):
        if tool_response.get("is_error") or tool_response.get("isError"):
            return True
        if tool_response.get("interrupted"):
            return True
    text = _response_text(tool_response).lower()
    return any(marker in text for marker in _FAIL_MARKERS)


#: push 만으로 CI 가 도는 가지(.github/workflows/ci.yml · harness-ci.yml 의 on.push.branches).
_PUSH_CI_BRANCHES = ("deploy", "main")


#: 모든 화면에 닿는 파일을 고친 푸시가 deploy 에 오르기 전에 먼저 도는 임시 브랜치(tools/harness/github_first.py).
_CHECK_PREFIX = "deploy-check/"


def _ci_gate_message(branch: str, checked_sha: str = "") -> str:
    """분기별 ci_watch 실행 안내를 담은 CI-GATE 리마인더 문자열을 만든다(논블로킹).

    checked_sha = deploy 에 올린 커밋이 임시 브랜치에서 GitHub 검사 셋을 이미 통과한 그 커밋일 때 그 번호
    (deploy_push.py 만 넘긴다).
    """
    if checked_sha:
        return (
            f"[CI-GATE] push 감지 ({branch}). 올린 커밋 {checked_sha[:8]} 은 GitHub 검사 셋(FOMS CI · Harness CI · "
            "FOMS PostgreSQL Lane)을 이미 통과했으니 다시 기다리지 않는다. 남은 것은 둘이다. "
            f"성능 검사: `gh run list --branch {branch} --commit {checked_sha} --workflow \"perf-gate (staging)\"` 가 "
            "success 인지 본다(문서만 고친 푸시에는 없다). "
            "스테이징 반영: `python tools/ops/check_deploy_drift.py` 로 Railway 가 그 커밋을 배포했는지 본다"
            "(exit 1=누락, 2=판정 불가). 둘 다 기다리며 멈춰 있지 말고 작업을 계속하다가 확인한다."
        )
    if branch == "production":
        # production 은 push CI 가 없다(PR CI 가 이미 돌았다). 머지 SHA 는 로컬에 없어
        # `ci_watch.py HEAD production` 은 엉뚱한 HEAD 를 보거나 해석에 실패했다(2026-11-02).
        return (
            "[CI-GATE] push 감지 (production). production 은 push CI 가 없다 — "
            "run_in_background 로 `python tools/ops/check_deploy_drift.py --target production` 을 "
            "1~2분 간격으로 돌려 Railway 반영을 확인하라(도구가 먼저 fetch 한다). "
            "exit 0=일치·진행 중, 1=누락, 2=판정 불가."
        )
    if branch.startswith(_CHECK_PREFIX):
        return (
            f"[CI-GATE] push 감지 ({branch}). deploy 에 올리기 전에 확인하는 임시 브랜치라 GitHub 검사 셋이 돌고 "
            f"Railway 배포는 없다. `python tools/harness/ci_watch.py HEAD {branch} --quick` 로 결과를 보고, "
            f"다 봤으면 `git push origin --delete {branch}` 로 지운다."
        )
    if branch not in _PUSH_CI_BRANCHES:
        return (
            f"[CI-GATE] push 감지 ({branch}). 이 가지 푸시만으로는 CI 가 돌지 않는다"
            "(FOMS CI 는 deploy · main 푸시와 PR 에서만 돈다) — Railway 배포도 없다. "
            f"이 가지로 연 PR 이 있으면 `python tools/harness/ci_watch.py HEAD {branch} --quick` 로 "
            "PR CI 를 확인하고, PR 이 없으면 확인할 CI 가 없다."
        )
    command = (
        "python tools/harness/ci_watch.py"
        if branch == "deploy"
        else f"python tools/harness/ci_watch.py HEAD {branch}"
    )
    return (
        f"[CI-GATE] push 감지 ({branch}). CI 완료 확인은 블로킹 금지 — "
        f"run_in_background 로 `{command}`를 실행하거나 `{command} --quick`로 즉시 상태만 확인하고 "
        "작업을 계속하라(exit 0=green, 4=진행 중). "
        "exit 1이면 실패 로그를 분석해 근본 수정 후 pre_push_smoke→재푸시까지 완료해야 한다. "
        "이 게이트는 생략 금지. "
        "CI green 뒤에는 `python tools/ops/check_deploy_drift.py` 로 Railway 가 그 커밋을 "
        "실제로 배포했는지도 확인하라 — CI green 과 배포 반영은 다른 질문이다"
        "(2026-09-22: PR #414 머지 이벤트를 Railway 가 흘려 1시간 13분간 운영이 옛 코드였다). "
        "exit 1=누락, 2=판정 불가."
    )


def process(payload: dict) -> None:
    """실제 push 성공만 감지해 CI-GATE 를 주입한다(그 외 무출력).

    파라미터:
        payload: PostToolUse(Bash) 훅 페이로드(stdin JSON 파싱 결과).
    반환: 없음. 실패는 fail-open + hook_log.
    """
    try:
        command = (payload.get("tool_input") or {}).get("command", "") or ""
        if not command or not _might_push(command):
            return
        branch = _push_route(command)
        if branch is None:
            return
        if _push_failed(payload.get("tool_response")):
            return
        write_stdout_json(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": _ci_gate_message(branch),
                }
            }
        )
    except Exception as exc:  # noqa: BLE001 - 훅 크래시가 세션을 막지 않도록 fail-open
        hook_log(f"post_push_watch fail-open: {type(exc).__name__}: {exc}", tag="post_push_watch")


def main() -> None:
    """standalone 실행 진입점(stdin JSON 1회 읽어 process 호출)."""
    process(read_stdin_json())


if __name__ == "__main__":
    main()
