"""git commit(· cherry-pick · revert · merge) 성공 시 세션 레저에 그 커밋을 기록하는 공용 헬퍼."""
from __future__ import annotations

import os
import re
import sys
import time
from pathlib import Path

import commit_claim_limit
import git_dirs
import post_rewrite_hook
from effective_repo import _git

#: reflog 로 "방금 커밋했다"를 인정하는 창(초). `git commit -q` 는 성공 출력이 없다.
JUST_COMMITTED_WINDOW_SECONDS = 300


#: 원장에 적는 git 동작. `git -C <폴더> commit` · `git -c 이름=값 commit` 처럼 전역 옵션이 사이에 껴도 알아본다 —
#: 예전에는 글자 "git commit" 이 붙어 있을 때만 적어, 그런 커밋이 푸시 가드에 "레저 없음"으로 걸렸다(2026-12-02).
_GIT_ACTION_RE = re.compile(
    r"""\bgit(?:\s+(?:-[Cc]\s+(?:"[^"]*"|'[^']*'|\S+)|--[\w-]+(?:=\S+)?))*\s+(commit|cherry-pick|revert|merge)\b"""
)
_HELP_RE = re.compile(r"\s(-h|--help)\b")
#: `git cherry-pick --ff` 가 HEAD 만 옮긴 줄. git 이 `post-commit` 을 부르지 않는다.
_FF_PICK = "cherry-pick: fast-forward"
#: 명령 전 HEAD 를 모를 때 `post-commit` 훅이 깔려 있어도 적는 cherry-pick 은 위 줄뿐이라는 표시.
_FF_PICK_ONLY = "cherry-pick --ff"
#: rebase 가 도는 동안 HEAD reflog 에 남는 줄 — `rebase (start): …` · `pull --rebase … (finish): …`. 괄호 안이 단계다.
_REBASE_LINE_RE = re.compile(r"(?:rebase|pull)\b.*? \((\w+)\): ")
#: 아직 안 적힌 커밋이 있을 때 다른 창의 `post-commit` 을 기다리는 횟수와 간격(초). 합쳐 1초다.
_OWNER_WAITS = 4
_OWNER_WAIT_SECONDS = 0.25


def _without_help_parts(text: str) -> str:
    """도움말을 부르는 토막(`git commit --help`)을 뺀 명령. 낱말 하나가 통째로 `-h` · `--help` 일 때만 도움말로 친다.

    따옴표 안의 글과 heredoc 본문(커밋 메시지)은 보지 않는다. 메시지에 ` --help` 가 있다고 커밋을 안 적던 것을
    고쳤다(설계서 2026-12-22). 토막을 나누는 함수는 가드 것을 빌리고, 그 글자가 있을 때만 불러온다.
    """
    from guard_policy import _split_segments, _strip_heredoc_bodies, _tokenize  # type: ignore[import-not-found]

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    parts = _split_segments(_strip_heredoc_bodies(normalized))
    return "\n".join(p for p in parts if not any(w.strip("()") in ("-h", "--help") for w in _tokenize(p)))


def recorded_git_actions(command: str) -> tuple[str, ...]:
    """명령 안의 원장 기록 대상 git 동작(나온 순서, 중복 없음) — commit · cherry-pick · revert · merge."""
    text = command or ""
    if _HELP_RE.search(text):
        text = _without_help_parts(text)
    return tuple(dict.fromkeys(m.group(1) for m in _GIT_ACTION_RE.finditer(text)))


def looks_like_git_commit(command: str) -> bool:
    """명령이 git commit 실행으로 보이면 True."""
    return "commit" in recorded_git_actions(command)


def commit_succeeded(output: str) -> bool:
    """커밋 성공 출력 휴리스틱 — 성공 글(`files changed` · `[브랜치 sha]`)이 있을 때만 True. 실패 글은 `_FAILED_MARKERS`."""
    text = output or ""
    low = text.lower()
    return "files changed" in low or "file changed" in low or bool(re.search(r"\[[\w/.\-]+\s+[0-9a-f]{7,}\]", text))


