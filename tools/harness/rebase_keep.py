"""멈춘 rebase 되돌리기 — 다른 창이 고치던 파일의 사본부터 남기고, 되도록 폴더에도 그대로 둔다.

설계서: docs/specs/2026-12-22-push-ledger-guard-fixes_SPEC.md §2.1. `deploy_push.py` 가 부른다.

여러 창이 한 폴더를 함께 쓰므로 rebase 가 도는 사이에도 다른 창이 파일을 고친다. `git rebase --abort` 는 그 글까지
지우고 stash 에도 남기지 않는다. 그래서 순서를 이렇게 잡는다.
  1. 고쳐진 추적 파일 전부의 사본을 뜬다. 못 뜨면 되돌리지 않고 멈춘 채로 알린다.
  2. `reset --merge <처음 커밋>` → `rebase --quit` → `switch <처음 가지>`. `--quit` 을 먼저 하면 파일이 부딪힌 채로 남는다.
  3. `reset --merge` 가 거절할 때만 `rebase --abort` 를 쓴다.
  4. 커밋 · 가지 · 진행 중인 rebase 를 확인하고 사실대로 알린다.
git 은 부르는 쪽의 `git(폴더, *인자)` 함수로 돌린다.
"""
from __future__ import annotations

import filecmp
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable

KEEP_DIR = "docs/harness/runtime/rebase-keep"
KEEP_DAYS = 14
STAGED_DIR = "_staged"
_STAMP = "%Y%m%d-%H%M%S"
_NAME_RE = re.compile(r"^(\d{8}-\d{6})-")
_CONFLICT_CODES = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}
#: 부딪힌 자리 표시 줄. 뒤에 붙는 이름은 명령마다 달라 견줄 때 뗀다.
_MARKER_RE = re.compile(r"^(<{7}|>{7}|\|{7}) .*$", re.MULTILINE)
_LOCK_TRIES = 5

Git = Callable[..., "subprocess.CompletedProcess[str]"]


class KeepError(OSError):
    """사본을 뜨지 못했다. 이때는 되돌리면 안 된다."""


@dataclass(frozen=True)
class Start:
    """rebase 를 시작하기 전의 커밋과 가지."""

    commit: str
    branch: str


@dataclass
class Kept:
    """멈춘 순간의 모습. 경로는 모두 저장소 맨 위 폴더 기준이다."""

    top: str
    folder: str = ""  # 뜰 것이 없었으면 빈 글
    conflicts: list[str] = field(default_factory=list)
    others: list[str] = field(default_factory=list)  # 다른 창이 고친 것으로 보이는 파일
    deleted: list[str] = field(default_factory=list)  # 폴더에 없어 사본을 뜰 수 없는 파일
    staged: list[str] = field(default_factory=list)  # `git add` 한 뒤 또 고쳐서 두 판을 다 남긴 파일


def _long(path: str) -> str:
    """윈도에서 260자가 넘는 경로도 다루게 한다."""
    path = os.path.abspath(path)
    return "\\\\?\\" + path if os.name == "nt" and not path.startswith("\\\\") else path


def _out(git: Git, root: str, *args: str) -> str:
    proc = git(root, *args)
    if proc.returncode != 0:
        raise KeepError(f"git {args[0]} 실패: {(proc.stderr or '').strip()}")
    return proc.stdout or ""


def _names(text: str) -> set[str]:
    return {name for name in text.split("\0") if name}


