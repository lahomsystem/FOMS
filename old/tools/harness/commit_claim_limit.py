"""명령 뒤 훅이 주인 없는 커밋을 어디까지 내 것으로 적어도 되는지 가른다(2026-12-22 다시 검토 다2-1).

같은 폴더에서 두 창이 거의 동시에 커밋하면 두 커밋이 모두 원장에 없는 채로 한쪽 창의 명령 뒤 훅이 돈다. 예전에는 그 훅이
"기다려도 주인이 안 생겼으니 내 것"이라며 둘을 다 가져갔고, 뒤 창은 자기 커밋을 잃었다. 남의 커밋을 내 것으로 적느니
적지 않는 쪽이 낫다. 적지 못한 커밋은 푸시 도구가 "원장에 없는 커밋"으로 멈춰 알린다.

아직 누구 것으로도 적히지 않은 커밋을 세 가지로 거른다.

1. 명령 출력에 `[가지 번호]` 로 찍힌 커밋은 이 명령이 만든 것이 분명하다. 늘 적는다.
2. 그 커밋보다 나중에 생긴 커밋이 다른 창의 것으로 적혀 있으면 적지 않는다. 그 창의 훅이 내 커밋을 자기 것으로 잘못
   적었을 수 있는데, 그때 내가 남은 커밋을 가져가면 두 창이 서로 남의 커밋을 나눠 갖게 된다.
3. 남은 것이 이 명령의 커밋 동작(`git commit` · `git merge`)으로 만들 수 있는 수보다 많으면 하나도 적지 않는다.
   이번 명령 구간에서 이미 내 것으로 적힌 커밋과 부딪히지 않은 merge 는 그 수에서 먼저 뺀다.

셀 수 없는 명령은 3번을 건너뛴다(예전 그대로 메운다). `git revert` 는 한 번에 커밋 여럿을 만들고, 반복문 안의 커밋은
몇 번 도는지 알 수 없다. `git cherry-pick` 이 있는 명령에서 들여온 커밋도 범위를 주면 여럿이라 세지 않고 그대로 적는다.
"""
from __future__ import annotations

import re

#: 따옴표로 싼 글. 커밋 메시지에 적힌 `git commit` 을 동작으로 세지 않으려고 지운다.
_QUOTED_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'[^\']*\'')
#: 같은 동작을 여러 번 돌리는 낱말. 있으면 커밋을 몇 개 만들지 셀 수 없다.
_REPEAT_RE = re.compile(r"(?:^|[;&|(\n]|\bdo\b|\bthen\b)\s*(?:for|while|until)\b|\bxargs\b|\s-exec(?:dir)?\b")
#: git 이 커밋을 만들고 찍는 줄 — `[deploy 1a2b3c4] 제목` · `[detached HEAD 1a2b3c4] 제목`.
_PRINTED_RE = re.compile(r"\[[^\[\]\n]*\s([0-9a-f]{7,40})\]")
#: 한 번에 커밋을 하나만 만드는 동작.
_ONE_COMMIT_ACTIONS = ("commit", "merge")

_Row = tuple[str, str, str]


def action_budget(command: str, action_re: re.Pattern[str]) -> tuple[int | None, bool]:
    """``(이 명령의 커밋 동작이 만들 수 있는 커밋 수, cherry-pick 동작이 있나)``. 셀 수 없으면 수가 None 이다.

    heredoc 본문과 따옴표 안의 글은 빼고 센다. 그렇게 해서 동작이 하나도 안 남으면(`bash -c "git commit …"`)
    원래 글에서 센다. ``action_re`` 는 `record_git_commit_ledger._GIT_ACTION_RE` 다.
    """
    from guard_policy import _strip_heredoc_bodies  # type: ignore[import-not-found]

    text = (command or "").replace("\r\n", "\n").replace("\r", "\n")
    bare = _QUOTED_RE.sub(" Q ", _strip_heredoc_bodies(text))
    actions = [m.group(1) for m in action_re.finditer(bare)] or [m.group(1) for m in action_re.finditer(text)]
    picks = "cherry-pick" in actions
    if "revert" in actions or _REPEAT_RE.search(bare):
        return None, picks
    return sum(action in _ONE_COMMIT_ACTIONS for action in actions), picks