#: git 이 커밋을 못 만들었을 때 찍는 글. `no changes added to commit` · `nothing added to commit` 은 `-q` 여도 찍힌다.
_FAILED_MARKERS = (
    "nothing to commit",
    "clean working tree",
    "error:",
    "fatal:",
    "no changes added to commit",
    "nothing added to commit",
)

#: `_head_reflog` 한 줄 — (커밋 번호, `HEAD@{<unix 초>}`, 동작 글 `%gs`).
_ReflogRow = tuple[str, str, str]
_FRESH_SCAN_ROWS = 50
_SELECTOR_RE = re.compile(r"HEAD@\{(\d+)\}")


def _failed_output(output: str) -> bool:
    low = (output or "").lower()
    return any(m in low for m in _FAILED_MARKERS)


def _head_reflog(repo_root: str) -> list[_ReflogRow] | None:
    """HEAD reflog 맨 위 500줄(최근 것부터). 한 훅 실행에서 한 번만 읽어 아래 함수들에 넘긴다. 못 읽으면 None.

    먼저 `.git` 안 reflog 파일을 바로 읽는다(`git_dirs.head_reflog` — git 과 같은 답, 커밋 뒤 훅에서 git 하나
    80~110ms 를 덜었다, 2026-12-17). 그렇게 못 읽으면 예전처럼 git 에 묻는다.
    """
    rows_from_file = git_dirs.head_reflog(repo_root, 500)
    if rows_from_file is not None:
        return rows_from_file
    out = _git(repo_root, "log", "-g", "-n", "500", "--date=unix", "--format=%H%x09%gd%x09%gs", "HEAD")
    if out is None:
        return None
    rows: list[_ReflogRow] = []
    for line in out.splitlines():
        sha, selector, subject = [*line.split("\t", 2), "", ""][:3]
        rows.append((sha, selector, subject))
    return rows


def just_committed(
    repo_root: str, now: float | None = None, reflog: list[_ReflogRow] | None = None
) -> bool:
    """HEAD reflog 맨 위가 방금(창 안) 생긴 commit 이면 True.

    `git commit -q`(에이전트 기본)는 "files changed"·`[branch sha]` 를 찍지 않아 출력 휴리스틱이
    성공을 못 알아봤다 — 그 커밋은 원장에 안 적혀 푸시 가드가 "레저 없음"으로 물었다(2026-11-03).
    """
    rows = _head_reflog(repo_root) if reflog is None else reflog
    match = _SELECTOR_RE.fullmatch(rows[0][1]) if rows else None
    if not match or not rows[0][2].startswith("commit"):
        return False
    age = (time.time() if now is None else now) - int(match.group(1))
    return 0 <= age <= JUST_COMMITTED_WINDOW_SECONDS


def fresh_action_shas(
    repo_root: str, actions: tuple[str, ...], now: float | None = None, reflog: list[_ReflogRow] | None = None
) -> tuple[list[str], list[str]]:
    """방금(창 안) HEAD reflog 맨 위에 잇달아 생긴 cherry-pick · revert · merge 커밋 — ``(만든 것, 들여온 것)``.

    * revert · merge 커밋(``Merge made by`` — fast-forward 는 남의 커밋으로 HEAD 만 옮긴 것이라 뺀다)은 이 세션이 만든 것.
    * cherry-pick 커밋은 들여온 것(원장의 ``imported``).
    맨 위부터 보다가 해당 동작이 아니거나 창을 벗어난 줄에서 멈춘다 — 그 아래는 이 명령이 만든 것이 아니다.
    """
    rows = _head_reflog(repo_root) if reflog is None else reflog
    clock = time.time() if now is None else now
    wanted = tuple(a for a in actions if a != "commit")
    made: list[str] = []
    imported: list[str] = []
    for sha, selector, subject in (rows or [])[:_FRESH_SCAN_ROWS]:
        match = _SELECTOR_RE.fullmatch(selector)
        kind = _reflog_kind(subject, wanted)
        if not match or not 0 <= clock - int(match.group(1)) <= JUST_COMMITTED_WINDOW_SECONDS or kind is None:
            break
        (imported if kind == "imported" else made).append(sha)
    return made, imported


