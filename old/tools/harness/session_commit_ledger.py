"""세션별 커밋 SHA 레저 (deploy push 격리용).

여러 에이전트 창이 동일 워킹트리를 공유할 때, 어떤 session_id 가 어떤
커밋을 만들었는지 기록한다. gitignore 런타임 JSON 에 저장한다.
"""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from typing import Any, Callable, Iterator

import broken_ledger
from atomic_replace import replace_with_retry
from paths import HARNESS_RUNTIME_DIR

LEDGER_FILENAME = "session_commit_ledger.json"
#: 원장을 고치려고 다른 창을 기다리는 한도(초). 넘으면 잠금 없이 쓰고 로그를 남긴다.
LEDGER_LOCK_TIMEOUT_SECONDS = 5
LEDGER_LOG_FILENAME = "session_commit_ledger.log"
#: 고쳐 쓰려고 읽을 때 다시 읽는 횟수(처음 포함)와 쉬는 시간(초). 합쳐 1초쯤이다.
_READ_ATTEMPTS = 20
_READ_DELAY_SECONDS = 0.05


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


def _load_for_update(project_root: str, locked: bool = False) -> dict[str, Any] | None:
    """고쳐 쓰려고 읽는다. 끝내 못 읽으면 None 이고, 부르는 쪽은 쓰지 않는다. ``locked`` 는 원장 잠금을 쥐고 있는지다.

    `load_ledger` 처럼 못 읽은 것을 빈 원장으로 치면, 다른 프로그램이 잠깐 쥐고 있던 사이에 그 빈 원장을 저장해
    모든 창의 기록이 사라진다(2026-12-22 검토). 그래서 1초쯤 다시 읽어 본다. 그래도 안 될 때는 둘로 가른다.

    - 파일을 열지 못한다: 누가 쥐고 있는 것이다. 건드리지 않고 로그만 남긴다.
    - 열리는데 내용이 깨져 있다: 저장은 늘 임시 파일을 통째로 바꿔치기하므로 기다려도 저절로 낫지 않는다. 그대로 두면
      모든 창의 기록이 멈추니, 잠금을 쥐고 있을 때에 한해 깨진 파일을 옆으로 옮겨 두고 빈 원장에서 이어 적는다.
    """
    path = ledger_path(project_root)
    problem, opened = "", False
    for attempt in range(_READ_ATTEMPTS):
        if attempt:
            time.sleep(_READ_DELAY_SECONDS)
        opened = False
        try:
            with open(path, "rb") as handle:
                raw = handle.read()
        except FileNotFoundError:
            return _empty()
        except OSError as exc:
            problem = f"{type(exc).__name__}: {exc}"
            continue
        opened = True
        try:
            data = json.loads(raw.decode("utf-8"))
        except ValueError as exc:  # JSON 이 깨졌거나 UTF-8 이 아님
            problem = f"{type(exc).__name__}: {exc}"
            continue
        if isinstance(data, dict) and isinstance(data.get("sessions"), dict):
            return {"sessions": data["sessions"]}
        problem = "sessions 칸이 없거나 꼴이 다릅니다"
    moved = broken_ledger.set_aside(path) if opened and locked else None
    if moved:
        _ledger_log(project_root, f"원장 내용이 깨져 있어({problem}) {moved} 로 옮겨 두고 새 원장에서 이어 적습니다.")
        return _empty()
    _ledger_log(project_root, f"원장을 읽지 못해 적지 않았습니다({problem}). 계속 이러면 {LEDGER_FILENAME} 을 살펴보세요.")
    return None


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


def _ledger_log(project_root: str, message: str) -> None:
    """원장 옆 로그에 한 줄 남긴다. 로그를 못 써도 원장 쓰기는 이어 간다."""
    try:
        path = os.path.join(project_root, HARNESS_RUNTIME_DIR, LEDGER_LOG_FILENAME)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"[{_now_iso()}] pid {os.getpid()} {message}\n")
    except OSError:
        pass


