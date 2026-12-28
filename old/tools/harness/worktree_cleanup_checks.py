"""작업 폴더를 지워도 되는지 가리는 판정(`session_worktree.py cleanup` 이 쓴다).

읽기만 한다. 조금이라도 모르면 '남긴다' 쪽으로 답한다.

- `landed`       : 이 폴더의 커밋이 모두 deploy 나 production 에 들어 있나(번호가 바뀌었어도 내용으로 본다).
- `idle_hours`   : 마지막으로 커밋 · 가지 바꾸기 등을 한 뒤 몇 시간이 지났나.
- `extra_files`  : git 이 관리하지 않는 파일 가운데 지우면 아까울 수 있는 것(사진 등).
"""
from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path

#: 올리기 도구가 만들고 못 지운 채 남기는 폴더 (폴더 이름 머리, 가지 이름 머리).
#: 정본: promote_own_to_production.py · push_own_session_commits.py 의 `worktree add`.
PUSH_LEFTOVERS = (("foms-prod-own-", "promote/own-"), ("foms-deploy-own-", "tmp/own-deploy-"))

BASES = ("origin/deploy", "origin/production")

#: 내용 비교는 커밋 하나하나의 차이를 셈하므로 느리다. 이보다 많이 앞서 있으면 비교하지 않고 남긴다.
MAX_COMPARE = 200

#: 다시 만들 수 있는 파일 — 지워도 잃는 것이 없다.
_DISPOSABLE = re.compile(
    r"(^|/)(__pycache__|node_modules|\.ruff_cache|\.pytest_cache)/"
    r"|\.pyc$|^data/holidays_kr_\d+\.json$|^docs/harness/runtime/"
)


def _git(cwd: Path, *args: str) -> tuple[int, str]:
    """git 실행. (끝 코드, stdout)."""
    proc = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                          text=True, encoding="utf-8", errors="replace")
    return proc.returncode, proc.stdout or ""


def is_push_leftover(name: str, branch: str | None) -> bool:
    """올리기 도구가 만든 폴더인가. 폴더 이름과 가지 이름이 둘 다 맞아야 한다."""
    return any(name.lower().startswith(d) and (branch or "").startswith(b) for d, b in PUSH_LEFTOVERS)


def landed(root: Path, ref: str) -> str | None:
    """`ref` 의 커밋이 모두 들어 있는 곳(글)을 돌려준다. 하나라도 빠졌거나 모르면 None.

    `git cherry` 는 합치기 커밋을 말없이 건너뛴다 — 충돌을 풀며 고친 내용이 거기 있을 수 있으므로
    합치기 커밋이 섞여 있으면 내용 비교로 판단하지 않는다.
    """
    for base in BASES:
        if _git(root, "merge-base", "--is-ancestor", ref, base)[0] == 0:
            return base
    for base in BASES:
        code, out = _git(root, "rev-list", "--parents", f"{base}..{ref}")
        rows = out.split("\n")[:-1]
        if code != 0 or not rows or len(rows) > MAX_COMPARE or any(len(r.split()) != 2 for r in rows):
            continue
        code, out = _git(root, "cherry", base, ref)
        marks = [line[:1] for line in out.splitlines() if line]
        if code == 0 and len(marks) == len(rows) and set(marks) == {"-"}:
            return f"{base} · 내용 같음"
    return None


def idle_hours(wt: Path, now: float | None = None) -> float | None:
    """마지막 git 움직임 뒤 지난 시간. 모르면 None.

    파일 시각이 아니라 기록 마지막 줄의 시각을 읽는다 — `git gc` 가 모든 폴더의 기록 파일을 한꺼번에 다시 쓴다.
    """
    code, out = _git(wt, "rev-parse", "--absolute-git-dir")
    if code != 0:
        return None
    try:
        lines = (Path(out.strip()) / "logs" / "HEAD").read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    found = re.search(r"> (\d+) [+-]\d{4}(\t|$)", lines[-1]) if lines else None
    return ((time.time() if now is None else now) - int(found[1])) / 3600 if found else None


# `session_worktree.py create` 가 메인에서 복사해 주는 파일(git 이 무시하는 것).
_COPIED_FROM_MAIN = (".env", ".claude/settings.local.json")


def extra_files(root: Path, wt: Path) -> list[str] | None:
    """git 이 관리하지 않는 파일 가운데 따로 봐야 할 것. 조회에 실패하면 None.

    `create` 가 메인에서 복사해 준 파일(`.env` · `.claude/settings.local.json`)은
    메인 폴더 것과 글자까지 같을 때만 사본으로 보고 뺀다.
    """
    code, out = _git(wt, "ls-files", "-z", "-o", "-i", "--exclude-standard")
    if code != 0:
        return None
    files = [f for f in out.split("\0") if f and not _DISPOSABLE.search(f)]
    for copied in _COPIED_FROM_MAIN:
        if copied in files:
            try:
                if (wt / copied).read_bytes() == (root / copied).read_bytes():
                    files.remove(copied)
            except OSError:
                pass
    return files