def _reflog_kind(subject: str, actions: tuple[str, ...]) -> str | None:
    """reflog 한 줄(`%gs`)이 이 명령의 동작이 만든 것이면 ``"made"`` / ``"imported"``, 아니면 None."""
    if "cherry-pick" in actions and subject.startswith(("cherry-pick", "commit (cherry-pick)")):
        return "imported"
    if _FF_PICK_ONLY in actions and subject == _FF_PICK:
        return "imported"
    if "commit" in actions and subject.startswith("commit") and not subject.startswith("commit (cherry-pick)"):
        return "made"
    if "revert" in actions and subject.startswith("revert"):
        return "made"
    if "merge" in actions and subject.startswith("merge ") and "Merge made by" in subject:
        return "made"
    return None


def commits_since(
    repo_root: str, pre_head: str, actions: tuple[str, ...], reflog: list[_ReflogRow] | None = None
) -> tuple[list[str], list[str]] | None:
    """명령이 돌기 전 HEAD(``pre_head``) 뒤에 HEAD reflog 에 생긴 줄만 — ``(만든 것, 들여온 것)``(오래된 것부터).

    reflog 를 위에서부터 ``pre_head`` 가 나올 때까지만 내려간다. HEAD 가 그대로면 둘 다 비어 있다.
    ``pre_head`` 가 빈 글자면(그때 커밋이 없던 저장소) 끝까지 센다. 적어 둔 HEAD 를 reflog 에서 못 찾거나
    git 이 실패하면 None — 호출부가 옛 방식으로 돌아간다.
    """
    rows = _head_reflog(repo_root) if reflog is None else reflog
    if rows is None:
        return None
    made: list[str] = []
    imported: list[str] = []
    found = not pre_head
    for sha, _selector, subject in rows:
        if pre_head and sha == pre_head:
            found = True
            break
        kind = _reflog_kind(subject, actions)
        if kind == "made":
            made.append(sha)
        elif kind == "imported":
            imported.append(sha)
    if not found:
        return None
    made.reverse()
    imported.reverse()
    return made, imported


def _rows_since(rows: list[_ReflogRow], pre_head: str) -> list[_ReflogRow] | None:
    """``pre_head`` 뒤에 생긴 줄만(최근 것부터). 빈 글자면 전부, reflog 에서 못 찾으면 None."""
    if not pre_head:
        return rows
    return next((rows[:i] for i, row in enumerate(rows) if row[0] == pre_head), None)


def _outside_rebase(rows: list[_ReflogRow], count: int) -> list[_ReflogRow]:
    """최근 ``count`` 줄에서 rebase 가 도는 동안 생긴 줄을 뺀 것. 바뀐 번호는 `post-rewrite` 가 잇는다.

    멈춘 rebase 를 `git commit` 으로 풀면 그 줄은 보통 커밋과 똑같이 `commit:` 이라, 남의 커밋을 옮기다 풀어도 내가 만든
    것처럼 보인다. rebase 는 앞 명령에서 시작했을 수 있으니 ``count`` 밖의 줄부터 차례로 읽어 온다. `rebase (finish)` ·
    `(abort)` 말고 `checkout: moving from` 줄도 끝으로 본다 — 멈춘 rebase 를 잊거나 `--quit` 으로 버리고 다른 가지로
    옮긴 뒤의 커밋은 적어야 한다.
    """
    kept: list[_ReflogRow] = []
    inside = False
    for index in range(len(rows) - 1, -1, -1):
        subject = rows[index][2]
        step = _REBASE_LINE_RE.match(subject)
        if step:
            inside = step.group(1) not in ("finish", "abort")
        elif subject.startswith("checkout: moving from "):
            inside = False
        elif not inside and index < count:
            kept.append(rows[index])
    kept.reverse()
    return kept


def _legacy_shas(
    project_root: str, actions: tuple[str, ...], output: str, reflog: list[_ReflogRow] | None
) -> tuple[list[str], list[str]]:
    """적어 둔 HEAD 가 없을 때의 옛 방식 — 출력 글과 "5분 안 reflog 맨 위"로 어림한다."""
    made: list[str] = []
    imported: list[str] = []
    if "commit" in actions and (
        commit_succeeded(output) or (not _failed_output(output) and just_committed(project_root, reflog=reflog))
    ):
        sha = _git(project_root, "rev-parse", "HEAD")
        if sha:
            made.append(sha)
    if set(actions) - {"commit"}:
        more_made, imported = fresh_action_shas(project_root, actions, reflog=reflog)
        made.extend(more_made)
    return made, imported


