"""멈춘 rebase 되돌리기 — 다른 창이 고치던 파일의 사본부터 남기고, 되도록 폴더에도 그대로 둔다.

설계서: docs/specs/2026-12-22-push-ledger-guard-fixes_SPEC.md §2.1. `deploy_push.py` 가 부른다.

여러 창이 한 폴더를 함께 쓰므로 rebase 가 도는 사이에도 다른 창이 파일을 고친다. `git rebase --abort` 는 그 글까지
지우고 stash 에도 남기지 않는다. 그래서 순서를 이렇게 잡는다.
  1. 고쳐진 추적 파일과, 되돌리면서 덮일 수 있는 추적 밖 파일의 사본을 뜬다. 못 뜨면 되돌리지 않고 멈춘 채로 알린다.
     사본은 파일을 바꾸는 명령(`reset --merge` · `rebase --abort`)을 부를 때마다 바로 앞에서 다시 뜬다.
  2. `reset --merge <처음 커밋>` → `rebase --quit` → `switch <처음 가지>`. `--quit` 을 먼저 하면 파일이 부딪힌 채로 남는다.
     다른 창의 git 이 잡은 잠금에 걸리면 조금씩 기다렸다 다시 하고, 끝내 안 되면 멈춘 채로 두고 남은 명령을 알린다.
  3. `reset --merge` 가 잠금 말고 다른 까닭으로 거절할 때만 `rebase --abort` 를 쓴다.
  4. 커밋 · 가지 · 진행 중인 rebase 를 확인하고 사실대로 알린다. 그 사이 다른 창이 한 커밋이 가지에서 빠졌으면 함께 알린다.
git 은 부르는 쪽의 `git(폴더, *인자)` 함수로 돌린다.
"""
from __future__ import annotations

import filecmp
import os
import re
import shutil
import stat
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
#: 추적하지 않는 파일의 상태. git 이 무시하는 파일도 여기서는 이것으로 적는다.
_UNTRACKED = "??"
#: 다른 창이 커밋했을 때 reflog 에 남는 말머리. rebase 가 스스로 만든 줄은 "rebase (…)" 로 시작한다.
_COMMIT_RE = re.compile(r"^(commit|cherry-pick|revert)\b")
#: 잠금 파일을 못 만들었을 때의 git 글: "Unable to create '….lock': File exists." 이름이 `uv.lock` 인 파일과는 뒤의 쌍점으로 가른다.
_LOCK_MARK = ".lock': "
_LOCK_TRIES = 5
_LOCK_WAIT_S = 0.5

Git = Callable[..., "subprocess.CompletedProcess[str]"]


class KeepError(OSError):
    """사본을 뜨지 못했다. 이때는 되돌리면 안 된다."""


@dataclass(frozen=True)
class Start:
    """rebase 를 시작하기 전의 커밋과 가지."""

    commit: str
    branch: str
    log_size: int | None = None  # 그때 HEAD reflog 의 크기. 읽지 못했으면 None


@dataclass
class Kept:
    """멈춘 순간의 모습. 경로는 모두 저장소 맨 위 폴더 기준이다."""

    top: str
    folder: str = ""  # 뜰 것이 없었으면 빈 글
    codes: dict[str, str] = field(default_factory=dict)  # 지금까지 본 파일과 두 글자 상태
    conflicts: list[str] = field(default_factory=list)
    others: list[str] = field(default_factory=list)  # 다른 창이 고친 것으로 보이는 파일
    deleted: list[str] = field(default_factory=list)  # 폴더에 없어 사본을 뜰 수 없는 파일
    staged: list[str] = field(default_factory=list)  # `git add` 한 뒤 또 고쳐서 두 판을 다 남긴 파일


@dataclass
class Undone:
    """되돌리는 명령들의 결과."""

    error: str = ""  # 실패한 명령이 있으면 git 이 남긴 글
    todo: list[str] = field(default_factory=list)  # 사람이 이어서 하면 되는 git 명령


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


