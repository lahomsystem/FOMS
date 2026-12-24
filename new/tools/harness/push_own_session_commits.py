"""자기 세션 커밋만 deploy 로 푸시 (임시 worktree + cherry-pick).

사용:
  python tools/harness/push_own_session_commits.py --session-id <id>
  python tools/harness/push_own_session_commits.py --shas <sha1,sha2>

공유 워킹트리에서 `git push origin deploy` 로 HEAD 전체를 올리지 않고,
origin/deploy 기반 임시 worktree 에서 지정 SHA 만 cherry-pick 한 뒤
규칙 시험과 ruff 를 돌리고(quick_checks.py) `git push origin HEAD:deploy` 한다. cherry-pick 충돌 시 중단·worktree 보존.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from typing import Sequence

from push_lock import push_lock
from quick_checks import quick_checks
from session_commit_ledger import session_shas, sha_in_list


def _run(cwd: str, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    """git/기타 명령 실행."""
    return subprocess.run(
        list(args),
        cwd=cwd,
        check=check,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _ordered_own_shas(project_root: str, own: Sequence[str]) -> list[str]:
    """origin/deploy..HEAD 중 own 에 속하는 SHA 를 오래된 순으로."""
    proc = _run(
        project_root,
        "git",
        "log",
        "--reverse",
        "--format=%H",
        "origin/deploy..HEAD",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr or "git log failed")
    range_shas = [ln.strip().lower() for ln in proc.stdout.splitlines() if ln.strip()]
    return [s for s in range_shas if sha_in_list(s, list(own))]


def push_own_commits(
    project_root: str,
    shas: Sequence[str],
    *,
    worktree_parent: str | None = None,
    keep_on_error: bool = True,
) -> int:
    """자기 SHA 만 cherry-pick 해 deploy 에 푸시한다.

    파라미터:
        project_root: 메인 저장소 루트.
        shas: 푸시할 커밋 해시 목록(순서 무관 — 범위 순으로 정렬).
        worktree_parent: 임시 worktree 부모 (기본 c:/tmp).
        keep_on_error: 실패 시 worktree 보존.
    반환:
        프로세스 exit code (0=성공, 1=실패 · 검사에 걸림, 2=올릴 것 없음, 3=충돌).
    """
    if not shas:
        print("푸시할 자기 세션 커밋이 없습니다.", file=sys.stderr)
        return 2

    return _fetch_pick_push(project_root, shas, worktree_parent, keep_on_error)


def _fetch_pick_push(
    project_root: str,
    shas: Sequence[str],
    worktree_parent: str | None,
    keep_on_error: bool,
) -> int:
    """fetch → 임시 worktree 에 cherry-pick → 규칙 시험 · ruff → push. 잠금은 마지막 push 순간에만 쥔다."""
    fetch = _run(project_root, "git", "fetch", "origin", "deploy", check=False)
    if fetch.returncode != 0:
        print(fetch.stderr or "git fetch failed", file=sys.stderr)
        return 1

    ordered = _ordered_own_shas(project_root, shas)
    if not ordered:
        print(
            "origin/deploy..HEAD 안에 자기 SHA 가 없습니다. 이미 푸시됐거나 레저가 어긋났습니다.",
            file=sys.stderr,
        )
        return 2

    parent = worktree_parent or ("c:/tmp" if os.name == "nt" else "/tmp")
    os.makedirs(parent, exist_ok=True)
    stamp = f"{int(time.time())}-{os.getpid()}"
    branch = f"tmp/own-deploy-{stamp}"
    wt = os.path.join(parent, f"foms-deploy-own-{stamp}")

    add = _run(
        project_root,
        "git",
        "worktree",
        "add",
        "-B",
        branch,
        wt,
        "origin/deploy",
        check=False,
    )
    if add.returncode != 0:
        print(add.stderr or "worktree add failed", file=sys.stderr)
        return 1

    try:
        for sha in ordered:
            cp = _run(
                wt,
                "git",
                "-c",
                "user.email=deploy-push@foms.local",
                "-c",
                "user.name=FOMS Deploy Push",
                "cherry-pick",
                sha,
                check=False,
            )
            if cp.returncode != 0:
                print(
                    f"cherry-pick 충돌: {sha[:8]}\n{cp.stderr}\n"
                    "의존 커밋 포함 여부를 사용자에게 확인하세요. "
                    f"worktree 보존: {wt}",
                    file=sys.stderr,
                )
                if not keep_on_error:
                    _cleanup(project_root, wt, branch)
                return 3

        if quick_checks(wt) != 0:  # 고칠 곳은 원래 작업 폴더라 임시 폴더는 남기지 않는다
            _cleanup(project_root, wt, branch)
            return 1

        code = _push_on_latest(project_root, wt)
        if code != 0 and keep_on_error:
            print(f"worktree 보존: {wt}", file=sys.stderr)
            return code
        _cleanup(project_root, wt, branch)
        if code != 0:
            return code
        print(f"OK: pushed {len(ordered)} commit(s) to origin/deploy")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"own-only push 실패: {exc}\nworktree: {wt}", file=sys.stderr)
        return 1


def _screen_followup(root: str, before: str, after: str) -> None:
    """올린 화면 파일 안내. 안내가 어떻게 깨져도 올린 결과와 끝 코드는 그대로다(불러오기까지 감싼다)."""
    try:
        import push_followup

        push_followup.announce(root, before, after)
    except Exception as exc:  # noqa: BLE001 - 안내만 빠진다
        print(f"화면 확인 안내를 만들지 못했습니다({type(exc).__name__}). 올린 결과는 그대로입니다.", file=sys.stderr)


def _push_on_latest(project_root: str, wt: str) -> int:
    """잠금을 쥐고, 검사하는 사이 deploy 가 앞서갔으면 그 위로 옮긴 뒤 올린다."""
    with push_lock(cwd=project_root):  # 올리기 순간을 한 창씩(설계서 2026-12-09)
        fetch = _run(wt, "git", "fetch", "origin", "deploy", check=False)
        if fetch.returncode != 0:
            print(fetch.stderr or "git fetch failed", file=sys.stderr)
            return 1
        rebase = _run(
            wt, "git", "-c", "user.email=deploy-push@foms.local", "-c", "user.name=FOMS Deploy Push",
            "rebase", "origin/deploy", check=False,
        )
        if rebase.returncode != 0:
            print(f"그 사이 올라온 deploy 위로 옮기지 못했습니다.\n{rebase.stdout}{rebase.stderr}", file=sys.stderr)
            return 3
        before = _run(wt, "git", "rev-parse", "origin/deploy", check=False).stdout.strip()  # 올리기 앞의 원격 커밋
        after = _run(wt, "git", "rev-parse", "HEAD", check=False).stdout.strip()
        push = _run(wt, "git", "push", "origin", "HEAD:deploy", check=False)
        if push.returncode != 0:
            print(push.stderr or "push failed", file=sys.stderr)
            return 1
    _screen_followup(project_root, before, after)
    return 0


def _cleanup(project_root: str, wt: str, branch: str) -> None:
    """worktree 및 임시 브랜치 제거."""
    _run(project_root, "git", "worktree", "remove", "--force", wt, check=False)
    _run(project_root, "git", "branch", "-D", branch, check=False)
    if os.path.isdir(wt):
        shutil.rmtree(wt, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    """CLI 진입점."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--project-root",
        default=os.getcwd(),
        help="저장소 루트 (기본: cwd)",
    )
    parser.add_argument("--session-id", default="", help="레저에서 SHA 로드")
    parser.add_argument(
        "--shas",
        default="",
        help="쉼표 구분 SHA (session-id 대신 직접 지정)",
    )
    parser.add_argument(
        "--worktree-parent",
        default="",
        help="임시 worktree 부모 디렉터리",
    )
    args = parser.parse_args(argv)
    root = os.path.abspath(args.project_root)
    if args.shas.strip():
        shas = [s.strip().lower() for s in args.shas.split(",") if s.strip()]
    else:
        shas = session_shas(root, args.session_id or "unknown")
    return push_own_commits(
        root,
        shas,
        worktree_parent=args.worktree_parent or None,
    )


if __name__ == "__main__":
    raise SystemExit(main())
