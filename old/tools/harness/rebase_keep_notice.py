"""멈춘 rebase 를 되돌린 뒤 터미널에 내는 알림 글 — rebase_keep 이 부른다.

지키는 것 둘.
  - 직접 견줘 본 것만 적는다. "폴더에 그대로 있습니다"는 지금 폴더의 글이 되돌리기 전에 뜬 첫 사본과 같을 때만 쓴다.
  - 따라 하면 남의 글이나 커밋이 지워지는 명령은 권하지 않는다. 다른 창이 이어 간 rebase 에는 손대라고 하지 않고,
    되돌리는 명령이 막혔을 때는 `git rebase --abort` 를 쓰지 말라고 적는다.
"""
from __future__ import annotations

import os

import rebase_keep as rk
import rebase_keep_copy as copies


def _made_since(git: rk.Git, root: str, start: rk.Start) -> dict[str, str]:
    """맞추기를 시작한 뒤 다른 창이 이 폴더에서 한 커밋의 번호와 제목. reflog 를 읽지 못하면 비어 있다."""
    if start.log_size is None:
        return {}
    try:
        log = rk._head_log(git, root).read_bytes()[start.log_size:].decode("utf-8", errors="replace")
    except OSError:
        return {}
    found: dict[str, str] = {}
    for line in log.splitlines():
        who, _, message = line.partition("\t")
        if not rk._COMMIT_RE.match(message):
            continue
        before, after = who.split(" ")[:2]
        if message.startswith("commit (amend)"):  # 고쳐 쓴 커밋은 마지막 것만 알리면 된다
            found.pop(before, None)
        found[after] = message.partition(": ")[2]
    return found


def _within(git: rk.Git, root: str, sha: str, tip: str) -> bool:
    return git(root, "merge-base", "--is-ancestor", sha, tip).returncode == 0


def _listed(commits: dict[str, str]) -> str:
    return ", ".join(f"{sha[:12]}({title})" for sha, title in commits.items())


def _dropped_lines(git: rk.Git, root: str, start: rk.Start, made: dict[str, str], failed: bool) -> list[str]:
    """다른 창이 한 커밋이 가지에서 빠졌으면 번호와 다시 얹는 법을 적는다."""
    dropped = {sha: title for sha, title in made.items() if not _within(git, root, sha, f"refs/heads/{start.branch}")}
    if not dropped:
        return []
    return [
        f"그 사이 다른 창이 한 커밋이 가지({start.branch})에서 빠졌습니다: {_listed(dropped)}",
        f"  {'가지로 돌아간 뒤 ' if failed else ''}`git cherry-pick {' '.join(sha[:12] for sha in dropped)}` "
        "로 다시 얹으세요.",
    ]


def _riding_lines(git: rk.Git, root: str, start: rk.Start, made: dict[str, str]) -> list[str]:
    """맞추기 직전에 다른 창이 가지 끝에 한 커밋. 되돌린 뒤에도 가지에 남아 있는 것이 맞다."""
    riding = {sha: title for sha, title in made.items() if _within(git, root, sha, "HEAD")}
    if riding:
        first = f"맞추기를 시작할 즈음 다른 창이 한 커밋이 가지({start.branch})에 얹혀 있습니다: {_listed(riding)}"
    else:  # `git pull` 처럼 남이 만든 커밋을 받아 온 것은 여기서 한 커밋으로 잡히지 않는다
        first = (
            f"맞추기를 시작할 즈음 다른 창이 가지({start.branch})를 처음 커밋보다 앞으로 옮겨 놓았습니다"
            f"(지금 커밋 {rk._head(git, root)[:12]})."
        )
    return [first, "  남의 커밋이니 지우지 말고 그대로 두세요."]


