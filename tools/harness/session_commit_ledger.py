"""세션별 커밋 SHA 레저 (deploy push 격리용).

여러 에이전트 창이 동일 워킹트리를 공유할 때, 어떤 session_id 가 어떤
커밋을 만들었는지 기록한다. gitignore 런타임 JSON 에 저장한다.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from datetime import datetime, timezone
from typing import Any

from atomic_replace import replace_with_retry
from paths import HARNESS_RUNTIME_DIR

LEDGER_FILENAME = "session_commit_ledger.json"


def ledger_path(project_root: str) -> str:
    """레저 JSON 절대 경로를 반환한다."""
    return os.path.join(project_root, HARNESS_RUNTIME_DIR, LEDGER_FILENAME)


def _now_iso() -> str:
    """UTC ISO-8601 타임스탬프."""
    return datetime.now(timezone.utc).isoformat()


def _empty() -> dict[str, Any]:
    """빈 레저 구조."""
    return {"sessions": {}}


def load_ledger(project_root: str) -> dict[str, Any]:
    """레저를 로드한다. 없거나 손상 시 빈 구조."""
    path = ledger_path(project_root)
    if not os.path.isfile(path):
        return _empty()
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError, TypeError):
        return _empty()
    if not isinstance(data, dict):
        return _empty()
    sessions = data.get("sessions")
    if not isinstance(sessions, dict):
        return _empty()
    return {"sessions": sessions}


def save_ledger(project_root: str, data: dict[str, Any]) -> None:
    """레저를 원자적으로 저장한다. 임시 파일은 같은 폴더에 고유한 이름으로 만들고, 실패하면 지운다."""
    path = ledger_path(project_root)
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, prefix=f"{LEDGER_FILENAME}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write(chr(10))
        replace_with_retry(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def normalize_session_id(session_id: str | None) -> str:
    """세션 ID를 정규화한다. 없으면 unknown."""
    sid = (session_id or "").strip()
    return sid if sid else "unknown"


def _clean_sha(sha: str) -> str:
    """SHA 를 정규화한다(소문자·공백 제거).

    파라미터:
        sha: 커밋 해시 후보(abbrev 허용).
    반환:
        정규화된 SHA. 비었거나 hex 가 아니면 빈 문자열(=기록 대상 아님).
    """
    sha = (sha or "").strip().lower()
    if not sha or not all(c in "0123456789abcdef" for c in sha):
        return ""
    return sha


def _same_dir(a: str, b: str) -> bool:
    """두 폴더 경로가 같은 폴더면 True(대소문자 · 구분자 차이 무시)."""
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def append_commit(project_root: str, session_id: str | None, sha: str, made_in: str | None = None) -> None:
    """세션 레저에 커밋 SHA 를 append 한다(중복 무시).

    파라미터:
        project_root: 저장소 루트.
        session_id: 훅 session/conversation id.
        sha: 커밋 해시(abbrev 허용).
        made_in: 실제로 커밋한 폴더. 이 원장이 놓인 폴더(project_root)와 다를 때만 엔트리 `made_in` 에 적는다
            (메인 원장만 읽어도 어느 작업 폴더에서 커밋했는지 알게 — 시안 비교 지문용).
    """
    sha = _clean_sha(sha)
    if not sha:
        return
    sid = normalize_session_id(session_id)
    data = load_ledger(project_root)
    entry = data["sessions"].setdefault(sid, {"shas": [], "updated_at": _now_iso()})
    shas: list[str] = list(entry.get("shas") or [])
    if not any(_sha_match(existing, sha) for existing in shas):
        shas.append(sha)
    entry["shas"] = shas
    if made_in and not _same_dir(made_in, project_root):
        entry["made_in"] = {**(entry.get("made_in") or {}), sha: str(made_in)}
    entry["updated_at"] = _now_iso()
    data["sessions"][sid] = entry
    save_ledger(project_root, data)


def made_in(project_root: str, session_id: str | None) -> dict[str, str]:
    """세션 엔트리의 `{커밋 번호: 커밋한 폴더}`. 옛 원장(칸 없음)이면 빈 dict."""
    entry = load_ledger(project_root)["sessions"].get(normalize_session_id(session_id)) or {}
    raw = entry.get("made_in") if isinstance(entry, dict) else None
    if not isinstance(raw, dict):
        return {}
    return {str(k).lower(): str(v) for k, v in raw.items() if k and v}


def append_imported(project_root: str, session_id: str | None, sha: str) -> None:
    """이 세션이 cherry-pick 으로 들여온 커밋을 적는다(중복 무시).

    ``shas``(이 세션이 만든 커밋)와 따로 둔다. 메인 체크아웃의 deploy 푸시 판정은 둘을 다 "이 세션 몫"으로 보지만,
    세션 worktree 의 세탁 검사(``all_known_shas`` — sync · "ledger 밖 커밋")와 승격 도구는 ``shas`` 만 본다.
    """
    sha = _clean_sha(sha)
    if not sha:
        return
    sid = normalize_session_id(session_id)
    data = load_ledger(project_root)
    entry = data["sessions"].setdefault(sid, {"shas": [], "updated_at": _now_iso()})
    imported: list[str] = list(entry.get("imported") or [])
    if not any(_sha_match(existing, sha) for existing in imported):
        imported.append(sha)
    entry["imported"] = imported
    entry["updated_at"] = _now_iso()
    data["sessions"][sid] = entry
    save_ledger(project_root, data)


def session_imported_shas(project_root: str, session_id: str | None) -> list[str]:
    """세션이 cherry-pick 으로 들여온 SHA 목록."""
    sid = normalize_session_id(session_id)
    entry = load_ledger(project_root)["sessions"].get(sid) or {}
    return [str(s).lower() for s in (entry.get("imported") or []) if s]


def session_shas(project_root: str, session_id: str | None) -> list[str]:
    """세션에 기록된 SHA 목록을 반환한다."""
    sid = normalize_session_id(session_id)
    data = load_ledger(project_root)
    entry = data["sessions"].get(sid) or {}
    raw = entry.get("shas") or []
    return [str(s).lower() for s in raw if s]


def _sha_match(a: str, b: str) -> bool:
    """두 SHA 가 동일 커밋을 가리키면 True(짧은 쪽이 prefix)."""
    a = a.lower()
    b = b.lower()
    if a == b:
        return True
    shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
    return len(shorter) >= 7 and longer.startswith(shorter)


def sha_in_list(sha: str, known: list[str]) -> bool:
    """sha 가 known 목록에 매칭되면 True."""
    return any(_sha_match(sha, k) for k in known)


def all_known_shas(project_root: str) -> list[str]:
    """모든 세션의 SHA 합집합.

    세션 worktree 소유 판정용: worktree-로컬 ledger 에는 이 worktree 에서
    만든 커밋만 쌓이므로 union ⊇ push 범위 ⇔ own.

    파라미터:
        project_root: 저장소 루트.
    반환:
        정규화·중복 제거된 SHA 목록(등장 순서 유지). 손상 엔트리는 건너뛴다.
    """
    out: list[str] = []
    for entry in load_ledger(project_root).get("sessions", {}).values():
        if not isinstance(entry, dict):
            continue
        for raw in entry.get("shas") or []:
            sha = _clean_sha(raw) if isinstance(raw, str) else ""
            if sha:
                out.append(sha)
    return list(dict.fromkeys(out))


def latest_session_id(project_root: str) -> str | None:
    """updated_at 이 가장 최근인 세션 id.

    파라미터:
        project_root: 저장소 루트.
    반환:
        최근 세션 id. 세션이 없으면 None. 손상 엔트리는 후보에서 제외한다.
    """
    sessions = {
        sid: entry
        for sid, entry in load_ledger(project_root).get("sessions", {}).items()
        if isinstance(entry, dict)
    }
    if not sessions:
        return None
    return max(sessions.items(), key=lambda kv: kv[1].get("updated_at", ""))[0]


def set_session_shas(project_root: str, session_id: str | None, shas: list[str]) -> None:
    """세션의 SHA 목록을 통째로 교체한다 (rebase 후 갱신 전용).

    스키마·타임스탬프(_now_iso, tz-aware UTC)는 이 SSOT 가 관리한다 —
    외부에서 ledger dict 를 직접 재작성하지 말 것.

    파라미터:
        project_root: 저장소 루트.
        session_id: 훅 session/conversation id (없으면 unknown 버킷).
        shas: 교체할 커밋 해시 목록. 빈 값·비 hex 는 append_commit 과
            동일 기준(_clean_sha)으로 걸러진다.
    반환:
        없음(레저 파일을 갱신한다).
    """
    sid = normalize_session_id(session_id)
    data = load_ledger(project_root)
    data.setdefault("sessions", {})[sid] = {
        "shas": [sha for sha in (_clean_sha(s) for s in shas) if sha],
        "updated_at": _now_iso(),
    }
    save_ledger(project_root, data)


def owner_of(ledger: dict[str, Any], sha: str) -> tuple[str, str] | None:
    """원장 한 벌에서 sha 의 주인을 찾는다 — `(세션 id, 칸)`. 칸은 `shas`(만든 것) 또는 `imported`(들여온 것).

    파라미터:
        ledger: `load_ledger` 가 돌려준 dict.
        sha: 찾을 커밋(abbrev 허용).
    반환:
        주인이 있으면 `(sid, "shas" | "imported")`, 없으면 None. 같은 커밋이 두 칸에 있으면 `shas` 가 먼저다.
    """
    for field in ("shas", "imported"):
        for sid, entry in ledger.get("sessions", {}).items():
            if isinstance(entry, dict) and sha_in_list(sha, [str(s) for s in (entry.get(field) or []) if s]):
                return sid, field
    return None


def session_known_shas(project_root: str, session_id: str | None) -> list[str]:
    """세션이 만든 것 + 들여온 것(푸시 판정에서 "이 세션 몫"으로 치는 전부)."""
    return session_shas(project_root, session_id) + session_imported_shas(project_root, session_id)


def worktree_roots(project_root: str) -> list[str]:
    """이 저장소에 딸린 모든 작업 폴더 경로(`git worktree list --porcelain`, 주 작업 폴더가 맨 앞).

    파라미터:
        project_root: 저장소(또는 작업 폴더) 경로.
    반환:
        경로 목록. git 이 실패하거나 시간이 넘으면 빈 목록(부르는 쪽이 자기 폴더만 보도록 한다).
        bare 저장소의 첫 칸은 작업 폴더가 아니라서 뺀다.
    """
    try:
        proc = subprocess.run(
            ["git", "worktree", "list", "--porcelain"], cwd=project_root, capture_output=True,
            text=True, encoding="utf-8", errors="replace", timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0:
        return []
    roots: list[str] = []
    for line in (proc.stdout or "").splitlines():
        line = line.strip()
        if line.startswith("worktree "):
            roots.append(line[len("worktree "):].strip())
        elif line == "bare" and roots:
            roots.pop()  # bare 저장소 자체는 작업 폴더가 아니다
    return roots


def ledger_roots(project_root: str, extra_roots: tuple[str, ...] | list[str] = ()) -> list[str]:
    """푸시 판정이 원장을 읽을 폴더들 — 명령이 도는 폴더 + 더 볼 폴더 + 메인 체크아웃(중복 없이, 이 순서).

    메인 체크아웃 = 공통 git dir 의 주 작업 폴더. 커밋 훅은 커밋한 폴더와 메인 두 곳에 적으므로 읽는 쪽도 둘을 본다.
    """
    main = worktree_roots(project_root)[:1]
    seen: dict[str, str] = {}
    for root in [project_root, *extra_roots, *main]:
        if root:
            seen.setdefault(os.path.normcase(os.path.abspath(root)), root)
    return list(seen.values())
