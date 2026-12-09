"""git commit(· cherry-pick · revert · merge) 성공 시 세션 레저에 그 커밋을 기록하는 공용 헬퍼."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time

#: reflog 로 "방금 커밋했다"를 인정하는 창(초). `git commit -q` 는 성공 출력이 없다.
JUST_COMMITTED_WINDOW_SECONDS = 300


#: 원장에 적는 git 동작. `git -C <폴더> commit` · `git -c 이름=값 commit` 처럼 전역 옵션이 사이에 껴도 알아본다 —
#: 예전에는 글자 "git commit" 이 붙어 있을 때만 적어, 그런 커밋이 푸시 가드에 "레저 없음"으로 걸렸다(2026-12-02).
_GIT_ACTION_RE = re.compile(
    r"""\bgit(?:\s+(?:-[Cc]\s+(?:"[^"]*"|'[^']*'|\S+)|--[\w-]+(?:=\S+)?))*\s+(commit|cherry-pick|revert|merge)\b"""
)
_HELP_RE = re.compile(r"\s(-h|--help)\b")


def recorded_git_actions(command: str) -> tuple[str, ...]:
    """명령 안의 원장 기록 대상 git 동작(나온 순서, 중복 없음) — commit · cherry-pick · revert · merge."""
    text = command or ""
    if _HELP_RE.search(text):  # 도움말/드라이런성 제외
        return ()
    return tuple(dict.fromkeys(m.group(1) for m in _GIT_ACTION_RE.finditer(text)))


def looks_like_git_commit(command: str) -> bool:
    """명령이 git commit 실행으로 보이면 True."""
    return "commit" in recorded_git_actions(command)


def commit_succeeded(output: str) -> bool:
    """커밋 성공 출력 휴리스틱."""
    text = output or ""
    low = text.lower()
    if "files changed" in low or "file changed" in low:
        return True
    if re.search(r"\[[\w/.\-]+\s+[0-9a-f]{7,}\]", text):
        return True
    if "nothing to commit" in low or "clean working tree" in low:
        return False
    if "error:" in low or "fatal:" in low:
        return False
    return False


#: git 이 커밋을 못 만들었을 때 찍는 글. `no changes added to commit` · `nothing added to commit` 은 `-q` 여도 찍힌다.
_FAILED_MARKERS = (
    "nothing to commit",
    "clean working tree",
    "error:",
    "fatal:",
    "no changes added to commit",
    "nothing added to commit",
)


def _failed_output(output: str) -> bool:
    low = (output or "").lower()
    return any(m in low for m in _FAILED_MARKERS)


def just_committed(repo_root: str, now: float | None = None) -> bool:
    """HEAD reflog 맨 위가 방금(창 안) 생긴 commit 이면 True.

    `git commit -q`(에이전트 기본)는 "files changed"·`[branch sha]` 를 찍지 않아 출력 휴리스틱이
    성공을 못 알아봤다 — 그 커밋은 원장에 안 적혀 푸시 가드가 "레저 없음"으로 물었다(2026-11-03).
    """
    try:
        proc = subprocess.run(
            ["git", "-C", repo_root, "log", "-g", "-1", "--date=unix", "--format=%gd%x09%gs", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    match = re.match(r"HEAD@\{(\d+)\}\t(.*)", (proc.stdout or "").strip())
    if proc.returncode != 0 or not match or not match.group(2).startswith("commit"):
        return False
    age = (time.time() if now is None else now) - int(match.group(1))
    return 0 <= age <= JUST_COMMITTED_WINDOW_SECONDS


def fresh_action_shas(repo_root: str, actions: tuple[str, ...], now: float | None = None) -> tuple[list[str], list[str]]:
    """방금(창 안) HEAD reflog 맨 위에 잇달아 생긴 cherry-pick · revert · merge 커밋 — ``(만든 것, 들여온 것)``.

    * revert · merge 커밋(``Merge made by`` — fast-forward 는 남의 커밋으로 HEAD 만 옮긴 것이라 뺀다)은 이 세션이 만든 것.
    * cherry-pick 커밋은 들여온 것(원장의 ``imported``).
    맨 위부터 보다가 해당 동작이 아니거나 창을 벗어난 줄에서 멈춘다 — 그 아래는 이 명령이 만든 것이 아니다.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", repo_root, "log", "-g", "-n", "50", "--date=unix", "--format=%H%x09%gd%x09%gs", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return [], []
    if proc.returncode != 0:
        return [], []
    clock = time.time() if now is None else now
    made: list[str] = []
    imported: list[str] = []
    for line in (proc.stdout or "").splitlines():
        parts = line.split("\t", 2)
        match = re.match(r"HEAD@\{(\d+)\}", parts[1]) if len(parts) == 3 else None
        if not match or not 0 <= clock - int(match.group(1)) <= JUST_COMMITTED_WINDOW_SECONDS:
            break
        sha, subject = parts[0], parts[2]
        if "cherry-pick" in actions and (subject.startswith("cherry-pick") or subject.startswith("commit (cherry-pick)")):
            imported.append(sha)
        elif "revert" in actions and subject.startswith("revert"):
            made.append(sha)
        elif "merge" in actions and subject.startswith("merge ") and "Merge made by" in subject:
            made.append(sha)
        else:
            break
    return made, imported


def _reflog_kind(subject: str, actions: tuple[str, ...]) -> str | None:
    """reflog 한 줄(`%gs`)이 이 명령의 동작이 만든 것이면 ``"made"`` / ``"imported"``, 아니면 None."""
    if "cherry-pick" in actions and subject.startswith(("cherry-pick", "commit (cherry-pick)")):
        return "imported"
    if "commit" in actions and subject.startswith("commit") and not subject.startswith("commit (cherry-pick)"):
        return "made"
    if "revert" in actions and subject.startswith("revert"):
        return "made"
    if "merge" in actions and subject.startswith("merge ") and "Merge made by" in subject:
        return "made"
    return None


def commits_since(repo_root: str, pre_head: str, actions: tuple[str, ...]) -> tuple[list[str], list[str]] | None:
    """명령이 돌기 전 HEAD(``pre_head``) 뒤에 HEAD reflog 에 생긴 줄만 — ``(만든 것, 들여온 것)``(오래된 것부터).

    reflog 를 위에서부터 ``pre_head`` 가 나올 때까지만 내려간다. HEAD 가 그대로면 둘 다 비어 있다.
    ``pre_head`` 가 빈 글자면(그때 커밋이 없던 저장소) 끝까지 센다. 적어 둔 HEAD 를 reflog 에서 못 찾거나
    git 이 실패하면 None — 호출부가 옛 방식으로 돌아간다.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", repo_root, "log", "-g", "-n", "500", "--format=%H%x09%gs", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    made: list[str] = []
    imported: list[str] = []
    found = not pre_head
    for line in (proc.stdout or "").splitlines():
        sha, _, subject = line.partition("	")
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


def _legacy_shas(project_root: str, actions: tuple[str, ...], output: str) -> tuple[list[str], list[str]]:
    """적어 둔 HEAD 가 없을 때의 옛 방식 — 출력 글과 "5분 안 reflog 맨 위"로 어림한다."""
    made: list[str] = []
    imported: list[str] = []
    if "commit" in actions and (
        commit_succeeded(output) or (not _failed_output(output) and just_committed(project_root))
    ):
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=project_root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        sha = (proc.stdout or "").strip() if proc.returncode == 0 else ""
        if sha:
            made.append(sha)
    if set(actions) - {"commit"}:
        more_made, imported = fresh_action_shas(project_root, actions)
        made.extend(more_made)
    return made, imported


def _amend_olds(repo_root: str, shas: list[str]) -> dict[str, str]:
    """``shas`` 가운데 `git commit --amend` 로 생긴 커밋의 고치기 전 커밋 — ``{새 번호: 옛 번호}``.

    HEAD reflog 에서 `commit (amend)` 줄 바로 아래 줄이 고치기 전 HEAD 다. 옛 번호를 못 찾으면 빈 글자(주인 없음으로 친다).
    reflog 를 못 읽으면 빈 dict(amend 인지 모르니 그대로 둔다).
    """
    if not shas:
        return {}
    try:
        proc = subprocess.run(
            ["git", "-C", repo_root, "log", "-g", "-n", "500", "--format=%H%x09%gs", "HEAD"],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    if proc.returncode != 0:
        return {}
    rows = [line.partition("	") for line in (proc.stdout or "").splitlines()]
    found: dict[str, str] = {}
    for index, (sha, _tab, subject) in enumerate(rows):
        if subject.startswith("commit (amend)") and any(sha == made for made in shas):
            found[sha] = rows[index + 1][0] if index + 1 < len(rows) else ""
    return found


def _split_amends(
    session_id: str | None, roots: list[str], repo_root: str, made: list[str]
) -> tuple[list[str], list[str]]:
    """amend 로 생긴 커밋은 고치기 전 커밋이 이 세션 것일 때만 같은 칸에 적는다(설계서 2026-12-09 F2) —
    ``(만든 것으로 적을 번호, 들여온 것으로 적을 번호)``. 남의 것이거나 주인이 없으면 어느 쪽에도 안 넣는다.
    """
    from session_commit_ledger import load_ledger, normalize_session_id, owner_of  # type: ignore[import-not-found]

    olds = _amend_olds(repo_root, made)
    ledgers = [load_ledger(root) for root in roots]
    me = normalize_session_id(session_id)
    kept: list[str] = []
    imported: list[str] = []
    for sha in made:
        if sha not in olds:
            kept.append(sha)
            continue
        if olds[sha] in made:  # 같은 명령에서 방금 만든 커밋을 바로 고친 것 — 내 것
            kept.append(sha)
            continue
        owners = [owner_of(ledger, olds[sha]) for ledger in ledgers] if olds[sha] else []
        mine = next((o for o in owners if o and o[0] == me), None)
        if mine is not None:
            (imported if mine[1] == "imported" else kept).append(sha)
    return kept, imported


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
    """
    actions = recorded_git_actions(command)
    if not actions:
        return False
    harness = os.path.join(main_root or project_root, "tools", "harness")
    if harness not in sys.path:
        sys.path.insert(0, harness)
    from session_commit_ledger import append_commit  # type: ignore[import-not-found]

    scanned = commits_since(project_root, pre_head, actions) if pre_head is not None else None
    made, imported = scanned if scanned is not None else _legacy_shas(project_root, actions, output)
    roots = [project_root]
    if main_root and os.path.normcase(os.path.abspath(main_root)) != os.path.normcase(
        os.path.abspath(project_root)
    ):
        roots.append(main_root)
    made, amended_imported = _split_amends(session_id, roots, project_root, made)
    imported = [*imported, *amended_imported]
    if not made and not imported:
        return False
    for root in roots:
        for sha in made:
            append_commit(root, session_id, sha)
        if imported:
            from session_commit_ledger import append_imported  # type: ignore[import-not-found]

            for sha in imported:
                append_imported(root, session_id, sha)
    return True
