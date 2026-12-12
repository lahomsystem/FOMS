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
from datetime import datetime, timedelta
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
    return [str(r.get("commit")) for r in ol.read(path) if r.get("k") in ("shell-commit", "commit-skip")]


def owner_path(session: str) -> Path:
    """창의 사장님 글 장부 자리."""
    return ol.tasks_root() / "_sessions" / session / "owner.jsonl"


#: 장부가 하나도 없을 때 '방금 만든 커밋'으로 쳐 주는 창(초). 커밋 원장의 JUST_COMMITTED_WINDOW_SECONDS 와 같다.
JUST_NOW_SECONDS = 300


def session_start(session: str) -> str:
    """이 창이 훅에 처음 잡힌 시각.

    창 장부(사장님 글 · 상태 · 고친 파일) 첫 줄 가운데 가장 이른 시각이다. 훅을 처음 켠 창은 사장님 글보다
    고친 파일 장부가 먼저 생길 수 있어(2026-12-12 실제 사고 — 사장님 글 장부가 생기기 전에 옛 커밋 520줄이
    들어옴) 셋을 함께 본다. 장부가 하나도 없으면 지금보다 `JUST_NOW_SECONDS` 앞을 잡힌 시각으로 본다 —
    훅에 처음 잡힌 순간 바로 앞에 만든 커밋(같은 Bash 의 commit)은 이 창의 것으로 옮긴다.
    """
    folder = owner_path(session).parent
    firsts: list[str] = []
    for name in ("owner.jsonl", "state.jsonl", "edits.jsonl"):
        path = folder / name
        rows = ol.read(path) if path.is_file() else []
        if rows and rows[0].get("t"):
            firsts.append(str(rows[0]["t"]))
    known = [t for t in firsts if _parse(t) is not None]
    if not known:
        return (datetime.now().astimezone() - timedelta(seconds=JUST_NOW_SECONDS)).isoformat(timespec="seconds")
    return min(known, key=lambda t: _parse(t))


def _parse(text: str) -> datetime | None:
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def _before(commit_time: str, start: str | None) -> bool:
    """커밋 시각이 창이 잡힌 시각보다 앞인가. 둘 중 하나라도 못 읽으면 앞이 아니라고 본다(옮긴다)."""
    if not start or not commit_time:
        return False
    try:
        return datetime.fromisoformat(commit_time) < datetime.fromisoformat(start)
    except ValueError:
        return False


def parse_name_status(text: str) -> tuple[str, list[tuple[str, str]]]:
    """`git show --format=%H --name-status` 글을 (커밋 전체 sha, [(상태 글자, 경로)]) 로 푼다.

    첫 줄이 `sha<탭>커밋 시각` 이면 sha 만 취한다(시각은 `commit_time_of`).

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
    return lines[0].split("\t")[0].strip(), files


def commit_time_of(text: str) -> str:
    """`git show --format=%H%x09%cI` 글 첫 줄의 커밋 시각(없으면 빈 글자)."""
    first = text.splitlines()[0] if text.strip() else ""
    parts = first.split("\t")
    return parts[1].strip() if len(parts) > 1 else ""


def git_show(root: str | Path, sha: str) -> tuple[str, list[tuple[str, str]], str] | None:
    """커밋 하나의 (전체 sha, 바뀐 파일 목록, 커밋 시각). git 이 실패하면 None(다음에 다시 시도한다)."""
    cmd = ["git", "-c", "core.quotepath=false", "show", "--name-status", "--format=%H%x09%cI", sha]
    try:
        r = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=SHOW_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0:
        return None
    full, files = parse_name_status(r.stdout)
    return full, files, commit_time_of(r.stdout)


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

    이 창이 훅에 잡히기 전(`session_start`)에 만든 커밋은 옮기지 않는다. 훅을 처음 켠 창의
    지난 일이 오늘 카드에 한꺼번에 들어와 큰 일로 잘못 서는 것을 막는다. 건너뛴 커밋은 `commit-skip`
    한 줄로 남겨 다음에 다시 따지지 않는다.
    """
    if not session:
        return []
    done = moved_commits(session)
    start = session_start(session)
    rows: list[dict] = []
    for root in scl.ledger_roots(str(project_root)):
        for sha in scl.session_shas(root, session):
            if scl.sha_in_list(sha, done):
                continue
            shown = git_show(root, sha)
            if shown is None:
                continue
            full, files = shown[0] or sha, shown[1]
            if _before(shown[2] if len(shown) > 2 else "", start):
                ol.append(edits_path(session), "commit-skip", BY, commit=full, why="before-session")
            else:
                rows += _append_commit(root, session, full, files)
            done.append(full)
    return rows
