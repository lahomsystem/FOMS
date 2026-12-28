"""직접 `git worktree add` 막기 — 작업 폴더는 도구로만 만든다(설계서 2026-12-08 F4).

직접 만든 폴더는 개발 서버 · DB 보호(`foms-s-` 이름 기준)와 `session_worktree.py cleanup` 이
못 본다. 묻지 않고 막는다(deny): 물으면 사람이 올 때까지 서 있고, 막으면 안내를 읽고 바로 다른
길로 간다. 안전장치가 아니라 안내라서, 저장소를 알 수 없거나 FOMS 가 아니면 통과시킨다.
python 안에서 git 을 부르는 도구(session_worktree · promote_own_to_production ·
push_own_session_commits)는 Bash 명령 글자에 안 보이므로 저절로 통과한다.
"""
from __future__ import annotations

#: 값을 따로 받는 `git worktree add` 옵션.
_VALUE_FLAGS = frozenset({"-b", "-B", "--reason"})

#: 승격 가지 이름 접두사(`promote/` = 자기 몫 승격, `promo/` = 전체 승격 폴더).
_PROMOTE_BRANCH_PREFIXES = ("promote/", "promo/")
#: 바탕이 이 이름이면 운영 승격 확인용 폴더라서 막지 않는다.
_PRODUCTION_BASES = frozenset({"origin/production", "refs/remotes/origin/production"})

DENY_LABEL = (
    "작업 폴더는 직접 만들지 않습니다. "
    "python tools/harness/session_worktree.py create --name <이름> 으로 만드세요"
    "(정리와 개발 서버 보호가 같이 붙습니다). "
    "운영 승격용 폴더는 promote_own_to_production.py 가 알아서 만듭니다"
)


def _unquote(token: str) -> str:
    return token.strip("\"'")


def _add_args(tokens: list[str], sub_idx: int) -> list[str] | None:
    """`worktree` 다음이 `add` 면 그 뒤 인자들, 아니면 None."""
    rest = [_unquote(t) for t in tokens[sub_idx + 1 :]]
    return rest[1:] if rest and rest[0] == "add" else None


def _branch_and_paths(args: list[str]) -> tuple[str | None, list[str]]:
    """새 가지 이름(`-b`/`-B`)과 경로로 보이는 자리 인자들."""
    branch: str | None = None
    paths: list[str] = []
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-b", "-B") and i + 1 < len(args):
            branch = args[i + 1]
            i += 2
        elif len(arg) > 2 and arg[:2] in ("-b", "-B") and not arg.startswith("--"):  # 붙여 쓴 -bpromote/x
            branch = arg[2:]
            i += 1
        elif arg in _VALUE_FLAGS:
            i += 2
        elif arg.startswith("-"):
            i += 1
        else:
            paths.append(arg)
            i += 1
    return branch, paths


def is_allowed_add(args: list[str]) -> bool:
    """4절 예외: 승격 가지(`promote/…` · 전체 승격 `promo/…`), 바탕이 `origin/production` 인 폴더(승격 드라이런),
    일꾼 isolation 폴더(`.claude/worktrees/`)."""
    branch, paths = _branch_and_paths(args)
    if branch and branch.startswith(_PROMOTE_BRANCH_PREFIXES):
        return True
    if len(paths) >= 2 and paths[1] in _PRODUCTION_BASES:
        return True
    return any(".claude/worktrees/" in p.replace("\\", "/") for p in paths[:1])


def classify_worktree(tokens: list[str], sub_idx: int, *, repo_root: str | None) -> tuple[str, str]:
    """`git worktree …` 세그먼트 판정. repo_root 는 명령이 도는 FOMS 저장소 루트(모르면 None).

    반환 (decision, label). `add` 만 보고, FOMS 가 아니거나 알 수 없으면 allow.
    """
    args = _add_args(tokens, sub_idx)
    if args is None or not repo_root or is_allowed_add(args):
        return "allow", ""
    return "deny", DENY_LABEL