def state_problem(git: rk.Git, root: str, start: rk.Start, op: str | None) -> str:
    """처음과 다르면 지금 상태를 적은 글, 같으면 빈 글."""
    commit, branch = rk._head(git, root), rk._branch(git, root)
    if commit == start.commit and branch == start.branch and not op:
        return ""
    return (
        f"커밋 {commit[:9]}(처음 {start.commit[:9]}) · "
        f"{f'가지 {branch}' if branch else '가지에서 떨어져 있음'}(처음 {start.branch}) · "
        f"{f'{op} 가 멈춰 있습니다' if op else '진행 중인 작업은 없습니다'}"
    )


def _tip_moved(git: rk.Git, root: str, start: rk.Start, op: str | None, made: dict[str, str]) -> bool:
    """처음 가지로 돌아왔는데 가지 끝을 다른 창이 그 사이에 옮겨 놓았나. 그러면 다 되돌려진 것이다.

    가지 끝이 그 사이에 한 커밋이거나(고쳐 쓴 커밋 포함) 처음 커밋을 품고 앞서 있을 때다. 이때 처음 커밋으로 맞추라고 하면 그 커밋이 지워진다.
    """
    if op or rk._branch(git, root) != start.branch:
        return False
    return rk._head(git, root) in made or _within(git, root, start.commit, "HEAD")


def _where_now(kept: rk.Kept, name: str, ours: set[str]) -> str:
    """다른 창이 고친 파일 하나가 되돌린 뒤 어떻게 됐나. 직접 견줘 본 대로 적는다. `ours` 는 처음 커밋과 글이 같은 파일이다."""
    now = rk._long(os.path.join(kept.top, name))
    if not kept.copies.get(name):
        if os.path.lexists(now):
            return "다른 창이 지웠던 파일이 되돌리면서 되살아났습니다"
        return "폴더에서 지워진 그대로입니다"
    if name in kept.late:  # 판이 여럿이거나 뜬 때가 늦어 어느 글이 폴더에 남았는지 한마디로 말할 수 없다
        return "되돌리는 도중에도 다른 창이 고쳤습니다. 지금 폴더의 글이 맞는지 아래 사본과 견줘 보세요"
    plain = os.path.isfile(now) or os.path.islink(now)
    try:
        if os.path.isfile(now):
            open(now, "rb").close()  # 잠겨서 못 읽는 파일을 있는 것으로 치지 않게 먼저 열어 본다
        first = copies.slot(os.path.join(kept.top, kept.folder), name)
        stays = os.path.isdir(now) if name.endswith("/") else plain and rk._same(now, first)
    except OSError:
        return "지금 폴더에 있는지 확인하지 못했습니다. 아래 사본과 견줘 보세요"
    if stays:
        return "지금 폴더에 그대로 있습니다"
    if name in ours or not plain:
        return "되돌리면서 폴더에서는 사라졌습니다. 아래 사본에서 꺼내세요"
    return "사본을 뜬 뒤에 글이 또 바뀌었습니다. 지금 폴더의 글과 아래 사본을 견줘 보세요"


def _others_lines(git: rk.Git, kept: rk.Kept, start: rk.Start) -> list[str]:
    """다른 창이 고친 파일이 지금 어떻게 됐는지 같은 것끼리 묶어 적는다."""
    # 사본을 뜨기 전에 그쪽에서 스스로 커밋하거나 되돌린 파일은 뺀다
    names = [name for name in kept.others if name in kept.deleted or kept.copies.get(name)]
    if not names:
        return []
    ours = rk._as_start(git, kept.top, start.commit, names)
    groups: dict[str, list[str]] = {}
    for name in names:
        groups.setdefault(_where_now(kept, name, ours), []).append(name)
    return [
        f"그 사이 다른 창이 고친 것으로 보이는 파일: {', '.join(names)}",
        *(f"  {text}{': ' + ', '.join(some) if len(groups) > 1 else '.'}" for text, some in groups.items()),
    ]