def _in_the_way(top: str, name: str) -> str:
    """되돌릴 때 `name` 이 놓일 자리를 차지한 것. 윗폴더 자리에 파일이 있으면 그 파일이고, 비어 있으면 빈 글이다."""
    if os.path.lexists(_long(os.path.join(top, name))):
        return name
    while "/" in name:
        name = name.rpartition("/")[0]
        path = _long(os.path.join(top, name))
        if os.path.lexists(path):
            return "" if os.path.isdir(path) else name
    return ""


def _untracked(git: Git, top: str, commit: str) -> list[str]:
    """처음 커밋에는 있고 지금 index 에는 없는 이름의 자리에 놓인 추적 밖 파일.

    `.gitignore` 에 걸리는 파일이면 git 이 되돌리면서 묻지 않고 덮는데, `git status` 로는 보이지 않는다.
    """
    gone = _names(_out(git, top, "diff", "--cached", "--name-only", "--no-renames", "--diff-filter=D", "-z", commit))
    spots = sorted({spot for spot in (_in_the_way(top, name) for name in gone) if spot})
    if not spots:
        return []
    # deploy 가 파일을 폴더로 바꿨거나 이름의 대소문자만 바꾼 것은 index 에 있으므로 여기서 빠진다
    specs = [f":(icase,literal){spot}" for spot in spots]
    return sorted(_names(_out(git, top, "ls-files", "--others", "-z", "--", *specs)))


def _at_risk(git: Git, top: str, commit: str) -> dict[str, str]:
    """되돌리면 바뀔 수 있는 파일 전부와 상태."""
    codes = _changed(git, top)
    return codes | {name: _UNTRACKED for name in _untracked(git, top, commit) if name not in codes}


def _branch(git: Git, root: str) -> str:
    proc = git(root, "symbolic-ref", "-q", "HEAD")
    return (proc.stdout or "").strip().removeprefix("refs/heads/") if proc.returncode == 0 else ""


def _head(git: Git, root: str) -> str:
    return (git(root, "rev-parse", "HEAD").stdout or "").strip()


def _head_log(git: Git, root: str) -> Path:
    """이 작업 폴더의 HEAD reflog 파일."""
    return Path(root, _out(git, root, "rev-parse", "--git-path", "logs/HEAD").strip())


def remember(git: Git, root: str) -> Start | None:
    """rebase 를 시작하기 전에 부른다. 돌아올 곳을 알 수 없으면 None."""
    try:
        log_size = _head_log(git, root).stat().st_size
    except OSError:
        log_size = None
    start = Start(_head(git, root), _branch(git, root), log_size)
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
        if (_conflict_edited(git, top, tree, name) if code in _CONFLICT_CODES else code == _UNTRACKED or name in differs)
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


def survey(git: Git, root: str, start: Start) -> Kept:
    """멈춘 순간의 모습을 적는다. 사본은 아직 뜨지 않는다. 세는 데 시간이 걸리므로 사본보다 먼저 한다."""
    top = _out(git, root, "rev-parse", "--show-toplevel").strip()
    codes = _at_risk(git, top, start.commit)
    try:
        others = _others(git, top, codes)
    except OSError:  # 가리지 못하면 모두 남의 것으로 친다. 되돌리기를 멈출 일은 아니다
        others = list(codes)
    conflicts = [name for name, code in codes.items() if code in _CONFLICT_CODES]
    return Kept(top, codes=codes, conflicts=conflicts, others=others)


def _same(one: str, two: str) -> bool:
    if os.path.islink(one) or os.path.islink(two):
        return os.path.islink(one) and os.path.islink(two) and os.readlink(one) == os.readlink(two)
    filecmp.clear_cache()
    return filecmp.cmp(one, two, shallow=False)