def _changed(git: Git, top: str) -> dict[str, str]:
    """고쳐진 추적 파일(`git add` 한 것 포함)과 두 글자 상태."""
    text = _out(git, top, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=no")
    return {entry[3:]: entry[:2] for entry in text.split("\0") if len(entry) > 3}


def _branch(git: Git, root: str) -> str:
    proc = git(root, "symbolic-ref", "-q", "HEAD")
    return (proc.stdout or "").strip().removeprefix("refs/heads/") if proc.returncode == 0 else ""


def _head(git: Git, root: str) -> str:
    return (git(root, "rev-parse", "HEAD").stdout or "").strip()


def remember(git: Git, root: str) -> Start | None:
    """rebase 를 시작하기 전에 부른다. 돌아올 곳을 알 수 없으면 None."""
    start = Start(_head(git, root), _branch(git, root))
    return start if start.commit and start.branch else None


def _others(git: Git, top: str, changed: dict[str, str]) -> list[str]:
    """이 rebase 가 스스로 바꾼 것을 빼고 남는 파일. 멈춘 커밋을 git 이 합치면 나올 모습과 견준다."""
    merged = git(
        top, "merge-tree", "--write-tree", "--name-only", "--no-messages",
        "--merge-base=REBASE_HEAD^", "HEAD", "REBASE_HEAD",
    )
    if merged.returncode not in (0, 1):  # 커밋을 옮기기 전에 멈췄다. 부딪힌 파일 말고는 모두 남이 고친 것이다
        return [name for name, code in changed.items() if code not in _CONFLICT_CODES]
    tree = (merged.stdout or "").splitlines()[0]
    differs = _names(_out(git, top, "diff", "--name-only", "--no-renames", "-z", tree))
    differs |= _names(_out(git, top, "diff", "--cached", "--name-only", "--no-renames", "-z", tree))
    return [
        name for name, code in changed.items()
        if (_conflict_edited(git, top, tree, name) if code in _CONFLICT_CODES else name in differs)
    ]


def _conflict_edited(git: Git, top: str, tree: str, name: str) -> bool:
    """부딪힌 파일의 글이 git 이 적어 둔 글과 다른가."""
    shown = git(top, "show", f"{tree}:{name}")
    path = Path(top, name)
    if shown.returncode != 0 or not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    return _MARKER_RE.sub(r"\1", text) != _MARKER_RE.sub(r"\1", shown.stdout or "")


def _new_folder(top: str, session_id: str | None) -> str:
    base = os.path.join(top, *KEEP_DIR.split("/"))
    os.makedirs(base, exist_ok=True)
    ignore = os.path.join(base, ".gitignore")  # 저장소 .gitignore 가 옛것인 폴더에서도 커밋에 섞이지 않게 한다
    if not os.path.exists(ignore):
        Path(ignore).write_text("*\n", encoding="utf-8")
    who = re.sub(r"[^A-Za-z0-9_-]", "", session_id or "")[:8] or "unknown"
    name = f"{datetime.now().strftime(_STAMP)}-{who}"
    for tail in ("", *(f"-{n}" for n in range(2, 10))):
        try:
            os.mkdir(os.path.join(base, name + tail))
            return f"{KEEP_DIR}/{name}{tail}"
        except FileExistsError:
            continue
    raise KeepError(f"사본 폴더를 만들지 못했습니다: {name}")


def take_copy(git: Git, root: str, session_id: str | None) -> Kept:
    """고쳐진 추적 파일 전부의 사본을 뜬다. 하나라도 못 뜨면 OSError 를 낸다."""
    top = _out(git, root, "rev-parse", "--show-toplevel").strip()
    changed = _changed(git, top)
    kept = Kept(top, conflicts=[name for name, code in changed.items() if code in _CONFLICT_CODES])
    if not changed:
        return kept
    kept.folder = _new_folder(top, session_id)
    for name, code in changed.items():
        source, target = _long(os.path.join(top, name)), _long(os.path.join(top, kept.folder, name))
        if os.path.lexists(source):
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(source, target, follow_symlinks=False)
        else:
            kept.deleted.append(name)
        if code[0] in "MAT" and code[1] != " " and code not in _CONFLICT_CODES:
            kept.staged.append(name)
    if kept.staged:
        _out(git, top, "checkout-index", f"--prefix={kept.folder}/{STAGED_DIR}/", "--", *kept.staged)
    kept.others = _others(git, top, changed)
    return kept


def _reset_merge(git: Git, root: str, commit: str) -> subprocess.CompletedProcess[str]:
    """다른 창의 git 이 잠깐 잡은 잠금 때문에 거절되면 조금 기다렸다 다시 한다. 그냥 넘기면 abort 가 남의 글을 지운다."""
    for left in range(_LOCK_TRIES, 0, -1):
        proc = git(root, "reset", "--merge", commit)
        if proc.returncode == 0 or left == 1 or "index.lock" not in (proc.stderr or ""):
            break
        time.sleep(0.5)
    return proc


def restore(git: Git, root: str, start: Start) -> str:
    """사본을 뜬 뒤에만 부른다. 실패한 명령이 있으면 git 이 남긴 글, 없으면 빈 글."""
    reset = _reset_merge(git, root, start.commit)
    if reset.returncode != 0:
        abort = git(root, "rebase", "--abort")
        if abort.returncode == 0:
            return ""
        return f"{(reset.stderr or '').strip()}\n{(abort.stderr or '').strip()}".strip() or "git rebase --abort 실패"
    for args in (("rebase", "--quit"), ("switch", start.branch)):
        proc = git(root, *args)
        if proc.returncode != 0:
            return (proc.stderr or "").strip() or f"git {' '.join(args)} 실패"
    git(root, "update-ref", "-d", "REBASE_HEAD")  # --quit 은 abort 와 달리 이 표시를 남긴다
    return ""


def state_problem(git: Git, root: str, start: Start, op: str | None) -> str:
    """처음과 다르면 지금 상태를 적은 글, 같으면 빈 글."""
    commit, branch = _head(git, root), _branch(git, root)
    if commit == start.commit and branch == start.branch and not op:
        return ""
    return (
        f"커밋 {commit[:9]}(처음 {start.commit[:9]}) · "
        f"{f'가지 {branch}' if branch else '가지에서 떨어져 있음'}(처음 {start.branch}) · "
        f"{f'{op} 가 멈춰 있습니다' if op else '진행 중인 작업은 없습니다'}"
    )


def _others_lines(git: Git, kept: Kept) -> list[str]:
    """다른 창이 고친 파일이 지금 폴더에 있는지 직접 견줘 보고 적는다."""
    if not kept.others:
        return []
    try:
        dirty = _changed(git, kept.top)
    except KeepError:
        dirty = {}
    stay, gone, revived = [], [], []
    for name in kept.others:
        now, copy = _long(os.path.join(kept.top, name)), _long(os.path.join(kept.top, kept.folder, name))
        if name in kept.deleted:
            (revived if os.path.lexists(now) else stay).append(name)
        elif name in dirty or (os.path.isfile(now) and filecmp.cmp(now, copy, shallow=False)):
            stay.append(name)
        else:
            gone.append(name)
    lines = [f"그 사이 다른 창이 고친 것으로 보이는 파일: {', '.join(kept.others)}"]
    mixed = sum(map(bool, (stay, gone, revived))) > 1
    if stay:
        lines.append("  지금 폴더에 그대로 있습니다" + (f": {', '.join(stay)}" if mixed else "."))
    if gone:
        lines.append(
            "  되돌리면서 폴더에서는 사라졌습니다. 아래 사본에서 꺼내세요" + (f": {', '.join(gone)}" if mixed else ".")
        )
    if revived:
        lines.append(f"  다른 창이 지웠던 파일이 되돌리면서 되살아났습니다: {', '.join(revived)}")
    return lines


def _why(conflicts: list[str]) -> str:
    return "최신 deploy 와 같은 곳을 고쳐 합치지 못했습니다." if conflicts else "최신 deploy 와 맞추다가 멈췄습니다."


def _undo(
    git: Git, root: str, start: Start, session_id: str | None, in_progress: Callable[[str], "str | None"], onto: str,
) -> str:
    """사본을 뜨고 되돌린 뒤 알림 글을 짓는다."""
    try:
        kept = take_copy(git, root, session_id)
    except OSError as exc:
        return (
            "최신 deploy 와 맞추다가 멈췄습니다. 고치던 파일의 사본을 뜨지 못해 되돌리지 않고 멈춘 채로 두었습니다.\n"
            f"사본을 뜨지 못한 까닭: {exc}\n"
            f"지금 상태: {state_problem(git, root, start, in_progress(root))}\n"
            "바로 `git rebase --abort` 를 하면 다른 창이 고치던 내용까지 사라집니다. "
            "`git status` 로 고쳐진 파일을 보고 다른 곳에 복사해 둔 뒤 되돌리세요."
        )
    error = restore(git, root, start)
    problem = state_problem(git, root, start, in_progress(root))
    failed = bool(error or problem)
    lines = [f"{_why(kept.conflicts)} {'되돌리지 못했습니다.' if failed else '올리기 전 상태로 되돌렸습니다.'}"]
    if failed:
        lines.append(f"지금 상태: {problem or '커밋과 가지는 처음과 같지만 되돌리는 명령이 실패했습니다'}")
    if kept.conflicts:
        lines.append(f"부딪힌 파일: {', '.join(kept.conflicts)}")
    lines += _others_lines(git, kept)
    if kept.folder:
        lines.append(f"사본: {kept.folder}/")
    both = [name for name in kept.staged if name in kept.others]
    if both:
        lines.append(f"  `git add` 해 둔 판은 그 안의 {STAGED_DIR}/ 에 따로 있습니다: {', '.join(both)}")
    if error:
        lines.append(f"되돌리다 git 이 남긴 글:\n{error}")
    if failed:
        lines.append("`git status` 로 상태를 확인하고 손으로 되돌린 뒤 다시 이 명령을 부르세요.")
    elif kept.conflicts:
        lines.append(f"직접 `git rebase {onto}` 로 풀고 다시 이 명령을 부르세요.")
    else:
        lines.append("다른 창이 고치던 파일을 커밋하거나 정리한 뒤 다시 이 명령을 부르세요.")
    return "\n".join(lines)


def undo_stopped_rebase(
    git: Git, root: str, start: Start, session_id: str | None,
    in_progress: Callable[[str], "str | None"], *, onto: str, detail: str,
) -> str:
    """멈춘 rebase 를 되돌리고 알림 글을 돌려준다. `detail` 은 rebase 가 멈추며 남긴 글이다."""
    text = _undo(git, root, start, session_id, in_progress, onto)
    # git 의 도움말 줄은 뺀다. `git rebase --abort` 를 하라고 권해서, 그대로 따르면 다른 창의 글이 지워질 수 있다
    said = "\n".join(line for line in detail.splitlines() if not line.startswith("hint:"))
    return f"{text}\nrebase 가 멈추며 남긴 글:\n{said}"


def prune(git: Git, root: str, now: datetime | None = None) -> None:
    """14일이 지난 사본을 지운다. 폴더 이름에 적힌 때로 세고, 이름 모양이 다른 것은 두며, 실패해도 올리기는 막지 않는다."""
    try:
        top = _out(git, root, "rev-parse", "--show-toplevel").strip()
        entries = list(os.scandir(os.path.join(top, *KEEP_DIR.split("/"))))
    except OSError:
        return
    limit = (now or datetime.now()) - timedelta(days=KEEP_DAYS)
    for entry in entries:
        match = _NAME_RE.match(entry.name)
        try:
            if match and entry.is_dir(follow_symlinks=False) and datetime.strptime(match[1], _STAMP) < limit:
                shutil.rmtree(_long(entry.path), ignore_errors=True)
        except (OSError, ValueError):
            continue
