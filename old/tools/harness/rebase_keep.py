"""멈춘 rebase 되돌리기 — 다른 창이 고치던 파일의 사본부터 남기고, 되도록 폴더에도 그대로 둔다.

설계서: docs/specs/2026-12-22-push-ledger-guard-fixes_SPEC.md §2.1. `deploy_push.py` 가 부른다.
사본은 `rebase_keep_copy.py` 가 뜨고 알림 글은 `rebase_keep_notice.py` 가 짓는다.

여러 창이 한 폴더를 함께 쓰므로 rebase 가 도는 사이에도 다른 창이 파일을 고친다. `git rebase --abort` 는 그 글까지
지우고 stash 에도 남기지 않는다. 그래서 순서를 이렇게 잡는다.
  1. 고쳐진 추적 파일과, 되돌리면서 덮일 수 있는 추적 밖 파일의 사본을 뜬다. 못 뜨면 되돌리지 않고 멈춘 채로 알린다.
     파일을 바꾸는 명령(`reset --merge` · `rebase --abort`)을 부를 때마다 바로 앞에서 다시 뜬다.
     한 번 뜬 사본은 덮지 않는다. 글이 달라졌으면 다음 판 자리(`_v2/` · `_v3/` …)에 따로 뜬다.
     실패한 명령이 폴더를 처음 커밋 모습으로 반쯤 바꿔 놓을 수 있으므로, 다시 뜰 때 처음 커밋과 같은 글은 뜨지 않는다.
  2. 같은 자리에서 이 rebase 가 그대로 멈춰 있는지도 본다. 다른 창이 이어 갔거나 커밋했으면 손대지 않고 알린다.
  3. `reset --merge <처음 커밋>` → `rebase --quit` → `switch <처음 가지>`. `--quit` 을 먼저 하면 파일이 부딪힌 채로 남는다.
     다른 창의 git 이 잡은 잠금에 걸리면 조금씩 기다렸다 다시 하고, 끝내 안 되면 멈춘 채로 두고 남은 명령을 알린다.
  4. `reset --merge` 가 잠금 말고 다른 까닭으로 거절할 때만 `rebase --abort` 를 쓴다. 그것도 막히면 멈춘 채로 두고 알린다.
  5. 커밋 · 가지 · 진행 중인 rebase 를 확인하고 사실대로 알린다. 그 사이 다른 창이 한 커밋이 가지에서 빠졌으면 함께 알린다.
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
from typing import Callable, Iterable, Iterator

KEEP_DIR = "docs/harness/runtime/rebase-keep"
KEEP_DAYS = 14
STAGED_DIR = "_staged"
#: 글이 또 바뀐 파일의 다음 판이 놓이는 폴더 이름의 앞머리: `_v2` · `_v3` …
VERSION_DIR = "_v"
MAX_VERSIONS = 30
_STAMP = "%Y%m%d-%H%M%S"
_NAME_RE = re.compile(r"^(\d{8}-\d{6})-")
_CONFLICT_CODES = {"DD", "AU", "UD", "UA", "DU", "AA", "UU"}
#: 부딪힌 자리 표시 줄. 뒤에 붙는 이름은 명령마다 달라 견줄 때 뗀다.
_MARKER_RE = re.compile(r"^(<{7}|>{7}|\|{7}) .*$", re.MULTILINE)
#: 추적하지 않는 파일의 상태. git 이 무시하는 파일도 여기서는 이것으로 적는다.
_UNTRACKED = "??"
#: 다른 창이 커밋했을 때 reflog 에 남는 말머리(`git am` 포함). rebase 가 스스로 만든 줄은 "rebase (…)" 로 시작한다.
_COMMIT_RE = re.compile(r"^(commit|cherry-pick|revert|am)\b")
#: 잠금 파일을 못 만들었을 때의 git 글: "Unable to create '….lock': File exists." 이름이 `uv.lock` 인 파일과는 뒤의 쌍점으로 가른다.
_LOCK_MARK = ".lock': "
_LOCK_TRIES = 5
_LOCK_WAIT_S = 0.5
#: 파일 이름을 git 명령 한 번에 넘기는 개수. 윈도는 명령 한 줄의 길이에 한도가 있다.
_CHUNK = 50

Git = Callable[..., "subprocess.CompletedProcess[str]"]


class KeepError(OSError):
    """사본을 뜨지 못했다. 이때는 되돌리면 안 된다."""


class Overtaken(Exception):
    """되돌리기 바로 앞에서 보니 다른 창이 이 rebase 를 이어 갔거나 커밋을 했다. 이때는 손대지 않는다."""


@dataclass(frozen=True)
class Start:
    """rebase 를 시작하기 전의 커밋과 가지."""

    commit: str
    branch: str
    log_size: int | None = None  # 그때 HEAD reflog 의 크기. 읽지 못했으면 None


@dataclass
class Kept:
    """멈춘 순간의 모습과 뜬 사본. 경로는 모두 저장소 맨 위 폴더 기준이다."""

    top: str
    folder: str = ""  # 뜰 것이 없었으면 빈 글
    codes: dict[str, str] = field(default_factory=dict)  # 지금까지 본 파일과 두 글자 상태
    conflicts: list[str] = field(default_factory=list)
    others: list[str] = field(default_factory=list)  # 다른 창이 고친 것으로 보이는 파일
    deleted: list[str] = field(default_factory=list)  # 폴더에 없어 사본을 뜰 수 없던 파일
    staged: list[str] = field(default_factory=list)  # `git add` 한 뒤 또 고쳐서 두 판을 다 남긴 파일
    mark: tuple[str, ...] = ()  # 멈춘 순간의 HEAD 와 진행 중인 rebase. 되돌리기 직전에 같은지 본다
    tree: str = ""  # 멈춘 커밋을 git 이 합치면 나올 모습(트리 번호). 알 수 없으면 빈 글
    began: bool = False  # 파일을 바꾸는 명령을 한 번이라도 불렀나
    copies: dict[str, int] = field(default_factory=dict)  # 파일마다 뜬 판의 수
    late: list[str] = field(default_factory=list)  # 되돌리기를 시작한 뒤에 글이 바뀌거나 없어진 파일
    many: list[str] = field(default_factory=list)  # 판이 둘 이상인 파일


@dataclass
class Undone:
    """되돌리는 명령들의 결과."""

    error: str = ""  # 실패한 명령이 있으면 git 이 남긴 글
    todo: list[str] = field(default_factory=list)  # 사람이 이어서 하면 되는 git 명령
    blocked: bool = False  # `rebase --abort` 까지 막혔다. 막은 것을 치워야 `todo` 가 된다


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


def _chunks(names: Iterable[str]) -> Iterator[list[str]]:
    names = list(names)
    for at in range(0, len(names), _CHUNK):
        yield names[at:at + _CHUNK]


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
    found: set[str] = set()
    for some in _chunks(spots):
        # deploy 가 파일을 폴더로 바꿨거나 이름의 대소문자만 바꾼 것은 index 에 있으므로 여기서 빠진다
        specs = [f":(icase,literal){spot}" for spot in some]
        found |= _names(_out(git, top, "ls-files", "--others", "-z", "--", *specs))
    return sorted(found)


def _at_risk(git: Git, top: str, commit: str) -> dict[str, str]:
    """되돌리면 바뀔 수 있는 파일 전부와 상태."""
    codes = _changed(git, top)
    return codes | {name: _UNTRACKED for name in _untracked(git, top, commit) if name not in codes}


def _blobs(git: Git, top: str, treeish: str, names: Iterable[str]) -> dict[str, list[str]] | None:
    """`treeish` 에 든 이름마다 [모드, 종류, 번호]. 읽지 못했으면 None."""
    found: dict[str, list[str]] = {}
    for some in _chunks(names):
        listed = git(top, "ls-tree", "-z", treeish, "--", *some)
        if listed.returncode != 0:
            return None
        for row in (listed.stdout or "").split("\0"):
            head, _, name = row.partition("\t")
            if name and len(head.split()) == 3:
                found[name] = head.split()
    return found


def _as_start(git: Git, top: str, commit: str, names: Iterable[str]) -> set[str]:
    """폴더의 글이 처음 커밋과 같은 이름. 처음 커밋에 없고 폴더에도 없는 것도 같다고 친다.

    되돌리는 명령이 반쯤 되다 말면 git 이 써 둔 처음 커밋의 글이 폴더에 섞인다. 그것을 남의 글과 가른다.
    가리지 못한 이름은 넣지 않는다. 그러면 남의 글로 보고 사본을 뜨니 잃을 것이 없다.
    """
    names = [name for name in names if not name.endswith("/")]
    blobs = _blobs(git, top, commit, names)
    if blobs is None:
        return set()
    paths = {name: _long(os.path.join(top, name)) for name in names}
    same = {name for name in names if name not in blobs and not os.path.lexists(paths[name])}
    plain = [
        name for name in names
        if blobs.get(name, [""])[0] in ("100644", "100755") and os.path.isfile(paths[name]) and not os.path.islink(paths[name])
    ]
    for some in _chunks(plain):
        hashed = git(top, "hash-object", "--", *some)  # 줄 끝 바꾸기까지 git 이 커밋할 때와 똑같이 한 번호가 나온다
        shas = (hashed.stdout or "").split()
        if hashed.returncode == 0 and len(shas) == len(some):
            same |= {name for name, sha in zip(some, shas) if blobs[name][2] == sha}
    return same


def _branch(git: Git, root: str) -> str:
    proc = git(root, "symbolic-ref", "-q", "HEAD")
    return (proc.stdout or "").strip().removeprefix("refs/heads/") if proc.returncode == 0 else ""


def _head(git: Git, root: str) -> str:
    return (git(root, "rev-parse", "HEAD").stdout or "").strip()


def _head_log(git: Git, root: str) -> Path:
    """이 작업 폴더의 HEAD reflog 파일."""
    return Path(root, _out(git, root, "rev-parse", "--git-path", "logs/HEAD").strip())


def _mark(git: Git, root: str) -> tuple[str, ...]:
    """멈춘 rebase 가 그대로인지 가리는 표: HEAD · rebase 폴더가 있는지 · 멈춘 커밋. 명령 한 번으로 읽는다."""
    paths = ("rebase-merge", "rebase-apply", "REBASE_HEAD")
    rows = _out(git, root, "rev-parse", "HEAD", *(part for path in paths for part in ("--git-path", path))).splitlines()
    if len(rows) != 1 + len(paths):
        raise KeepError("git rev-parse 가 돌려준 글을 읽지 못했습니다")
    merge, apply, stopped = (os.path.join(root, row) for row in rows[1:])
    try:
        at = Path(stopped).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        at = ""
    return rows[0], str(os.path.isdir(merge)), str(os.path.isdir(apply)), at


def remember(git: Git, root: str) -> Start | None:
    """rebase 를 시작하기 전에 부른다. 돌아올 곳을 알 수 없으면 None."""
    try:
        log_size = _head_log(git, root).stat().st_size
    except OSError:
        log_size = None
    start = Start(_head(git, root), _branch(git, root), log_size)
    return start if start.commit and start.branch else None


def _merged_tree(git: Git, top: str) -> str:
    """멈춘 커밋을 git 이 합치면 나올 모습의 트리 번호. 커밋을 옮기기 전에 멈췄으면 빈 글."""
    merged = git(
        top, "merge-tree", "--write-tree", "--name-only", "--no-messages",
        "--merge-base=REBASE_HEAD^", "HEAD", "REBASE_HEAD",
    )
    return ((merged.stdout or "").splitlines() or [""])[0] if merged.returncode in (0, 1) else ""


def _others(git: Git, top: str, tree: str, changed: dict[str, str]) -> list[str]:
    """이 rebase 가 스스로 바꾼 것을 빼고 남는 파일. 멈춘 커밋을 git 이 합치면 나올 모습과 견준다."""
    if not tree:  # 커밋을 옮기기 전에 멈췄다. 부딪힌 파일 말고는 모두 남이 고친 것이다
        return [name for name, code in changed.items() if code not in _CONFLICT_CODES]
    differs = _names(_out(git, top, "diff", "--name-only", "--no-renames", "-z", tree))
    differs |= _names(_out(git, top, "diff", "--cached", "--name-only", "--no-renames", "-z", tree))
    return [
        name for name, code in changed.items()
        if (_conflict_edited(git, top, tree, name) if code in _CONFLICT_CODES else code == _UNTRACKED or name in differs)
    ]


def _conflict_edited(git: Git, top: str, tree: str, name: str, path: str | None = None) -> bool:
    """부딪힌 파일의 글이 git 이 적어 둔 글과 다른가. `path` 를 주면 폴더의 파일 대신 그 파일(사본)을 본다."""
    shown = git(top, "show", f"{tree}:{name}")
    if shown.returncode != 0:
        return False
    file = Path(path or os.path.join(top, name))
    if not file.is_file():
        return True  # git 은 적어 뒀는데 폴더에 없다. 다른 창이 지운 것이다
    text = file.read_text(encoding="utf-8", errors="replace")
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
    mark = _mark(git, root)
    codes = _at_risk(git, top, start.commit)
    tree = _merged_tree(git, top)
    try:
        others = _others(git, top, tree, codes)
    except OSError:  # 가리지 못하면 모두 남의 것으로 친다. 되돌리기를 멈출 일은 아니다
        others = list(codes)
    conflicts = [name for name, code in codes.items() if code in _CONFLICT_CODES]
    return Kept(top, codes=codes, conflicts=conflicts, others=others, mark=mark, tree=tree)


def _same(one: str, two: str) -> bool:
    if os.path.islink(one) or os.path.islink(two):
        return os.path.islink(one) and os.path.islink(two) and os.readlink(one) == os.readlink(two)
    filecmp.clear_cache()
    return filecmp.cmp(one, two, shallow=False)


def _locked(proc: subprocess.CompletedProcess[str]) -> bool:
    """다른 창의 git 이 잡은 잠금 파일(`index.lock` 등) 때문에 실패했나."""
    return proc.returncode != 0 and _LOCK_MARK in (proc.stderr or "")


def _said(proc: subprocess.CompletedProcess[str], args: tuple[str, ...]) -> str:
    return (proc.stderr or "").strip() or f"git {' '.join(args)} 실패"


def _patient(
    git: Git, root: str, *args: str, ready: Callable[[], None] | None = None,
) -> subprocess.CompletedProcess[str]:
    """잠금에 걸리면 조금 기다렸다 다시 한다. `ready` 는 부를 때마다 바로 앞에서 사본을 뜨고 rebase 가 그대로인지 본다."""
    for left in range(_LOCK_TRIES, 0, -1):
        if ready:
            ready()
        proc = git(root, *args)
        if left == 1 or not _locked(proc):
            break
        time.sleep(_LOCK_WAIT_S)
    return proc


def restore(git: Git, root: str, start: Start, ready: Callable[[], None]) -> Undone:
    """처음 커밋과 가지로 되돌린다. `ready` 가 낸 예외는 그 명령을 부르지 않은 채 그대로 올려 보낸다."""
    steps = [("reset", "--merge", start.commit), ("rebase", "--quit"), ("switch", start.branch)]
    todo = [f"git {' '.join(step)}" for step in steps]
    proc = _patient(git, root, *steps[0], ready=ready)
    if proc.returncode != 0 and not _locked(proc):
        abort = _patient(git, root, "rebase", "--abort", ready=ready)
        if abort.returncode == 0:
            return Undone()
        return Undone(f"{_said(proc, steps[0])}\n{_said(abort, ('rebase', '--abort'))}", todo, blocked=True)
    for at, args in enumerate(steps):
        if at:
            proc = _patient(git, root, *args)
        if proc.returncode != 0:  # 잠금이면 abort 로 넘어가지 않는다. 그 사이 풀리면 남의 글이 폴더에서 지워진다
            return Undone(_said(proc, args), todo[at:])
        if args[-1] == "--quit":
            git(root, "update-ref", "-d", "REBASE_HEAD")  # --quit 은 abort 와 달리 이 표시를 남긴다
    return Undone()


def _undo(
    git: Git, root: str, start: Start, session_id: str | None, in_progress: Callable[[str], "str | None"], onto: str,
) -> str:
    """사본을 뜨고 되돌린 뒤 알림 글을 짓는다."""
    import rebase_keep_copy as copies  # 두 모듈이 이 모듈을 쓰므로 여기서 부른다
    import rebase_keep_notice as notice

    kept: Kept | None = None

    def ready() -> None:
        copies.take_copy(git, kept, start, session_id)
        if _mark(git, root) != kept.mark:
            raise Overtaken
        kept.began = True

    try:
        kept = survey(git, root, start)
        undone = restore(git, root, start, ready)
    except Overtaken:
        return notice.overtaken_text(git, root, start, kept, in_progress(root))
    except OSError as exc:  # KeepError 도 OSError 다
        return notice.not_copied_text(git, root, start, kept, exc, in_progress(root))
    copies.recheck(git, kept)
    return notice.undone_text(git, root, start, kept, undone, in_progress(root), onto)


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
