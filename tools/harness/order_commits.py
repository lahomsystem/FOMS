"""이 창이 만든 커밋을 고친 파일 장부로 옮긴다(설계서 [A3] `sync_commits` · §3.3 · U2d).

커밋을 따로 알아내지 않는다. 훅 `record_commit_ledger.py` 가 창마다 적어 둔
`session_commit_ledger.json` 의 `shas`(이 창이 만든 커밋)에서 아직 안 옮긴 것을 찾아,
커밋마다 `git show --name-status` 를 한 번 불러 `edits.jsonl` 에 종류 `shell-commit` 으로 적는다.
가져오기 · 합치기 · 가지 옮기기로 들어온 커밋은 그 원장의 `shas` 에 오르지 않으므로 옮겨지지 않는다.

부르는 자리는 `post_bash.py`(명령에 git 이 든 Bash) · `task_card.py` 의 status/close/summary 맨 앞 ·
승격 도구 맨 앞 셋뿐이다. 상태 계산에서는 부르지 않는다(상태 계산은 git 을 부르지 않는다).
"""

from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import order_ledger as ol
import session_commit_ledger as scl

BY = "order_commits"
SHOW_TIMEOUT = 20


def edits_path(session: str) -> Path:
    """창의 고친 파일 장부 자리."""
    return ol.tasks_root() / "_sessions" / session / "edits.jsonl"


def moved_commits(session: str) -> list[str]:
    """이미 장부로 옮긴 커밋(`shell-commit` 줄의 commit 칸)."""
    path = edits_path(session)
    if not path.is_file():
        return []
    return [str(r.get("commit")) for r in ol.read(path) if r.get("k") == "shell-commit"]


def parse_name_status(text: str) -> tuple[str, list[tuple[str, str]]]:
    """`git show --format=%H --name-status` 글을 (커밋 전체 sha, [(상태 글자, 경로)]) 로 푼다.

    이름이 바뀐 줄(`R100 옛 새`)은 새 경로를 쓰고 상태는 첫 글자만 취한다.
    """
    lines = [x for x in text.splitlines() if x.strip()]
    if not lines:
        return "", []
    files: list[tuple[str, str]] = []
    for line in lines[1:]:
        parts = line.split("\t")
        if len(parts) >= 2:
            files.append((parts[0][:1], parts[-1]))
    return lines[0].strip(), files


def git_show(root: str | Path, sha: str) -> tuple[str, list[tuple[str, str]]] | None:
    """커밋 하나의 바뀐 파일 목록. git 이 실패하면 None(다음에 다시 시도한다)."""
    cmd = ["git", "-c", "core.quotepath=false", "show", "--name-status", "--format=%H", sha]
    try:
        r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=SHOW_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    return parse_name_status(r.stdout)


def commit_digest(root: str | Path, commit: str, rel: str) -> str | None:
    """커밋 안 파일 내용의 sha256(`git show <커밋>:<경로>`). 그 커밋에서 지워졌거나 못 읽으면 None.

    지금 작업 트리가 아니라 커밋 내용으로 잰다 — 그 뒤에 파일이 바뀌어도 줄의 지문은 변하지 않는다.
    """
    try:
        r = subprocess.run(["git", "-c", "core.quotepath=false", "show", f"{commit}:{rel}"],
                           cwd=str(root), capture_output=True, timeout=SHOW_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return hashlib.sha256(r.stdout).hexdigest() if r.returncode == 0 else None


def _append_commit(root: str, session: str, full: str, files: list[tuple[str, str]]) -> list[dict]:
    """커밋 하나의 파일마다 `shell-commit` 줄을 적는다. `A` 만 existed:false, 지운 파일(`D`)의 지문은 None."""
    rows = []
    for status, rel in files:
        digest = None if status == "D" else commit_digest(root, full, rel)
        rows.append(ol.append(
            edits_path(session), "shell-commit", BY, path=rel, root=str(root),
            sha=digest, commit=full, existed=(status != "A"),
            tool_use_id=None))
    return rows


def sync_commits(project_root: str | Path, session: str | None) -> list[dict]:
    """이 창이 만든 커밋 가운데 아직 안 옮긴 것을 장부로 옮기고, 새로 적은 줄을 돌려준다.

    파라미터:
        project_root: 커밋 원장이 있는 저장소(작업 폴더) 뿌리. 메인 체크아웃 등 원장을 두는 다른 뿌리도
            `scl.ledger_roots` 로 함께 읽는다(같은 커밋은 한 번만 옮긴다).
        session: 창 번호. 없으면 아무것도 하지 않는다.
    반환:
        새로 적은 `shell-commit` 줄 목록(없으면 빈 목록). 같은 커밋은 두 번 적지 않는다.
        줄의 `root` 는 그 커밋의 원장을 읽은 저장소, `sha` 는 그 커밋 안 파일 내용의 지문이다.
    """
    if not session:
        return []
    done = moved_commits(session)
    rows: list[dict] = []
    for root in scl.ledger_roots(str(project_root)):
        for sha in scl.session_shas(root, session):
            if scl.sha_in_list(sha, done):
                continue
            shown = git_show(root, sha)
            if shown is None:
                continue
            full, files = shown
            full = full or sha
            rows += _append_commit(root, session, full, files)
            done.append(full)
    return rows
