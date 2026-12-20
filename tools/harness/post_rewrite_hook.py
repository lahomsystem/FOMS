"""rebase · amend 로 바뀐 커밋 번호를 원장에 이어 주는 공유 git post-rewrite 훅 — 내용 · 위치 · 깔기.

`session_worktree.py` 에서 떼어 냈다(2026-12-17 훅 빠르게). 창을 열 때마다(`session_start.py`, startup · resume)
이 훅이 제대로 깔렸는지 보는데, 예전에는 `session_worktree` 를 불러오느라(argparse · shutil · bz2 · lzma …)
15~40ms, 공유 git 폴더를 찾느라 `git rev-parse --git-common-dir` 를 띄워 50~70ms 가 들었다. 창 열 때 훅
시간의 절반이었다. 이 모듈은 표준 라이브러리 몇 개만 불러오고, 공유 git 폴더는 `.git` 을 읽어 찾는다(`git_dirs`).
`.git` 으로 찾을 수 없으면(`GIT_DIR` 등이 걸려 있거나 꼴이 낯설면) 예전처럼 git 에 묻는다.
"""
from __future__ import annotations

import sys
from pathlib import Path

import git_dirs

# F1-v4: post-rewrite 훅 — rebase가 재작성한 SHA를 ledger에 자동 승계한다.
# 훅은 worktree마다가 아니라 공유 git-common-dir(모든 worktree가 공유)에 설치되므로
# 세션 worktree 어느 것을 만들 때 처음 설치되든 이후 전부에 적용된다.
SENTINEL = "# foms-session-worktree post-rewrite v1"

def content() -> str:
    """post-rewrite 훅 셸 스크립트 내용을 만든다.

    `record_rewrite_ledger.py`의 **절대경로를 프로비저닝 시점에 고정**해 굽는다.
    훅 실행 시점에 `git rev-parse --show-toplevel`로 다시 찾으면, 재작성이
    일어난 worktree 자신의 체크아웃에는 그 파일이 없을 수 있다 — 예를 들어
    이 harness 파일이 추가되기 이전 커밋 기반으로 만들어진 worktree, 또는
    이 스크립트만 격리해 실행하는 테스트 fixture. 실측: 이 문제로 훅이
    "No such file or directory"로 조용히 실패하는 것을 확인했다(F1-v4 초판).
    이 모듈은 항상 실제 harness 디렉터리에서 불리므로, 그 `__file__` 기준
    절대경로를 쓰면 어느 worktree에서 rebase가 일어나든 동일한 실제 스크립트를
    가리킨다. `SENTINEL`은 이 훅이 우리 것임을 표시해 자가치유(§`ensure`)를
    가능케 하고, `|| { ... }`는 python 실행 자체가 실패해도(예: python 미설치)
    무로그 swallow 없이 harness 로그에 남기고 fail-open한다(FOMS 훅 규칙). 로그
    줄에는 재작성이 일어난 worktree(`$PWD`)를 함께 적어 어느 창의 rebase였는지
    추적한다 — 훅은 메인 트리를 포함한 전 worktree가 공유하므로 출처가 없으면 무의미하다.
    """
    script = Path(__file__).resolve().parent / "record_rewrite_ledger.py"
    main_tree = Path(__file__).resolve().parents[2]
    log_dir = (main_tree / "docs" / "harness" / "runtime").as_posix()
    log_path = f"{log_dir}/record_rewrite_ledger.log"
    return (
        "#!/bin/sh\n"
        f"{SENTINEL}\n"
        f'python "{script.as_posix()}" "$@" || {{ '
        f'mkdir -p "{log_dir}" 2>/dev/null; '
        f'echo "$(date) [$PWD] post-rewrite ledger 승계 실패 (record_rewrite_ledger 실행 불가)" >> "{log_path}" 2>/dev/null; '
        "exit 0; }\n"
    )


def _common_dir_from_git(wt: Path) -> Path | None:
    import subprocess

    try:
        proc = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=str(wt), capture_output=True,
                              text=True, encoding="utf-8", errors="replace")
    except OSError:
        return None
    common_dir = proc.stdout.strip()
    if proc.returncode != 0 or not common_dir:
        return None
    path = Path(common_dir)
    return path if path.is_absolute() else wt / path


def hook_path(wt: Path) -> Path | None:
    """공유 post-rewrite 훅 파일 경로(git-common-dir 기준). 조회 실패 시 None."""
    common = git_dirs.common_dir(wt) or _common_dir_from_git(wt)
    return common / "hooks" / "post-rewrite" if common else None


def ensure(root: Path) -> None:
    """공유 post-rewrite 훅을 프로비저닝한다(없으면 생성, sentinel 있으면 자가치유).

    훅은 `git rev-parse --git-common-dir`가 가리키는 모든 worktree 공유 위치에
    설치한다 — 어느 worktree를 만들 때든 한 번만 설치되면 이후 모든 rebase에
    적용된다. 파일이 없으면 새로 만들고, 있고 내용이 다르면 두 갈래로
    나뉜다: **sentinel이 있으면**(=우리가 이전에 설치한 훅, 예를 들어 메인
    트리 브랜치 체크아웃으로 스크립트가 사라졌다가 돌아온 경우) 최신 내용으로
    **자가치유(재작성)**하고, **sentinel이 없으면**(타 도구가 설치한 훅일 수
    있음) **덮어쓰지 않고 경고만** 남긴다.

    파라미터:
        root: 훅 위치를 조회할 기준 저장소/worktree 경로.
    반환:
        없음(부작용: 훅 파일 생성/자가치유 + 실행권한 부여, 필요 시 stderr 경고).
    """
    path = hook_path(root)
    if path is None:
        print("[warn] git-common-dir 조회 실패 — post-rewrite 훅 설치 생략", file=sys.stderr)
        return
    want = content()
    if path.exists():
        existing = path.read_text(encoding="utf-8", errors="replace")
        if existing == want:
            return
        if SENTINEL not in existing:
            print(
                f"[warn] 기존 post-rewrite 훅 발견({path}) — 덮어쓰지 않음. "
                "ledger 자동 승계가 필요하면 내용을 수동 병합하세요.",
                file=sys.stderr,
            )
            return
        # sentinel 있음 = 우리 훅인데 내용이 최신과 다름 — 자가치유(아래 write로 재작성)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(want, encoding="utf-8", newline="\n")
    try:
        path.chmod(path.stat().st_mode | 0o111)  # Windows Git은 셔뱅으로 실행하나 실행비트도 부여
    except OSError:
        pass