def _put(source: str, target: str) -> bool:
    """사본 하나를 뜬다. 앞서 뜬 사본이 있고 내용이 달라져 새 글로 바꿨으면 True."""
    if not os.path.lexists(target):
        os.makedirs(os.path.dirname(target), exist_ok=True)
        shutil.copy2(source, target, follow_symlinks=False)
        return False
    if os.path.isdir(target) and not os.path.islink(target):
        raise KeepError(f"앞서 뜬 사본 폴더와 이름이 같습니다: {target}")
    if _same(source, target):
        return False
    part = f"{target}.part"  # 다 뜬 뒤에 바꾼다. 뜨다가 실패해도 앞서 뜬 사본은 남는다
    shutil.copy2(source, part, follow_symlinks=False)
    if not os.path.islink(target):
        os.chmod(target, stat.S_IREAD | stat.S_IWRITE)  # 윈도는 읽기 전용 파일을 바꾸지 못하게 한다
    os.replace(part, target)
    return True


def take_copy(git: Git, kept: Kept, start: Start, session_id: str | None) -> None:
    """되돌리면 바뀔 수 있는 파일의 사본을 뜬다. 하나라도 못 뜨면 OSError 를 낸다.

    다시 부르면 같은 폴더에 새 글로 바꿔 뜬다. 그 사이 없어지거나 원래대로 돌아간 파일의 사본은 지우지 않는다.
    앞서 봤을 때와 달라진 파일은 그 사이 다른 창이 고친 것이다.
    """
    codes = _at_risk(git, kept.top, start.commit)
    if not codes:
        return
    kept.folder = kept.folder or _new_folder(kept.top, session_id)
    touched = [name for name, code in codes.items() if kept.codes.get(name) != code]
    deleted, staged = [], []
    for name, code in codes.items():
        source, target = _long(os.path.join(kept.top, name)), _long(os.path.join(kept.top, kept.folder, name))
        if not os.path.lexists(source):
            deleted.append(name)
        elif name.endswith("/"):  # 추적하지 않는 폴더가 통째로 다른 git 저장소면 폴더 이름만 나온다
            shutil.copytree(source, target, symlinks=True, copy_function=_put, dirs_exist_ok=True)
        elif _put(source, target):
            touched.append(name)
        if code[0] in "MAT" and code[1] != " " and code not in _CONFLICT_CODES:
            staged.append(name)
    if staged:
        _out(git, kept.top, "checkout-index", "-f", f"--prefix={kept.folder}/{STAGED_DIR}/", "--", *staged)
    kept.codes |= codes
    for names, new in ((kept.others, touched), (kept.deleted, deleted), (kept.staged, staged)):
        names += [name for name in dict.fromkeys(new) if name not in names]


def _locked(proc: subprocess.CompletedProcess[str]) -> bool:
    """다른 창의 git 이 잡은 잠금 파일(`index.lock` 등) 때문에 실패했나."""
    return proc.returncode != 0 and _LOCK_MARK in (proc.stderr or "")


def _said(proc: subprocess.CompletedProcess[str], args: tuple[str, ...]) -> str:
    return (proc.stderr or "").strip() or f"git {' '.join(args)} 실패"


