"""커밋 원장을 맡은 공유 git 훅 둘 — 내용 · 위치 · 깔기.

- `post-rewrite`: rebase · amend 로 바뀐 커밋 번호를 원장에 이어 준다(`record_rewrite_ledger.py`).
- `post-commit`: 커밋하는 순간 원장에 적는다(`record_post_commit.py`, 설계서 2026-12-22 2.2절 (나)).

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
POST_COMMIT_SENTINEL = "# foms-session-worktree post-commit v2"
_REWRITE_SCRIPT = "record_rewrite_ledger.py"
_COMMIT_SCRIPT = "record_post_commit.py"


def _is_ours(text: str, sentinel: str) -> bool:
    """훅 글에 우리 표시가 있으면 True. 끝의 판 번호(`v1` · `v2`)는 보지 않아 옛 판도 우리 것으로 알아본다."""
    return sentinel.rstrip("0123456789") in text


def _run_script(tree: Path, script: str, args: str, failed: str) -> str:
    """훅에서 `tree` 폴더의 파이썬 스크립트를 부르는 한 줄. 못 돌리면 하네스 로그에 남기고 0으로 끝낸다."""
    log_dir = (tree / "docs" / "harness" / "runtime").as_posix()
    log_path = f"{log_dir}/{script.removesuffix('.py')}.log"
    return (
        f'python "{(tree / "tools" / "harness" / script).as_posix()}"{args and " " + args} || {{ '
        f'mkdir -p "{log_dir}" 2>/dev/null; '
        f'echo "$(date) [$PWD] {failed}" >> "{log_path}" 2>/dev/null; '
        "exit 0; }\n"
    )


def content(tree: Path | None = None) -> str:
    """post-rewrite 훅 셸 스크립트 내용을 만든다.

    `record_rewrite_ledger.py`의 **절대경로를 프로비저닝 시점에 고정**해 굽는다.
    훅 실행 시점에 `git rev-parse --show-toplevel`로 다시 찾으면, 재작성이
    일어난 worktree 자신의 체크아웃에는 그 파일이 없을 수 있다 — 예를 들어
    이 harness 파일이 추가되기 이전 커밋 기반으로 만들어진 worktree, 또는
    이 스크립트만 격리해 실행하는 테스트 fixture. 실측: 이 문제로 훅이
    "No such file or directory"로 조용히 실패하는 것을 확인했다(F1-v4 초판).
    `SENTINEL`은 이 훅이 우리 것임을 표시해 자가치유(§`ensure`)를
    가능케 하고, `|| { ... }`는 python 실행 자체가 실패해도(예: python 미설치)
    무로그 swallow 없이 harness 로그에 남기고 fail-open한다(FOMS 훅 규칙). 로그
    줄에는 재작성이 일어난 worktree(`$PWD`)를 함께 적어 어느 창의 rebase였는지
    추적한다 — 훅은 메인 트리를 포함한 전 worktree가 공유하므로 출처가 없으면 무의미하다.

    파라미터:
        tree: 스크립트가 있는 폴더. `ensure` 는 메인 폴더를 넘긴다. 없으면 이 모듈이 있는 폴더다.
    """
    tree = tree or Path(__file__).resolve().parents[2]
    return f"#!/bin/sh\n{SENTINEL}\n" + _run_script(
        tree, _REWRITE_SCRIPT, '"$@"', "post-rewrite ledger 승계 실패 (record_rewrite_ledger 실행 불가)"
    )


def post_commit_content(tree: Path) -> str:
    """post-commit 훅 셸 스크립트 내용. `tree` 는 메인 폴더다.

    rebase 가 도는 중이면 파이썬을 띄우지 않고 끝낸다. 커밋마다 불려 느려지기도 하고, 멈춘 rebase 를 `git commit`
    으로 풀면 HEAD 기록에는 `commit:` 으로 남아 남의 커밋이 내 것이 되기 때문이다. 바뀐 번호는 `post-rewrite` 가 잇는다.
    그 밖의 일(HEAD 기록 읽기 · amend 가르기)은 스크립트가 한다. Windows 에서는 셸이 프로그램을 하나 띄울 때마다
    커밋이 눈에 띄게 느려져서, 여기서는 파이썬 말고 아무것도 띄우지 않는다.
    """
    return (
        f"#!/bin/sh\n{POST_COMMIT_SENTINEL}\n"
        'g="${GIT_DIR:-.git}"\n'
        'if [ -d "$g/rebase-merge" ] || [ -d "$g/rebase-apply" ]; then exit 0; fi\n'
    ) + _run_script(tree, _COMMIT_SCRIPT, "", "post-commit 원장 기록 실패 (record_post_commit 실행 불가)")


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


def _common_dir(wt: Path) -> Path | None:
    return git_dirs.common_dir(wt) or _common_dir_from_git(wt)


def main_tree(wt: Path) -> Path | None:
    """작업 폴더 `wt` 가 딸린 메인 폴더(공유 `.git` 의 부모). 찾지 못하면 None.

    작업 폴더에서 찾은 공유 폴더는 `…/.git/worktrees/<이름>/../..` 꼴이라 먼저 편다. 그래야 어느 폴더에서 불러도
    훅에 같은 경로가 적힌다.
    """
    common = _common_dir(wt)
    common = common.resolve() if common else None
    return common.parent if common and common.name == ".git" else None


def hook_path(wt: Path, name: str = "post-rewrite") -> Path | None:
    """공유 훅 파일 경로(git-common-dir 기준). 조회 실패 시 None."""
    common = _common_dir(wt)
    return common / "hooks" / name if common else None


def _script_in(tree: Path | None, script: str) -> bool:
    return tree is not None and (tree / "tools" / "harness" / script).is_file()


def post_commit_installed(wt: str | Path) -> bool:
    """우리 `post-commit` 훅이 깔려 있고 부를 스크립트도 메인 폴더에 있으면 True.

    하나라도 아니면 False — 명령 뒤 훅이 예전 방식으로 적는다. True 여도 실제로 적혔다는 뜻은 아니다(창 번호가 없거나
    `core.hooksPath` 가 다른 곳이면 못 적는다). 그래서 명령 뒤 훅이 빠진 것을 한 번 더 살핀다.
    """
    path = hook_path(Path(wt), "post-commit")
    try:
        ours = path is not None and _is_ours(path.read_text(encoding="utf-8", errors="replace"), POST_COMMIT_SENTINEL)
    except OSError:
        return False
    return ours and _script_in(main_tree(Path(wt)), _COMMIT_SCRIPT)


def ensure(root: Path) -> None:
    """공유 git 훅 둘(`post-rewrite` · `post-commit`)을 깐다(없으면 만들고, 우리 것인데 내용이 다르면 고친다).

    훅은 모든 worktree 가 함께 쓰는 자리(`git rev-parse --git-common-dir` 아래 `hooks`)에 있어 한 번만 깔면 된다.
    안에 적는 스크립트 경로는 **메인 폴더 것**이다. 세션 폴더 경로를 적으면 그 폴더를 치운 뒤 훅이 헛돈다.
    표시(sentinel)가 없는 훅은 다른 도구가 깐 것일 수 있어 건드리지 않고 알리기만 한다.

    메인 폴더에 스크립트가 없을 때: `post-commit` 은 깔지 않는다(커밋 기록은 명령 뒤 훅이 계속 맡는다).
    `post-rewrite` 는 대신 맡을 것이 없어 예전처럼 이 모듈이 있는 폴더의 스크립트로 깐다.

    파라미터:
        root: 훅 위치를 조회할 기준 저장소/worktree 경로.
    반환:
        없음(부작용: 훅 파일 생성/자가치유 + 실행권한 부여, 필요 시 stderr 경고).
    """
    path = hook_path(root)
    if path is None:
        print("[warn] git-common-dir 조회 실패 — post-rewrite · post-commit 훅 설치 생략", file=sys.stderr)
        return
    main = main_tree(root)
    _install(path, SENTINEL, content(main if _script_in(main, _REWRITE_SCRIPT) else None), "ledger 자동 승계가")
    if main is not None and _script_in(main, _COMMIT_SCRIPT):
        _install(path.with_name("post-commit"), POST_COMMIT_SENTINEL, post_commit_content(main),
                 "커밋하는 순간 원장에 적는 기능이")


def _install(path: Path, sentinel: str, want: str, purpose: str) -> None:
    """훅 파일 하나를 `want` 내용으로 맞춘다. 남의 훅이면 그대로 두고 알린다."""
    if path.exists():
        existing = path.read_text(encoding="utf-8", errors="replace")
        if existing == want:
            return
        if not _is_ours(existing, sentinel):
            print(
                f"[warn] 기존 {path.name} 훅 발견({path}) — 덮어쓰지 않음. "
                f"{purpose} 필요하면 내용을 수동 병합하세요.",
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