def _amend_olds(repo_root: str, shas: list[str], reflog: list[_ReflogRow] | None = None) -> dict[str, str]:
    """``shas`` 가운데 `git commit --amend` 로 생긴 커밋의 고치기 전 커밋 — ``{새 번호: 옛 번호}``.

    HEAD reflog 에서 `commit (amend)` 줄 바로 아래 줄이 고치기 전 HEAD 다. 옛 번호를 못 찾으면 빈 글자(주인 없음으로 친다).
    reflog 를 못 읽으면 빈 dict(amend 인지 모르니 그대로 둔다).
    """
    rows = _head_reflog(repo_root) if reflog is None else reflog
    if not shas or not rows:
        return {}
    found: dict[str, str] = {}
    for index, (sha, _selector, subject) in enumerate(rows):
        if subject.startswith("commit (amend)") and sha in shas:
            found[sha] = rows[index + 1][0] if index + 1 < len(rows) else ""
    return found


def _split_amends(
    session_id: str | None, roots: list[str], repo_root: str, made: list[str], reflog: list[_ReflogRow] | None
) -> tuple[list[str], list[str]]:
    """amend 로 생긴 커밋은 고치기 전 커밋이 이 세션 것일 때만 같은 칸에 적는다(설계서 2026-12-09 F2) —
    ``(만든 것으로 적을 번호, 들여온 것으로 적을 번호)``. 남의 것이거나 주인이 없으면 어느 쪽에도 안 넣는다.
    """
    from session_commit_ledger import load_ledger, normalize_session_id, owner_of  # type: ignore[import-not-found]

    olds = _amend_olds(repo_root, made, reflog)
    if not olds:
        return made, []
    ledgers = [load_ledger(root) for root in roots]
    me = normalize_session_id(session_id)
    kept: list[str] = []
    imported: list[str] = []
    for sha in made:
        if sha not in olds:
            kept.append(sha)
            continue
        if olds[sha] in made:  # 같은 명령에서 방금 만든 커밋을 바로 고친 것 — 앞의 것이 내 것이면 내 것
            if olds[sha] in kept:
                kept.append(sha)
            continue
        owners = [owner_of(ledger, olds[sha]) for ledger in ledgers] if olds[sha] else []
        mine = next((o for o in owners if o and o[0] == me), None)
        if mine is not None:
            (imported if mine[1] == "imported" else kept).append(sha)
    return kept, imported


def _left_for_command_hook(actions: tuple[str, ...]) -> tuple[str, ...]:
    """`post-commit` 훅이 깔려 있고 명령 전 HEAD 를 모를 때 적을 것 — git 이 그 훅을 부르지 않는 동작만 남긴다.

    부딪히지 않은 merge 와 `cherry-pick --ff` 다. 나머지는 커밋하는 순간 이미 적혔고(`record_post_commit.py`),
    어디부터 이 명령이 한 일인지 모르는 채 어림하면 남이 한 커밋까지 내 것으로 적는다.
    """
    left = {"merge": "merge", "cherry-pick": _FF_PICK_ONLY}
    return tuple(left[a] for a in actions if a in left)


def _scan(
    rows: list[_ReflogRow], since: list[_ReflogRow], actions: tuple[str, ...], hooked: bool
) -> tuple[list[str], list[str]]:
    """명령이 도는 동안 생긴 줄(``since``)에서 적을 후보 — ``(만든 것, 들여온 것)``.

    `post-commit` 이 깔려 있으면(``hooked``) 그 훅이 적었어야 할 줄을 명령 글과 상관없이 모두 본다. `git revert --continue`
    나 부딪힌 cherry-pick 을 끝낸 `git commit` 처럼 명령 글과 줄의 이름이 다른 것도 메우기 위해서다. git 이 그 훅을 부르지
    않는 두 동작(부딪히지 않은 merge · `cherry-pick --ff`)은 명령에 그 동작이 있을 때만 본다.
    """
    if hooked:
        since = _outside_rebase(rows, len(since))
        if "cherry-pick" not in actions:
            since = [row for row in since if row[2] != _FF_PICK]
        actions = ("commit", "cherry-pick", "revert", *(a for a in actions if a == "merge"))
    return commits_since("", "", actions, since) or ([], [])