def _mutex_name(path: str) -> str:
    """원장 파일마다 다른 뮤텍스 이름. 파일이 아니라 폴더의 진짜 경로로 짓는다.

    파일은 저장할 때마다 바꿔치기된다. 그 순간 `realpath(파일)` 은 `\\\\?\\` 가 붙거나 지워진 파일의 경로를 돌려줘,
    두 창이 서로 다른 잠금을 쥐고 한쪽 기록이 사라졌다(2026-12-23 실측: 바꿔치기 중 약 8%). 폴더는 바뀌지 않는다.
    """
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
    key = os.path.normcase(os.path.join(os.path.realpath(folder), os.path.basename(path))).replace("\\", "/")
    return "Local\\FOMS_COMMIT_LEDGER_" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


def _lock_windows(path: str, timeout_s: float) -> Callable[[], None] | None:
    """원장 파일마다 이름이 다른 뮤텍스를 잡고 푸는 함수를 돌려준다. 시간이 넘으면 None.

    `push_lock.py` 와 같은 방식이다. 쥔 프로세스가 죽으면 운영체제가 바로 풀어 준다(WAIT_ABANDONED = 잡은 것).
    """
    from push_lock import _WAIT_ABANDONED, _WAIT_OBJECT_0, _WAIT_TIMEOUT, _kernel32  # type: ignore[import-not-found]

    name = _mutex_name(path)
    k32 = _kernel32()
    handle = k32.CreateMutexW(None, False, name)
    if not handle:
        raise OSError("뮤텍스를 만들지 못했습니다")
    rc = k32.WaitForSingleObject(handle, int(timeout_s * 1000))
    if rc not in (_WAIT_OBJECT_0, _WAIT_ABANDONED):
        k32.CloseHandle(handle)
        if rc == _WAIT_TIMEOUT:
            return None
        raise OSError(f"뮤텍스를 기다리다 오류가 났습니다(코드 {rc})")

    def release() -> None:
        k32.ReleaseMutex(handle)
        k32.CloseHandle(handle)

    return release


def _lock_posix(path: str, timeout_s: float) -> Callable[[], None] | None:
    """원장 옆 `.lock` 파일을 `flock` 으로 잡고 푸는 함수를 돌려준다. 시간이 넘으면 None.

    파일은 남아도 잠금은 쥔 프로세스가 죽는 순간 풀린다(리눅스 CI 용).
    """
    import fcntl

    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle = open(f"{path}.lock", "a", encoding="utf-8")  # noqa: SIM115 - 푸는 함수가 닫는다
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)  # type: ignore[attr-defined]
            return handle.close
        except BlockingIOError:
            if time.monotonic() >= deadline:
                handle.close()
                return None
            time.sleep(0.02)
        except BaseException:
            handle.close()
            raise


@contextlib.contextmanager
def _ledger_lock(project_root: str) -> Iterator[bool]:
    """원장 하나를 "읽고 고쳐 쓰는" 동안 다른 프로세스를 기다리게 한다. 잡았으면 True.

    한도 안에 못 잡거나 잠금을 만들 수 없으면 예전처럼 잠금 없이 쓰게 두고(False) 로그를 남긴다.
    """
    release: Callable[[], None] | None = None
    try:
        lock = _lock_windows if sys.platform == "win32" else _lock_posix
        release = lock(ledger_path(project_root), LEDGER_LOCK_TIMEOUT_SECONDS)
        if release is None:
            _ledger_log(project_root, f"{LEDGER_LOCK_TIMEOUT_SECONDS}초를 기다려도 앞 창이 안 끝나 잠금 없이 적습니다.")
    except Exception as exc:  # noqa: BLE001 - 잠금이 고장 나도 기록은 한다
        _ledger_log(project_root, f"잠금을 쓸 수 없어 잠금 없이 적습니다({type(exc).__name__}: {exc}).")
    try:
        yield release is not None
    finally:
        if release is not None:
            release()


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