def _short(shas: list[str]) -> str:
    return " · ".join(sha[:10] for sha in shas)


def keep_certain(
    project_root: str,
    session_id: str | None,
    roots: list[str],
    budget: tuple[int | None, bool],
    output: str,
    found: tuple[list[str], list[str]],
    reflog: list[_Row],
    writing: tuple[list[str], list[str]],
    ff_pick: str,
) -> tuple[list[str], list[str]]:
    """적기로 한 번호(``writing`` = 만든 것 · 들여온 것)에서 이 창 것인지 알 수 없는 것을 뺀다. 뺀 까닭은 원장 로그에 남긴다.

    파라미터:
        roots: 원장이 놓인 폴더들. 기다리는 사이 바뀌었을 수 있어 여기서 다시 읽는다.
        budget: `action_budget` 이 돌려준 값.
        output: 명령 출력(stdout · stderr).
        found: 이번 명령 구간의 커밋 줄 후보 ``(만든 것, 들여온 것)``. 이미 적힌 것도 들어 있다.
        reflog: HEAD reflog(새것부터). 어느 커밋이 나중인지, amend · merge 줄인지 본다.
        ff_pick: `git cherry-pick --ff` 가 남기는 reflog 글. 그 줄의 커밋은 주인이 따로 있는 것이 당연하다.
    """
    from session_commit_ledger import _ledger_log, load_ledger, normalize_session_id, owner_of  # type: ignore[import-not-found]

    count, picks = budget
    ledgers = [load_ledger(root) for root in roots]
    me = normalize_session_id(session_id)
    place: dict[str, int] = {}
    for index, row in enumerate(reflog):
        place.setdefault(row[0], index)
    forwarded = {row[0] for row in reflog if row[2] == ff_pick}
    merged = {row[0] for row in reflog if "Merge made by" in row[2]}
    amended = {row[0] for row in reflog if row[2].startswith("commit (amend)")}
    to_write = {*writing[0], *writing[1]}

    used = 0
    pending: list[str] = []
    foreign: list[str] = []
    for sha in dict.fromkeys([*found[0], *found[1]]):
        if sha in forwarded:
            continue
        owners = [owner for owner in (owner_of(ledger, sha) for ledger in ledgers) if owner]
        if any(owner[0] != me for owner in owners):
            foreign.append(sha)
        elif picks and sha in found[1]:
            continue  # cherry-pick 명령이 들여온 것 — 세지 않고 그대로 적는다
        elif owners or sha in merged or (sha in amended and sha not in to_write):
            used += 1
        elif sha in to_write:
            pending.append(sha)

    printed = [m.group(1) for m in _PRINTED_RE.finditer(output or "")]
    named = [sha for sha in pending if any(sha.startswith(short) for short in printed)]
    newest_foreign = min(foreign, key=lambda sha: place.get(sha, len(reflog)), default=None)
    under = [
        sha for sha in pending
        if sha not in named and newest_foreign and place.get(sha, -1) > place.get(newest_foreign, len(reflog))
    ]
    rest = [sha for sha in pending if sha not in named and sha not in under]
    room = None if count is None else max(count - used - len(named), 0)
    over = rest if room is not None and len(rest) > room else []
    if under and newest_foreign:
        _ledger_log(project_root, (
            f"명령 뒤 훅: {_short(under)} 는 그 뒤에 생긴 커밋 {newest_foreign[:10]} 가 이미 다른 창의 것으로 적혀 있어 "
            f"이 창({me})의 커밋인지 알 수 없습니다. 적지 않았습니다."
        ))
    if over:
        _ledger_log(project_root, (
            f"명령 뒤 훅: 아직 누구 것으로도 적히지 않은 커밋이 {len(over)}개({_short(over)})인데 이 명령이 더 만들 수 있는 "
            f"커밋은 {room}개라서 어느 것이 이 창({me})의 커밋인지 알 수 없습니다. 적지 않았습니다. "
            "다른 창이 같은 폴더에서 거의 동시에 커밋한 것으로 보입니다."
        ))
    dropped = {*under, *over}
    return [sha for sha in writing[0] if sha not in dropped], [sha for sha in writing[1] if sha not in dropped]