def _sort_by_owner(
    session_id: str | None,
    roots: list[str],
    repo_root: str,
    found: tuple[list[str], list[str]],
    reflog: list[_ReflogRow] | None,
    hooked: bool,
) -> tuple[list[str], list[str], bool]:
    """후보를 원장과 맞춰 본다 — ``(만든 것으로 적을 것, 들여온 것으로 적을 것, 아직 아무 데도 없는 것이 있나)``.

    어느 원장에든 다른 창의 것으로 적혀 있으면 뺀다. `cherry-pick --ff` 만은 예외다. 남의 커밋으로 HEAD 를 옮긴 것이라
    주인이 따로 있는 것이 당연하다. `post-commit` 이 깔려 있으면 모든 원장에 이미 내 것인 것도 빼고, 한쪽에만 있으면
    다른 쪽에도 같은 칸으로 적게 한다. git 이 `post-commit` 을 부르지 않는 줄은 "아직 없는 것"으로 치지 않는다.
    """
    from session_commit_ledger import load_ledger, normalize_session_id, owner_of, sha_in_list  # type: ignore[import-not-found]

    ledgers = [load_ledger(root) for root in roots]
    me = normalize_session_id(session_id)
    picked = {row[0] for row in reflog or [] if row[2] == _FF_PICK}
    silent = picked | {row[0] for row in reflog or [] if "Merge made by" in row[2]}

    def owners(sha: str) -> list[tuple[str, str]]:
        return [owner for owner in (owner_of(ledger, sha) for ledger in ledgers) if owner]

    made = [sha for sha in found[0] if all(owner[0] == me for owner in owners(sha))]
    imported = [sha for sha in found[1] if sha in picked or all(owner[0] == me for owner in owners(sha))]
    made, amended = _split_amends(session_id, roots, repo_root, made, reflog)
    imported = [*imported, *amended]
    if not hooked:
        return made, imported, False

    mine = [ledger["sessions"].get(me) or {} for ledger in ledgers]
    fields: dict[str, str] = {}
    lone = False
    for sha, field in [*((s, "shas") for s in made), *((s, "imported") for s in imported)]:
        held = [next((f for f in ("shas", "imported") if sha_in_list(sha, entry.get(f) or [])), None) for entry in mine]
        if not all(held):
            fields[sha] = next(filter(None, held), field)
            lone = lone or (not any(held) and sha not in silent)
    return [s for s, f in fields.items() if f == "shas"], [s for s, f in fields.items() if f == "imported"], lone


def write_ledgers(
    project_root: str, main_root: str | None, session_id: str | None, made: list[str], imported: list[str]
) -> bool:
    """커밋한 폴더와 메인의 원장에 적는다 — 명령 뒤 훅과 `post-commit` 훅이 함께 쓴다. 모두 적혔으면 True.

    원장마다 한 번 읽고 한 번 저장한다. 한 원장에서 오류가 나도 그 원장 로그에 남기고 나머지 원장은 마저 적는다.
    """
    import session_commit_ledger as ledger  # type: ignore[import-not-found]

    written = True
    for root in _ledger_roots(project_root, main_root):
        try:
            done = ledger.append_many(root, session_id, made, imported, made_in=project_root)
        except Exception as exc:  # noqa: BLE001 - 원장 하나가 고장 나도 다른 원장은 적는다
            shas = " · ".join(sha[:10] for sha in [*made, *imported])
            ledger._ledger_log(root, f"{shas} 를 이 원장에 적지 못했습니다({type(exc).__name__}: {exc}).")
            done = False
        written = done and written
    return written