def _copy_lines(kept: rk.Kept, label: str) -> list[str]:
    """사본이 어디에 어떤 꼴로 있는지."""
    if not kept.folder:
        return []
    lines = [f"{label}: {kept.folder}/"]
    if kept.many:
        lines.append(
            "  글이 또 바뀐 파일은 판마다 따로 떠 두었습니다. 첫 판은 사본 폴더 바로 아래에, 다음 판은 그 안의 "
            f"{rk.VERSION_DIR}2/ · {rk.VERSION_DIR}3/ … 에 있습니다: {', '.join(kept.many)}"
        )
    both = [name for name in kept.staged if name in kept.others]
    if both:
        lines.append(f"  `git add` 해 둔 판은 그 안의 {rk.STAGED_DIR}/ 에 따로 있습니다: {', '.join(both)}")
    return lines


def _why(conflicts: list[str]) -> str:
    return "최신 deploy 와 같은 곳을 고쳐 합치지 못했습니다." if conflicts else "최신 deploy 와 맞추다가 멈췄습니다."


def not_copied_text(
    git: rk.Git, root: str, start: rk.Start, kept: rk.Kept | None, exc: OSError, op: str | None,
) -> str:
    """사본을 못 떠서 멈춘 채로 둘 때의 알림 글."""
    lines = [
        "최신 deploy 와 맞추다가 멈췄습니다. 고치던 파일의 사본을 뜨지 못해 되돌리지 않고 멈춘 채로 두었습니다.",
        f"사본을 뜨지 못한 까닭: {exc}",
        f"지금 상태: {state_problem(git, root, start, op)}",
        *_dropped_lines(git, root, start, _made_since(git, root, start), True),
    ]
    if kept and kept.folder:
        lines.append(f"여기까지 뜬 사본(모두 들어 있지는 않습니다): {kept.folder}/")
    lines.append(
        "바로 `git rebase --abort` 를 하면 다른 창이 고치던 내용까지 사라집니다. "
        "`git status` 로 고쳐진 파일을 보고 다른 곳에 복사해 둔 뒤 되돌리세요."
    )
    return "\n".join(lines)


def overtaken_text(git: rk.Git, root: str, start: rk.Start, kept: rk.Kept, op: str | None) -> str:
    """되돌리기 바로 앞에서 보니 다른 창이 이 rebase 를 이어 갔을 때의 알림 글. 따라 하면 그 창의 일이 지워질 명령은 적지 않는다."""
    lines = [
        "최신 deploy 와 맞추다가 멈췄습니다. 되돌리려고 다시 보니 그 사이 다른 창이 이 rebase 를 이어서 하거나 "
        "커밋을 했습니다. 그래서 되돌리지 않고 그대로 두었습니다.",
        f"지금 상태: {state_problem(git, root, start, op) or '커밋과 가지가 맞추기 전과 같습니다'}",
    ]
    if kept.began:
        lines.append(
            "그 전에 이 명령이 부른 `git reset --merge` 가 거절당하면서 폴더의 파일을 일부 바꿔 놓았을 수 있습니다. "
            "아래 사본과 견줘 보세요."
        )
    lines += _copy_lines(kept, "되돌리기 전에 떠 둔 사본")
    lines.append(
        "그 창의 일이 끝났는지 확인한 뒤 다시 이 명령을 부르세요. "
        "여기서 `git reset` 이나 `git rebase --abort` 를 하면 그 창이 한 일이 지워집니다."
    )
    return "\n".join(lines)


