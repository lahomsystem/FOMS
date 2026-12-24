"""셸 명령 뒤 훅의 git status 를 훅 밖으로 옮기고, 다음 훅이 결과를 받아 `shell` 줄을 적는다(12-17 훅 빠르게 넷째).

설계서 [A3] · §9 훅 빠르게 ⑤. 큰 일 카드 창에서 셸 쓰기 명령마다 앞뒤 훅이 `git status` 를 기다리느라 느렸다.

- 뒤 훅(`hand_off`): 장부 감시 · 앞 기록 파일들의 (크기, 고친 시각) 재기까지만 하고, 앞 기록을 뒤 기록
  (`bash_post/<tool_use_id>.json`, 뒤 훅 시각 `post_t` · `post_ns` 를 더함)으로 옮긴 뒤 `status_bg.py` 를
  떨어진 프로세스로 띄우고 기다리지 않고 끝난다. 떨어진 프로세스는 결과만 `<tool_use_id>.out` 에 남긴다 — 장부는 훅만 적는다.
- 합류(`join`): 다음 훅이 뒤 기록을 `.claim` 으로 이름을 바꿔 쥐고(한 번만 적게) 결과를 읽어 `shell` 줄을 적는다.
  줄 시각은 뒤 훅 시각이다(판정은 줄 시각으로 가른다 — `judge._edit_rows_since`). 결과가 없거나 실패면 그 훅이
  예전처럼 git 을 직접 부른다. 뒤 훅은 준비된 결과만 합류하고, 나머지(앞 훅 · 턴 끝 · 판정 · 카드 상태 보기 ·
  카드를 새로 붙일 때)는 남김없이 합류한다.
- 캐시(`remember` · `cached_baseline`): 합류한 결과를 창 폴더에 저장소별로 남기고, 다음 앞 훅은 git 없이 그 경로들을
  지금 다시 잰 값을 앞 상태로 쓴다(칸 `since_ns` = 캐시를 잰 때). 가르는 잣대는 `edits_shell` 머리글.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Iterable

from . import edits as core
from . import edits_bash
from .status import (CACHE_NAME, POST_DIR, StatusFailed, cache_entry, claim_rename, defer_on, has_pending, pre_name,
                     touch_repo)

ol = core.ol

#: 떨어진 git 이 결과를 남기기를 기다리는 상한(뒤 훅 시각부터, ns). 넘으면 합류하는 훅이 git 을 직접 부른다.
CHILD_WAIT_NS = 2_000_000_000
#: 쥔 뒤 이만큼(초) 지나도 남은 `.claim` 은 쥔 훅이 죽은 것으로 보고 되찾는다.
CLAIM_STALE_SECONDS = 120
#: 남김없이 합류할 때, 다른 훅이 쥐고 적는 중인 것을 기다리는 상한(초).
CLAIM_WAIT = 3.0
_POLL = 0.01
#: 적다가 고장 난 뒤 기록을 다시 합류해 보는 횟수. 넘으면 기록을 남기고 버린다.
MAX_TRIES = 3

__all__ = ["defer_on", "hand_off", "join", "join_card", "cached_baseline", "remember", "spawn", "sweep_stale"]


def post_dir(sid: str) -> Path:
    return core.session_dir(sid) / POST_DIR


def _load(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _unlink(path: Path) -> bool:
    try:
        path.unlink()
    except OSError:
        return False
    return True


def _note(message: str) -> None:
    """버리거나 다시 미룬 뒤 기록을 훅 로그에 한 줄 남긴다(조용히 지우지 않는다)."""
    try:
        from shared_utils import hook_log  # type: ignore[import-not-found]
        hook_log(message, tag="edits_defer")
    except Exception:  # noqa: BLE001 — 로그가 깨져도 합류는 이어 간다
        pass


# ---------------------------------------------------------------- 뒤 훅

def spawn(repo: str, out: Path) -> bool:
    """`status_bg.py` 를 떨어진 프로세스로 띄운다. 훅은 기다리지 않는다.

    표준 입출력을 모두 끊는다 — 훅을 띄운 쪽이 출력 통로가 닫히기를 기다리면 훅이 자식만큼 늦게 끝난 것이 된다.
    Windows 에서는 새 프로세스 묶음 · 창 없음으로 띄우고, 가능하면 작업 묶음(job)에서도 떼어 훅이 끝날 때 같이
    죽지 않게 한다(떼기를 막은 묶음이면 떼지 않고 띄운다). 못 띄우면 False — 합류가 예전처럼 git 을 부른다."""
    cmd = [sys.executable, str(Path(__file__).with_name("status_bg.py")), repo, str(out)]
    kw: dict[str, Any] = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
                          "stderr": subprocess.DEVNULL, "close_fds": True, "cwd": repo}
    if os.name != "nt":
        attempts = [{"start_new_session": True}]
    else:
        base = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        attempts = [{"creationflags": base | subprocess.CREATE_BREAKAWAY_FROM_JOB}, {"creationflags": base}]
    for extra in attempts:
        try:
            subprocess.Popen(cmd, **kw, **extra)
            return True
        except (OSError, ValueError, subprocess.SubprocessError):
            continue
    return False


def hand_off(sid: str, tid: str, rec: dict[str, Any]) -> bool:
    """끝난 명령의 앞 기록(장부 감시를 마친 것)을 뒤 기록으로 옮기고 떨어진 git 을 띄운다. 못 하면 False(예전 길)."""
    repo = rec.get("repo")
    if not repo or not tid:
        return False
    folder = post_dir(sid)
    path = folder / pre_name(tid)
    before = rec.get("files") or {}
    post = {**rec, "tid": str(tid), "post_t": ol.now_kst(), "post_ns": time.time_ns(),
            "post_files": {p: edits_bash._stat(Path(repo) / p) for p in before}}
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False
    touch_repo(core.session_dir(sid), repo, back_ns=1)  # 다른 창이 앞서 잰 캐시를 못 쓰게 — 이 창 결과는 이 뒤에 잰다
    post["spawned"] = spawn(str(repo), path.with_suffix(".out"))  # git 이 도는 동안(수백 ms) 아래 기록을 쓴다
    try:
        core.dump_json(path, post)
    except (OSError, ol.LedgerError):
        return False  # 뒤 기록을 못 남겼으면 앞 기록을 그대로 두고 예전 길로 — 떨어진 결과는 하루 치우기가 거둔다
    _unlink(edits_bash.pre_path(sid, tid))
    return True


# ---------------------------------------------------------------- 합류

def _claim(src: Path) -> Path | None:
    """뒤 기록을 `.claim` 으로 이름을 바꿔 쥔다 — 둘이 함께 합류해도 한쪽만 이긴다(`status.claim_rename`)."""
    dst = src.with_suffix(".claim")
    try:
        os.utime(src, None)  # 쥔 때 — 바꾼 뒤에 고치면 그 틈에 다른 훅이 옛 시각을 보고 되돌려 쥔다
    except OSError:
        return None
    return dst if claim_rename(src, dst) else None


def _reclaim_stale(folder: Path, names: list[str]) -> None:
    """쥔 채 오래된 `.claim` 은 쥔 훅이 죽은 것 — 제 이름으로 되돌려 이번에 다시 합류한다."""
    cutoff = time.time() - CLAIM_STALE_SECONDS
    for n in names:
        if n.endswith(".claim"):
            claim = folder / n
            try:
                if claim.stat().st_mtime < cutoff:
                    os.replace(claim, claim.with_suffix(".json"))
            except OSError:
                continue


def _result(out: Path, rec: dict[str, Any], wait: bool) -> dict[str, Any] | None:
    """떨어진 git 의 결과. `wait` 면 띄운 지 `CHILD_WAIT_NS` 안일 때 결과가 나오기를 기다린다."""
    got = _load(out)
    post_ns = rec.get("post_ns") if isinstance(rec.get("post_ns"), int) else 0
    while got is None and wait and rec.get("spawned") and time.time_ns() - post_ns < CHILD_WAIT_NS:
        time.sleep(_POLL)
        got = _load(out)
    ok = isinstance(got, dict) and got.get("ok") is True and isinstance(got.get("t_ns"), int) \
        and isinstance(got.get("files"), dict)
    return got if ok else None


def _after_state(rec: dict[str, Any], result: dict[str, Any] | None) -> tuple[dict[str, Any], dict | None]:
    """(뒤 상태 = 경로 → (크기, 고친 시각), 캐시에 남길 결과). 앞 기록에 있던 파일은 뒤 훅이 잰 값을 쓴다."""
    repo = Path(rec["repo"])
    if result is None:  # 결과가 없거나 실패 — 예전처럼 git 을 직접 부른다
        t_ns = time.time_ns()
        status = edits_bash.git_status(str(repo), rec.get("watch") or [])
        result = None if isinstance(status, StatusFailed) else {
            "ok": True, "t_ns": t_ns, "files": {p: edits_bash._stat(repo / p) for p in status}}
    post_files = rec.get("post_files") or {}
    now: dict[str, Any] = {p: (post_files[p] if p in post_files else edits_bash._stat(repo / p))
                           for p in rec.get("files") or {}}
    for p, st in ((result or {}).get("files") or {}).items():
        now.setdefault(p, st)
    return now, result


def _settle_one(sid: str, claim: Path) -> list[dict[str, Any]]:
    """쥔 뒤 기록 하나를 적는다. 깨진 기록은 훅 로그를 남기고 지운다. 적다가 고장 나면 기록을 되돌려 다음 합류가
    이어 적게 하고(같은 줄은 겹쳐 적지 않는다 — `edits_shell._append_once`), `MAX_TRIES` 번째면 버린다."""
    rec = _load(claim)
    out = claim.with_suffix(".out")
    if not isinstance(rec, dict) or not rec.get("repo"):
        _note(f"{sid} 셸 뒤 기록 {claim.name} 을 읽지 못해 지웠습니다(깨졌거나 저장소 칸이 없음)")
        _unlink(claim)
        _unlink(out)
        return []
    try:
        rows = _write(sid, claim, rec, out)
    except Exception as exc:  # noqa: BLE001 — 한 기록이 깨져도 다른 기록 · 장치는 돈다
        _give_back(sid, claim, rec, exc)
        return []
    _unlink(claim)
    _unlink(out)
    return rows


def _write(sid: str, claim: Path, rec: dict[str, Any], out: Path) -> list[dict[str, Any]]:
    from . import edits_shell
    rows: list[dict[str, Any]] = []
    now, result = _after_state(rec, _result(out, rec, wait=True))
    if _card_status(rec.get("card")) != "closed":  # 닫힌 카드의 몫은 적지 않는다 — 다음 카드 범위로 넘어가지 않게
        rows = edits_shell.record(sid, str(rec.get("tid") or claim.stem), rec, now, at=rec.get("post_t") or ol.now_kst())
    if result is not None:
        remember(sid, str(rec["repo"]), result["t_ns"], list(result["files"]))
    card = core.current_card(sid)
    if card:
        core.tcsi.write_auto_items(card, core.BY)  # 셸이 고친 뒤에도 자동 항목을 줄로 남긴다(예전 `settle` 과 같다)
    return rows


def _give_back(sid: str, claim: Path, rec: dict[str, Any], exc: BaseException) -> None:
    tries = int(rec.get("tries") or 0) + 1
    try:
        ol.log_error("edits_defer", f"{claim.stem} {tries}번째 합류 고장 — {type(exc).__name__}: {exc}"[:300], sid)
    except Exception:  # noqa: BLE001
        _note(f"{sid} 셸 뒤 기록 {claim.stem} 합류 고장({type(exc).__name__}) — 고장 기록도 못 남김")
    if tries < MAX_TRIES:
        try:
            core.dump_json(claim, {**rec, "tries": tries})
            os.replace(claim, claim.with_suffix(".json"))  # 다음 합류가 이어 적는다
            return
        except (OSError, ol.LedgerError):
            pass
    _note(f"{sid} 셸 뒤 기록 {claim.stem} 을 {tries}번 합류하지 못해 버렸습니다")
    _unlink(claim)
    _unlink(claim.with_suffix(".out"))


def _join_session(sid: str, force: bool) -> list[dict[str, Any]]:
    folder = post_dir(sid)
    deadline = time.monotonic() + CLAIM_WAIT
    rows: list[dict[str, Any]] = []
    while True:
        try:
            names = os.listdir(folder)
        except OSError:
            return rows
        _reclaim_stale(folder, names)
        try:
            names = sorted(os.listdir(folder), key=lambda n: (folder / n).stat().st_mtime_ns)
        except OSError:
            names = sorted(os.listdir(folder)) if folder.is_dir() else []
        for n in names:
            if not n.endswith(".json"):
                continue
            src = folder / n
            if not force and not src.with_suffix(".out").is_file():
                continue  # 뒤 훅은 준비된 결과만 — 기다리지 않는다
            claim = _claim(src)
            if claim is not None:
                rows += _settle_one(sid, claim)
        # 남김없이 합류할 때는 다른 훅이 쥐고 적는 중인 것이 끝나기를 기다린다 — 판정이 빠진 줄을 보고 합격을 적지 않게
        if not force or not has_pending(folder.parent) or time.monotonic() > deadline:
            return rows
        time.sleep(_POLL)


def join(sids: Iterable[str | None], force: bool = True) -> list[dict[str, Any]]:
    """창들의 뒤 기록을 합류한다. `force` 가 아니면 결과가 준비된 것만 한다(뒤 훅)."""
    rows: list[dict[str, Any]] = []
    for sid in dict.fromkeys(str(s) for s in sids if s):
        if has_pending(core.session_dir(sid)):
            rows += _join_session(sid, force)
    return rows


def _card_ranges(card: Any) -> tuple[str, dict[str, Any]] | None:
    events = ol.tasks_root() / str(card) / "events.jsonl" if card else None
    return core._card_ranges(events) if events is not None and events.is_file() else None


def _card_status(card: Any) -> str | None:
    got = _card_ranges(card)
    return got[0] if got else None


def card_sessions(card: str | None) -> list[str]:
    """카드에 붙은 창들. 카드 장부가 없거나 깨졌으면 빈 목록."""
    got = _card_ranges(card)
    return list(got[1]) if got else []


def join_card(sid: str | None, card: str | None = None) -> list[dict[str, Any]]:
    """이 창과, 이 창 카드(또는 `card`)에 붙은 다른 창들까지 남김없이 합류한다 — 장부를 읽어 판단하는 곳 앞에서."""
    rows = join([sid])
    target = card or (core.current_card(sid) if sid else None)
    return rows + join([s for s in card_sessions(target) if s != sid])


# ---------------------------------------------------------------- 캐시

def remember(sid: str, repo: str, t_ns: int, paths: list[str]) -> None:
    """저장소별 마지막 git status 결과를 남긴다. 더 새것일 때만 바꾼다. 실패는 삼킨다(다음 앞 훅이 예전 길로 간다)."""
    path = core.session_dir(sid) / CACHE_NAME
    got = _load(path)
    cache = got if isinstance(got, dict) else {}
    old = cache.get(repo)
    if isinstance(old, dict) and isinstance(old.get("t_ns"), int) and old["t_ns"] >= t_ns:
        return
    cache[repo] = {"ok": True, "t_ns": int(t_ns), "paths": sorted(paths)}
    try:
        core.dump_json(path, cache)
    except (OSError, ol.LedgerError):
        pass


def cached_baseline(sid: str, repo: str | None, t0_ns: int) -> dict[str, Any] | None:
    """캐시로 낸 앞 기록 칸. 꺼져 있거나 · 합류 못 한 뒤 기록이 남았거나 · 같은 저장소의 성공한 캐시가 없으면 None."""
    if not repo or not defer_on():
        return None
    session = core.session_dir(sid)
    entry = None if has_pending(session) else cache_entry(session, repo)
    if entry is None:
        return None
    from .edits_shell import SCOPE
    return {"scope": SCOPE, "status_ok": True, "t0_ns": t0_ns, "since_ns": entry["t_ns"],
            "files": {p: edits_bash._stat(Path(repo) / p) for p in entry["paths"]}}


# ---------------------------------------------------------------- 하루 치우기

def sweep_stale(cutoff: float) -> int:
    """모든 창의 `bash_post/` 에서 `cutoff`(초) 전부터 그대로인 뒤 기록을 치운다(`edits_bash.prune_stale_pre` 가 부른다).

    떨어진 git 결과가 있으면 합류해 적고 지운다. 결과가 없으면 지금 git 을 부르지 않는다 — 그새 바뀐 것까지 그 명령
    몫으로 잡힌다. 훅 로그를 남기고 지운다. 짝 없는 결과 파일도 지운다. 치운 개수를 낸다. 실패는 삼킨다."""
    removed = 0
    try:
        folders = [d / POST_DIR for d in (ol.tasks_root() / "_sessions").iterdir()]
    except OSError:
        return 0
    for folder in folders:
        try:
            entries = [(n, (folder / n).stat().st_mtime) for n in os.listdir(folder)]
        except OSError:
            continue
        sid = folder.parent.name
        for n, mtime in entries:
            if mtime >= cutoff or not n.endswith((".json", ".claim")):
                continue
            claim = _claim(folder / n) if n.endswith(".json") else folder / n
            if claim is None:
                continue
            removed += 1
            rec = _load(claim)
            if isinstance(rec, dict) and _result(claim.with_suffix(".out"), rec, wait=False) is not None:
                _settle_one(sid, claim)
                continue
            _note(f"{sid} 셸 뒤 기록 {claim.stem} 이 하루 넘게 합류되지 않았고 git 결과도 없어 지웠습니다")
            _unlink(claim)
            _unlink(claim.with_suffix(".out"))
        for n, mtime in entries:  # 짝 없는 떨어진 git 결과(`.out` · 쓰다 만 `.out.tmp`) · 쥐다 죽은 표시(`.lock`)
            stem = n.split(".out", 1)[0]
            if mtime < cutoff and (n.endswith(".lock") or ".out" in n
                                   and not any((folder / (stem + x)).exists() for x in (".json", ".claim"))):
                removed += _unlink(folder / n)
    return removed