def _ledger_roots(project_root: str, main_root: str | None) -> list[str]:
    """적을 폴더들 — 커밋한 폴더, 그 저장소의 진짜 메인 폴더, 부른 쪽이 메인이라고 넘긴 폴더(같은 폴더는 한 번만).

    작업 폴더에서 연 창은 자기 폴더를 메인이라고 넘긴다. 그것만 믿으면 메인 원장이 비어, 메인에서 푸시 · 승격 도구를
    돌릴 때 그 창의 커밋을 찾지 못한다(2026-12-22 다시 검토). 진짜 메인은 `.git` 을 읽어 찾는다.
    """
    real_main = post_rewrite_hook.main_tree(Path(project_root))
    seen: dict[str, str] = {}
    for root in (project_root, str(real_main) if real_main else None, main_root):
        if root:
            seen.setdefault(os.path.normcase(os.path.realpath(root)), root)
    return list(seen.values())


def record_head_commit(
    project_root: str,
    session_id: str | None,
    command: str,
    output: str,
    *,
    main_root: str | None = None,
    pre_head: str | None = None,
) -> bool:
    """성공한 git commit 이면 project_root 저장소의 HEAD 를 레저에 기록. 기록 시 True.

    project_root 가 워크트리면 그 워크트리 레저(deploy_push_scope 가 union 으로 읽는 곳)에
    적고, main_root 가 다르면 메인 레저의 같은 세션 키에도 적는다 — 승격 도구
    (`promote_own_to_production --session-id`)가 어디서 돌든 이 창의 커밋을 찾게 한다.

    ``pre_head`` 는 명령이 돌기 전 HEAD(`pre_command_head`) — 있으면 그 뒤에 생긴 reflog 줄만 적고
    출력 글은 보지 않는다(실패한 명령 뒤 남의 커밋을 내 것으로 적던 것을 막는다, 2026-12-09).
    빈 글자는 "그때 커밋이 아직 없던 저장소"이고, None 이면 옛 방식으로 어림한다.

    git `post-commit` 훅이 깔려 있어도 다시 훑는다. 창 번호가 없거나 파이썬을 못 찾으면 그 훅이 적지 못하는데, 여기서
    메우지 않으면 그 커밋은 영영 빠진다(2026-12-22 검토). 이미 적힌 것은 건너뛰고, 아무 데도 없는 것이 있으면 다른
    창의 훅이 적는 중일 수 있으니 1초까지 기다려 본다. 그래도 주인이 없으면 이 창 것이 분명한 것만 적는다
    (`commit_claim_limit` — 이 명령이 만들 수 있는 수보다 많으면 하나도 적지 않는다). ``pre_head`` 를 모르면 어디부터
    볼지 알 수 없으므로 git 이 그 훅을 부르지 않는 동작(부딪히지 않은 merge · `cherry-pick --ff`)만 적는다.
    """
    actions = recorded_git_actions(command)
    if not actions:
        return False
    hooked = post_rewrite_hook.post_commit_installed(project_root)
    harness = os.path.join(main_root or project_root, "tools", "harness")
    if harness not in sys.path:
        sys.path.insert(0, harness)

    reflog = _head_reflog(project_root)  # 한 훅 실행에서 한 번만 읽는다
    since = _rows_since(reflog, pre_head) if pre_head is not None and reflog is not None else None
    scanned = reflog is not None and since is not None
    if reflog is not None and since is not None:
        found = _scan(reflog, since, actions, hooked)
    else:
        left = _left_for_command_hook(actions) if hooked else actions
        found = _legacy_shas(project_root, left, output, reflog) if left else ([], [])
    if not any(found):
        return False
    roots = _ledger_roots(project_root, main_root)
    for waits_left in range(_OWNER_WAITS, -1, -1):
        made, imported, lone = _sort_by_owner(session_id, roots, project_root, found, reflog, hooked)
        if not lone or not waits_left:
            break
        time.sleep(_OWNER_WAIT_SECONDS)
    if hooked and scanned and reflog is not None and (made or imported):
        budget = commit_claim_limit.action_budget(command, _GIT_ACTION_RE)
        made, imported = commit_claim_limit.keep_certain(
            project_root, session_id, roots, budget, output, found, reflog, (made, imported), _FF_PICK
        )
    if not made and not imported:
        return False
    return write_ledgers(project_root, main_root, session_id, made, imported)