def _in_the_way(git: rk.Git, kept: rk.Kept, start: rk.Start) -> tuple[list[str], list[str]]:
    """되돌리는 명령을 막는 파일과, 앞서 실패한 명령이 처음 커밋의 글로 바꿔 놓은 파일. 지금 폴더를 다시 보고 가린다."""
    try:
        codes = rk._changed(git, kept.top)
        blocking = rk._untracked(git, kept.top, start.commit)
        moves = rk._names(rk._out(git, kept.top, "diff", "--name-only", "--no-renames", "-z", "HEAD", start.commit))
    except OSError:
        return [], []
    # `reset --merge` 는 폴더의 글이 index 와 다른 파일을 바꿔야 할 때 거절한다
    stuck = [
        name for name, code in codes.items()
        if code not in rk._CONFLICT_CODES and code[1] in "MT" and (code[0] != " " or name in moves)
    ]
    ours = rk._as_start(git, kept.top, start.commit, stuck)
    return blocking + [name for name in stuck if name not in ours], [name for name in stuck if name in ours]


def _quoted(name: str) -> str:
    return f'"{name}"' if " " in name else name


def _blocked_lines(git: rk.Git, kept: rk.Kept, start: rk.Start, undone: rk.Undone) -> list[str]:
    """`rebase --abort` 까지 막혔을 때 할 일. 막은 파일을 치우고 남은 명령을 하게 한다."""
    blocking, half = _in_the_way(git, kept, start)
    also = "다른 프로그램이 열어 둔 파일이 있으면 그 프로그램도 닫고"
    if blocking:
        lines = [
            f"git 이 덮지 못하고 막은 파일: {', '.join(blocking)}",
            f"이 파일을 다른 곳으로 옮기고({also}) 아래 명령을 차례로 한 뒤 다시 이 명령을 부르세요.",
        ]
    else:
        lines = [f"위에 git 이 남긴 글에 적힌 까닭을 풀고({also}) 아래 명령을 차례로 한 뒤 다시 이 명령을 부르세요."]
    lines.append("`git status` 가 권하더라도 `git rebase --abort` 는 쓰지 마세요. 다른 창이 고치던 내용까지 지웁니다.")
    if half:  # 이 줄이 없으면 아래 `reset --merge` 가 git 이 스스로 바꿔 놓은 파일에 걸려 또 거절된다
        lines.append(f"  git restore --staged --source={start.commit} -- {' '.join(_quoted(name) for name in half)}")
    return lines + [f"  {command}" for command in undone.todo]


def _next_lines(undone: rk.Undone, failed: bool, conflicts: list[str], onto: str) -> list[str]:
    """이제 무엇을 하면 되는지."""
    if undone.todo:
        when = "다른 창의 git 명령이 끝난 뒤" if rk._LOCK_MARK in undone.error else "위에 적힌 까닭을 푼 뒤"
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


def undone_text(
    git: rk.Git, root: str, start: rk.Start, kept: rk.Kept, undone: rk.Undone, op: str | None, onto: str,
) -> str:
    """되돌리는 명령을 다 부른 뒤의 알림 글. 커밋 · 가지 · 진행 중인 rebase 를 다시 보고 사실대로 적는다."""
    made = _made_since(git, root, start)
    problem = state_problem(git, root, start, op)
    riding = bool(problem) and not undone.error and _tip_moved(git, root, start, op, made)
    failed = bool(undone.error or problem) and not riding
    lines = [f"{_why(kept.conflicts)} {'되돌리지 못했습니다.' if failed else '올리기 전 상태로 되돌렸습니다.'}"]
    if failed:
        lines.append(f"지금 상태: {problem or '커밋과 가지는 처음과 같지만 되돌리는 명령이 실패했습니다'}")
    if kept.conflicts:
        lines.append(f"부딪힌 파일: {', '.join(kept.conflicts)}")
    lines += _others_lines(git, kept, start) + _copy_lines(kept, "사본")
    if riding:
        lines += _riding_lines(git, root, start, made)
    lines += _dropped_lines(git, root, start, made, failed)
    if undone.error:
        lines.append(f"되돌리다 git 이 남긴 글:\n{undone.error}")
    if undone.blocked:
        return "\n".join(lines + _blocked_lines(git, kept, start, undone))
    return "\n".join(lines + _next_lines(undone, failed, kept.conflicts, onto))
