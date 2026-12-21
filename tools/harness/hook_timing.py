"""훅 걸린 시간 적기 · 읽기(설계서 §3.1-6 · §9.2).

훅 배분기(`order_hook.py`)가 사건마다 걸린 시간을 `tasks/_log/hook_ms.log` 에 JSON 한 줄씩 남기고,
기간 보고(`order_report.py`)가 그 값으로 "훅 걸린 시간의 95% 가 0.3초 안"을 잰다.

- 걸린 시간 `ms` 는 훅 프로세스가 뜬 때부터 잰다(파이썬이 뜨는 시간까지 든다 — 기준 0.3초가 그렇게 잡혔다).
  뜬 때를 모르는 곳에서는 배분기 안에서 잰 시간을 넣고 `whole` 을 거짓으로 둔다.
- 이 파일은 사슬 장부가 아니다(잠금 · 지문 없이 한 줄 덧붙이기). 잘린 줄은 읽을 때 건너뛴다.
  이름 끝을 `.jsonl` 로 두지 않는다 — 장부 검사(`order_ledger_checks.is_ledger_rel`)가 이름 표나 끝 표시로 장부를 가리지만, 사슬 없는 기록이 장부처럼 보이지 않게 따로 둔다.
- 적기 · 정리가 실패해도 예외를 내지 않는다 — 시간 적기 때문에 훅이 깨지면 안 된다.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

FILE_NAME = "hook_ms.log"
# `git -C 폴더 commit …` 의 `commit` 처럼 git 바로 뒤 첫 낱말(앞에 붙는 -C · -c 값과 --옵션은 건너뛴다).
_GIT_VERB = re.compile(r"(?:^|[\s;&|(`'\"])git(?:\s+-[cC]\s+\S+|\s+--[\w-]+(?:=\S+)?)*\s+([a-z][a-z-]*)")
_KST = timezone(timedelta(hours=9))
_EPOCH_DIFF = 11644473600  # 1601-01-01 → 1970-01-01 초


def _start_epoch_windows() -> float | None:
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
    ft = [wintypes.FILETIME() for _ in range(4)]
    if not k.GetProcessTimes(k.GetCurrentProcess(), *[ctypes.byref(f) for f in ft]):
        return None
    return ((ft[0].dwHighDateTime << 32) | ft[0].dwLowDateTime) / 1e7 - _EPOCH_DIFF


def process_age_ms() -> float | None:
    """이 프로세스가 뜬 뒤 지난 시간(ms). 모르면 None."""
    try:
        if sys.platform == "win32":
            start = _start_epoch_windows()
            return None if start is None else (time.time() - start) * 1000
        stat = Path("/proc/self/stat").read_text(encoding="ascii")
        ticks = int(stat.rsplit(")", 1)[1].split()[19])  # 22번째 칸 starttime
        uptime = float(Path("/proc/uptime").read_text(encoding="ascii").split()[0])
        return (uptime - ticks / os.sysconf("SC_CLK_TCK")) * 1000
    except Exception:  # noqa: BLE001 — 못 재면 배분기 안 시간으로 갈음한다
        return None


def _now_kst() -> str:
    return datetime.now(_KST).isoformat(timespec="seconds")


def _quiet(message: str) -> None:
    try:
        from shared_utils import hook_log  # type: ignore[import-not-found]
        hook_log(message, tag="hook_timing")
    except Exception:  # noqa: BLE001
        pass


def git_verbs(command: Any) -> list[str]:
    """명령에 든 git 하위 명령(commit · rebase · log …)을 나온 차례로, 겹치지 않게 넷까지."""
    found: list[str] = []
    for m in _GIT_VERB.finditer(str(command or "")):
        if m.group(1) not in found:
            found.append(m.group(1))
    return found[:4]


def record(log_dir: Path, hook: str, session: Any, run_ms: float, git: bool | None = None,
           fast: bool = False, command: str | None = None) -> None:
    """사건 한 건의 걸린 시간을 한 줄 덧붙인다. 어떤 일이 있어도 예외를 내지 않는다.

    `fast` — 읽기 명령이라 장부를 열지 않고 끝난 셸 명령 훅(`.claude/hooks/bash_fast.py`)이면 참으로 적는다.
    `command` — 셸 명령이면 그 글. git 하위 명령만 `verbs` 칸에 적는다(어떤 git 명령이 느린지 가르려고, 12-21).
    """
    try:
        age = process_age_ms()
        row: dict[str, Any] = {"t": _now_kst(), "session": str(session) if session else None, "hook": hook,
                               "ms": round(age if age is not None else run_ms, 1),
                               "run_ms": round(run_ms, 1), "whole": age is not None}
        if git is not None:
            row["git"] = git
        if fast:
            row["fast"] = True
        verbs = git_verbs(command) if git and command else []
        if verbs:
            row["verbs"] = verbs
        log_dir.mkdir(parents=True, exist_ok=True)
        with open(log_dir / FILE_NAME, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception as exc:  # noqa: BLE001 — 시간 적기가 훅을 깨면 안 된다
        _quiet(f"훅 걸린 시간 적기 실패: {type(exc).__name__}")


def read(log_dir: Path) -> list[dict[str, Any]]:
    """적힌 줄들. 파일이 없거나 못 읽으면 빈 목록, 깨진 줄은 건너뛴다."""
    try:
        text = (log_dir / FILE_NAME).read_text(encoding="utf-8")
    except OSError:
        return []
    rows = []
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("ms"), (int, float)):
            rows.append(row)
    return rows


def label(row: dict[str, Any]) -> str:
    """보고에 보일 사건 이름. git 이 든 Bash 는 따로 묶는다."""
    hook = str(row.get("hook"))
    return f"{hook}(git)" if row.get("git") else hook


def samples(log_dir: Path, cutoff: datetime, sessions: Iterable[str]) -> list[dict[str, Any]]:
    """기간 안에 그 창들에서 잰 줄들."""
    wanted = set(sessions)
    out = []
    for row in read(log_dir):
        try:
            when = datetime.fromisoformat(str(row.get("t")))
        except ValueError:
            continue
        if when >= cutoff and row.get("session") in wanted:
            out.append(row)
    return out


def prune(log_dir: Path, days: int, now: datetime | None = None) -> None:
    """`days` 일보다 오래된 줄을 지운다. 실패해도 예외를 내지 않는다."""
    try:
        path = log_dir / FILE_NAME
        if not path.is_file():
            return
        cutoff = (now or datetime.now(_KST)) - timedelta(days=days)
        keep = []
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                if datetime.fromisoformat(str(json.loads(line).get("t"))) >= cutoff:
                    keep.append(line)
            except (ValueError, AttributeError):
                continue
        here = str(Path(__file__).resolve().parent)
        if here not in sys.path:
            sys.path.insert(0, here)
        from atomic_replace import atomic_write_text  # type: ignore[import-not-found]

        atomic_write_text(path, "".join(x + "\n" for x in keep))
    except Exception as exc:  # noqa: BLE001
        _quiet(f"훅 걸린 시간 정리 실패: {type(exc).__name__}")