def append_many(
    project_root: str,
    session_id: str | None,
    made: list[str] | tuple[str, ...] = (),
    imported: list[str] | tuple[str, ...] = (),
    made_in: str | None = None,
) -> bool:
    """세션 원장에 만든 커밋(``made``)과 들여온 커밋(``imported``)을 한 번에 적는다(중복 무시).

    원장을 한 번 읽고 한 번 저장한다. 커밋 여럿을 하나씩 적으면 그 사이사이에 다른 창이 끼어들고, 깨진 원장 앞에서는
    커밋 수만큼 기다린다.

    파라미터:
        made_in: 실제로 커밋한 폴더. 이 원장이 놓인 폴더(project_root)와 다를 때만 엔트리 `made_in` 에 적는다
            (메인 원장만 읽어도 어느 작업 폴더에서 커밋했는지 알게 — 시안 비교 지문용).
    반환:
        넘긴 번호가 모두 적혔으면 True. 이상한 번호가 섞였거나 원장을 읽지 못했으면 False(멀쩡한 번호는 그래도 적는다).
    """
    asked = {"shas": [_clean_sha(sha) for sha in made], "imported": [_clean_sha(sha) for sha in imported]}
    wanted = {field: [sha for sha in shas if sha] for field, shas in asked.items()}
    if not any(wanted.values()):
        return False
    sid = normalize_session_id(session_id)
    with _ledger_lock(project_root) as locked:
        data = _load_for_update(project_root, locked)
        if data is None:
            return False
        entry = data["sessions"].get(sid)
        if not isinstance(entry, dict):
            entry = {"shas": [], "updated_at": _now_iso()}
        for field, shas in wanted.items():
            if not shas:
                continue
            have: list[str] = list(entry.get(field) or [])
            for sha in shas:
                if not any(_sha_match(old, sha) for old in have):
                    have.append(sha)
            entry[field] = have
        if made_in and wanted["shas"] and not _same_dir(made_in, project_root):
            entry["made_in"] = {**(entry.get("made_in") or {}), **dict.fromkeys(wanted["shas"], str(made_in))}
        entry["updated_at"] = _now_iso()
        data["sessions"][sid] = entry
        save_ledger(project_root, data)
    return asked == wanted


def append_commit(project_root: str, session_id: str | None, sha: str, made_in: str | None = None) -> bool:
    """세션 레저에 이 세션이 만든 커밋 하나를 적는다(중복 무시, abbrev 허용). 적혔으면 True.

    ``made_in`` 의 뜻과 번호가 이상하거나 원장을 읽지 못했을 때의 False 는 `append_many` 와 같다.
    """
    return append_many(project_root, session_id, made=[sha], made_in=made_in)


def made_in(project_root: str, session_id: str | None) -> dict[str, str]:
    """세션 엔트리의 `{커밋 번호: 커밋한 폴더}`. 옛 원장(칸 없음)이면 빈 dict."""
    entry = load_ledger(project_root)["sessions"].get(normalize_session_id(session_id)) or {}
    raw = entry.get("made_in") if isinstance(entry, dict) else None
    if not isinstance(raw, dict):
        return {}
    return {str(k).lower(): str(v) for k, v in raw.items() if k and v}


def append_imported(project_root: str, session_id: str | None, sha: str) -> bool:
    """이 세션이 cherry-pick 으로 들여온 커밋을 적는다(중복 무시). 적혔으면 True(`append_commit` 과 같다).

    ``shas``(이 세션이 만든 커밋)와 따로 둔다. 메인 체크아웃의 deploy 푸시 판정은 둘을 다 "이 세션 몫"으로 보지만,
    세션 worktree 의 세탁 검사(``all_known_shas`` — sync · "ledger 밖 커밋")와 승격 도구는 ``shas`` 만 본다.
    """
    return append_many(project_root, session_id, imported=[sha])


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
        없음(레저 파일을 갱신한다. 읽지 못하면 그대로 두고 로그만 남긴다).
    """
    sid = normalize_session_id(session_id)
    with _ledger_lock(project_root) as locked:
        data = _load_for_update(project_root, locked)
        if data is None:
            return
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