def _patient(
    git: Git, root: str, *args: str, copy: Callable[[], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    """잠금에 걸리면 조금 기다렸다 다시 한다. `copy` 는 부를 때마다 바로 앞에서 사본을 다시 뜬다."""
    for left in range(_LOCK_TRIES, 0, -1):
        if copy:
            copy()
        proc = git(root, *args)
        if left == 1 or not _locked(proc):
            break
        time.sleep(_LOCK_WAIT_S)
    return proc


def restore(git: Git, root: str, start: Start, copy: Callable[[], None]) -> Undone:
    """처음 커밋과 가지로 되돌린다. `copy` 가 OSError 를 내면 아무것도 되돌리지 않은 채 그대로 올려 보낸다."""
    steps = [("reset", "--merge", start.commit), ("rebase", "--quit"), ("switch", start.branch)]
    proc = _patient(git, root, *steps[0], copy=copy)
    if proc.returncode != 0 and not _locked(proc):
        abort = _patient(git, root, "rebase", "--abort", copy=copy)
        if abort.returncode == 0:
            return Undone()
        return Undone(f"{_said(proc, steps[0])}\n{_said(abort, ('rebase', '--abort'))}")
    for at, args in enumerate(steps):
        if at:
            proc = _patient(git, root, *args)
        if proc.returncode != 0:  # 잠금이면 abort 로 넘어가지 않는다. 그 사이 풀리면 남의 글이 폴더에서 지워진다
            return Undone(_said(proc, args), [f"git {' '.join(step)}" for step in steps[at:]])
        if args[-1] == "--quit":
            git(root, "update-ref", "-d", "REBASE_HEAD")  # --quit 은 abort 와 달리 이 표시를 남긴다
    return Undone()


def _dropped_commits(git: Git, root: str, start: Start) -> list[tuple[str, str]]:
    """맞추기를 시작한 뒤 다른 창이 이 폴더에서 했는데 가지에는 없는 커밋의 번호와 제목."""
    if start.log_size is None:
        return []
    try:
        log = _head_log(git, root).read_bytes()[start.log_size:].decode("utf-8", errors="replace")
    except OSError:
        return []
    found: dict[str, str] = {}
    for line in log.splitlines():
        who, _, message = line.partition("\t")
        if not _COMMIT_RE.match(message):
            continue
        before, after = who.split(" ")[:2]
        if message.startswith("commit (amend)"):  # 고쳐 쓴 커밋은 마지막 것만 알리면 된다
            found.pop(before, None)
        found[after] = message.partition(": ")[2]
    return [
        (sha, title) for sha, title in found.items()
        if git(root, "merge-base", "--is-ancestor", sha, f"refs/heads/{start.branch}").returncode != 0
    ]


def _dropped_lines(git: Git, root: str, start: Start, failed: bool) -> list[str]:
    """다른 창이 한 커밋이 가지에서 빠졌으면 번호와 다시 얹는 법을 적는다."""
    dropped = _dropped_commits(git, root, start)
    if not dropped:
        return []
    names = ", ".join(f"{sha[:12]}({title})" for sha, title in dropped)
    return [
        f"그 사이 다른 창이 한 커밋이 가지({start.branch})에서 빠졌습니다: {names}",
        f"  {'가지로 돌아간 뒤 ' if failed else ''}`git cherry-pick {' '.join(sha[:12] for sha, _ in dropped)}` "
        "로 다시 얹으세요.",
    ]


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


def _where_now(kept: Kept, name: str, dirty: dict[str, str]) -> str:
    """다른 창이 고친 파일 하나가 되돌린 뒤 어떻게 됐나. 직접 견줘 본 대로 적는다."""
    now, copy = _long(os.path.join(kept.top, name)), _long(os.path.join(kept.top, kept.folder, name))
    if name in kept.deleted:
        if os.path.lexists(now):
            return "다른 창이 지웠던 파일이 되돌리면서 되살아났습니다"
        return "폴더에서 지워진 그대로입니다"
    try:
        if os.path.isfile(now):
            open(now, "rb").close()  # 잠겨서 못 읽는 파일은 `git status` 에 고쳐진 것으로 나온다. 그것을 믿지 않게 먼저 열어 본다
        stays = (os.path.isdir(now) if name.endswith("/") else os.path.isfile(now) and _same(now, copy)) or name in dirty
    except OSError:
        return "지금 폴더에 있는지 확인하지 못했습니다. 아래 사본과 견줘 보세요"
    return "지금 폴더에 그대로 있습니다" if stays else "되돌리면서 폴더에서는 사라졌습니다. 아래 사본에서 꺼내세요"


def _others_lines(git: Git, kept: Kept) -> list[str]:
    """다른 창이 고친 파일이 지금 어떻게 됐는지 같은 것끼리 묶어 적는다."""
    # 사본을 뜨기 전에 그쪽에서 스스로 커밋하거나 되돌린 파일은 뺀다
    names = [n for n in kept.others if n in kept.deleted or os.path.lexists(_long(os.path.join(kept.top, kept.folder, n)))]
    if not kept.folder or not names:
        return []
    try:
        dirty = _changed(git, kept.top)
    except KeepError:
        dirty = {}
    groups: dict[str, list[str]] = {}
    for name in names:
        groups.setdefault(_where_now(kept, name, dirty), []).append(name)
    return [
        f"그 사이 다른 창이 고친 것으로 보이는 파일: {', '.join(names)}",
        *(f"  {text}{': ' + ', '.join(some) if len(groups) > 1 else '.'}" for text, some in groups.items()),
    ]


def _why(conflicts: list[str]) -> str:
    return "최신 deploy 와 같은 곳을 고쳐 합치지 못했습니다." if conflicts else "최신 deploy 와 맞추다가 멈췄습니다."


def _not_copied_text(git: Git, root: str, start: Start, kept: Kept | None, exc: OSError, op: str | None) -> str:
    """사본을 못 떠서 멈춘 채로 둘 때의 알림 글."""
    lines = [
        "최신 deploy 와 맞추다가 멈췄습니다. 고치던 파일의 사본을 뜨지 못해 되돌리지 않고 멈춘 채로 두었습니다.",
        f"사본을 뜨지 못한 까닭: {exc}",
        f"지금 상태: {state_problem(git, root, start, op)}",
        *_dropped_lines(git, root, start, True),
    ]
    if kept and kept.folder:
        lines.append(f"여기까지 뜬 사본(모두 들어 있지는 않습니다): {kept.folder}/")
    lines.append(
        "바로 `git rebase --abort` 를 하면 다른 창이 고치던 내용까지 사라집니다. "
        "`git status` 로 고쳐진 파일을 보고 다른 곳에 복사해 둔 뒤 되돌리세요."
    )
    return "\n".join(lines)


def _next_lines(undone: Undone, failed: bool, conflicts: list[str], onto: str) -> list[str]:
    """이제 무엇을 하면 되는지."""
    if undone.todo:
        when = "다른 창의 git 명령이 끝난 뒤" if _LOCK_MARK in undone.error else "위에 적힌 까닭을 푼 뒤"
        if len(undone.todo) == 1:
            return [f"{when} `{undone.todo[0]}` 하나만 하면 됩니다. 그런 다음 다시 이 명령을 부르세요."]
        return [
            f"{when} 아래 명령을 차례로 하고 다시 이 명령을 부르세요. "
            "`git rebase --abort` 는 다른 창이 고치던 내용까지 지우니 쓰지 마세요.",
            *(f"  {command}" for command in undone.todo),
        ]
    if failed:
        return ["`git status` 로 상태를 확인하고 손으로 되돌린 뒤 다시 이 명령을 부르세요."]
    if conflicts:
        return [f"직접 `git rebase {onto}` 로 풀고 다시 이 명령을 부르세요."]
    return ["다른 창이 고치던 파일을 커밋하거나 정리한 뒤 다시 이 명령을 부르세요."]


def _undo(
    git: Git, root: str, start: Start, session_id: str | None, in_progress: Callable[[str], "str | None"], onto: str,
) -> str:
    """사본을 뜨고 되돌린 뒤 알림 글을 짓는다."""
    kept: Kept | None = None
    try:
        kept = seen = survey(git, root, start)
        undone = restore(git, root, start, lambda: take_copy(git, seen, start, session_id))
    except OSError as exc:  # KeepError 도 OSError 다
        return _not_copied_text(git, root, start, kept, exc, in_progress(root))
    problem = state_problem(git, root, start, in_progress(root))
    failed = bool(undone.error or problem)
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
    lines += _dropped_lines(git, root, start, failed)
    if undone.error:
        lines.append(f"되돌리다 git 이 남긴 글:\n{undone.error}")
    return "\n".join(lines + _next_lines(undone, failed, kept.conflicts, onto))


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
