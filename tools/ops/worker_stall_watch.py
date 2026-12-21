"""worker_supervisor 의 매달린 자식 감시(설계서 ``docs/specs/2026-12-21-railway-risk-three-bundles_SPEC.md`` 3.5 ③).

``tools/ops/worker_supervisor.py`` 가 500줄 상한을 넘지 않게 떼어 낸 모듈이다. 동작 설명은 그 파일의
머리말에 있다. 감독자는 앱을 import 하지 않으므로 이 모듈도 앱을 import 하지 않는다(Sentry 보고만 예외).
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]

#: 자식이 "살아 있음" 파일을 쓰는 폴더 env. 정본은 ``foms.services.loop_heartbeat.ALIVE_DIR_ENV`` — 감독자는
#: 앱을 import 하지 않으므로 글자로 둔다(같은 글자임을 tests/contracts/runtime/test_worker_supervisor_contract.py 가 지킨다).
ALIVE_DIR_ENV = "FOMS_WORKER_ALIVE_DIR"
#: 매달린 자식을 어떻게 할지. 설계서 3.5 순서대로 첫 한 주는 ``log`` 만 — 헛잡힘이 없으면 사람 승인으로 ``kill``.
STALL_ACTION_ENV = "FOMS_SUPERVISOR_STALL_ACTION"
STALL_ACTIONS = ("log", "kill", "off")
DEFAULT_STALL_ACTION = "log"
#: 멈춤 기준의 바닥(초). 기준 = max(예산 × 2, 이 값).
STALL_FLOOR_SECONDS = 600.0
#: 등록부를 못 읽을 때 쓸 예산(초).
FALLBACK_STALL_BUDGET_SECONDS = 600.0
#: 파일을 훑는 간격(초) — 0.5초 tick 마다 폴더를 읽지 않는다.
STALL_CHECK_SECONDS = 30.0
#: 지금 자식이 아닌 pid 의 파일(rq 작업 자식 등)을 지우는 나이(초).
ORPHAN_ALIVE_FILE_SECONDS = 3600.0


def _ensure_repo_on_path() -> None:
    # ``python tools/ops/worker_supervisor.py`` 로 뜨면 sys.path[0] 이 tools/ops 라 foms 를 못 찾는다.
    if str(REPO_ROOT) not in sys.path:
        sys.path.append(str(REPO_ROOT))


def stall_action_from_env(env: Mapping[str, str]) -> str:
    """``FOMS_SUPERVISOR_STALL_ACTION`` 을 읽는다. 없거나 모르는 값이면 ``log``(조용히 kill 로 가지 않게)."""
    value = (env.get(STALL_ACTION_ENV) or "").strip().lower()
    return value if value in STALL_ACTIONS else DEFAULT_STALL_ACTION


def prepare_alive_dir(env: Any) -> Optional[str]:
    """"살아 있음" 파일 폴더를 정해 자식 env 에 심고, 남아 있던 옛 파일을 지운다(:func:`prepare_ready_file` 과 같은 방식).

    Args:
        env: 자식이 물려받을 env(``os.environ``). 경로를 여기에 심는다.

    Returns:
        폴더 경로. 만들지 못했으면 None(멈춤 감시 없이 계속 — 감독자가 죽으면 안 된다).
    """
    path = env.get(ALIVE_DIR_ENV) or os.path.join(tempfile.gettempdir(), f"foms-alive-{os.getpid()}")
    try:
        os.makedirs(path, exist_ok=True)
        for name in os.listdir(path):
            try:
                os.remove(os.path.join(path, name))
            except OSError:
                pass
    except OSError as exc:
        print(f"[supervisor] stall watch disabled - could not prepare alive dir: {type(exc).__name__}", flush=True)
        return None
    env[ALIVE_DIR_ENV] = path
    return path


def report_stall_to_sentry(message: str) -> None:
    """멈춤 한 건을 Sentry 로 올린다. ``SENTRY_DSN`` 이 없으면 아무것도 안 한다(그때만 앱 모듈을 import)."""
    if not (os.environ.get("SENTRY_DSN") or "").strip():
        return
    _ensure_repo_on_path()
    from foms.services.loop_heartbeat import capture_exception, init_sentry_once

    init_sentry_once()
    capture_exception(message)

    init_sentry_once()
    capture_exception(message)


class StallWatchMixin:
    """:class:`worker_supervisor.Supervisor` 에 섞는 멈춤 감시 메서드 모음(상태 칸은 Supervisor 가 만든다)."""

    # --- 매달린 자식 ------------------------------------------------------------------------
    def _watch_stalls(self, now: float) -> None:
        """TERM 뒤 기한이 지난 자식을 KILL 하고, 때가 되면 "살아 있음" 파일을 훑는다."""
        if self._stall_action == "off" or not self._alive_dir:
            return
        for slot in self.slots:
            if slot.kill_deadline is not None and slot.proc is not None and now >= slot.kill_deadline:
                if slot.proc.poll() is None:
                    self._log(f"[supervisor] {slot.job.name} did not stop in {self._stop_grace}s after "
                              f"stall TERM - KILL")
                    try:
                        slot.proc.kill()
                    except OSError:
                        pass
                slot.kill_deadline = None
        if self._next_stall_check is not None and now < self._next_stall_check:
            return
        self._next_stall_check = now + STALL_CHECK_SECONDS
        files = self._read_alive_files()
        mine = {getattr(s.proc, "pid", None) for s in self.slots if s.proc is not None}
        wall = self._wall()
        for pid, entries in files.items():
            if pid not in mine and all(wall - mtime > ORPHAN_ALIVE_FILE_SECONDS for _k, mtime, _i in entries):
                self._forget_alive_files(pid)
        for slot in self.slots:
            if slot.proc is None or slot.phase != "main" or slot.kill_deadline is not None:
                continue
            pid = getattr(slot.proc, "pid", None)
            verdict = self._stall_verdict(slot, files.get(pid, []), now, wall)
            if verdict is not None:
                self._act_on_stall(slot, pid, verdict, now)

    def _stall_verdict(self, slot: Any, entries: list, now: float, wall: float) -> Optional[str]:
        """자식이 매달렸으면 사유 글(로그 · Sentry 용, 손님 정보 없음), 아니면 None.

        이 자식이 뜬 뒤에 쓴 파일만 본다(같은 pid 를 물려받은 옛 파일 무시). 파일이 여럿이면(종류 여럿)
        **모두** 묵어야 매달림이다. 뜬 지 기준 시간이 안 지난 자식은 봐준다.
        """
        fresh_entries = [e for e in entries if e[1] >= slot.started_wall]
        if not fresh_entries:
            return None  # 한 번도 안 쓴 자식 — 판단할 근거가 없다
        reasons = []
        for kind, mtime, interval in fresh_entries:
            age = wall - mtime
            if age <= STALL_FLOOR_SECONDS:
                return None  # 바닥보다 신선하면 예산을 읽을 것도 없다(등록부 import 를 아낀다)
            limit = max(self._stall_budget(kind, interval) * 2, STALL_FLOOR_SECONDS)
            if age <= limit or now - slot.started_at <= limit:
                return None
            reasons.append(f"{kind} {int(age)}s > {int(limit)}s")
        return ", ".join(reasons)

    def _act_on_stall(self, slot: Any, pid: Optional[int], verdict: str, now: float) -> None:
        kill = self._stall_action == "kill"
        if slot.stall_alerted_pid != pid:  # 같은 자식엔 한 번만 알린다
            slot.stall_alerted_pid = pid
            message = f"[supervisor] {slot.job.name} pid={pid} stalled ({verdict}) - {'TERM' if kill else 'log only'}"
            self._log(message)
            self._safe_alert(message)
        if not kill:
            return
        slot.kill_deadline = now + self._stop_grace
        try:
            slot.proc.terminate()
        except OSError:
            pass

    def _safe_alert(self, message: str) -> None:
        try:
            self._alert(message)
        except Exception as exc:  # noqa: BLE001 - 알림 실패로 PID 1 이 죽으면 안 된다
            self._log(f"[supervisor] stall alert failed: {type(exc).__name__}")

    def _read_alive_files(self) -> dict:
        """폴더의 파일을 ``{pid: [(kind, 수정 시각, 신고 간격), ...]}`` 로 읽는다. 못 읽으면 빈 dict."""
        found: dict = {}
        try:
            names = os.listdir(self._alive_dir)
        except OSError:
            return found
        for name in names:
            pid_text, _, kind = name.partition(".")
            if not pid_text.isdigit() or not kind:
                continue
            path = os.path.join(self._alive_dir, name)
            try:
                mtime = os.stat(path).st_mtime
                with open(path, encoding="ascii", errors="replace") as handle:
                    raw = handle.read(32).strip()
            except OSError:
                continue
            interval = int(raw) if raw.isdigit() and int(raw) > 0 else None
            found.setdefault(int(pid_text), []).append((kind, mtime, interval))
        return found

    def _forget_alive_files(self, pid: Optional[int]) -> None:
        """끝난 자식의 파일을 지운다(쌓이지 않게)."""
        if not self._alive_dir or pid is None:
            return
        prefix = f"{pid}."
        try:
            names = os.listdir(self._alive_dir)
        except OSError:
            return
        for name in names:
            if name.startswith(prefix):
                try:
                    os.remove(os.path.join(self._alive_dir, name))
                except OSError:
                    pass
