"""세션별 커밋 SHA 레저 (deploy push 격리용).

여러 에이전트 창이 동일 워킹트리를 공유할 때, 어떤 session_id 가 어떤
커밋을 만들었는지 기록한다. gitignore 런타임 JSON 에 저장한다.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any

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
    """레저를 원자적으로 저장한다."""
    path = ledger_path(project_root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    os.replace(tmp, path)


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


def append_commit(project_root: str, session_id: str | None, sha: str) -> None:
    """세션 레저에 커밋 SHA 를 append 한다(중복 무시).

    파라미터:
        project_root: 저장소 루트.
        session_id: 훅 session/conversation id.
        sha: 커밋 해시(abbrev 허용).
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
    entry["updated_at"] = _now_iso()
    data["sessions"][sid] = entry
    save_ledger(project_root, data)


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
