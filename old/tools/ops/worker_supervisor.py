"""WORKER 컨테이너의 배경 작업 감독자 — ``start.sh`` WORKER 가지가 ``exec`` 로 넘겨 PID 1 이 된다.

설계서: ``docs/specs/2026-09-29-worker-loop-supervisor-spec.md``.

왜 필요한가
-----------
- 2026-09-08: 큐 소비자(rq)를 ``exec`` 로 띄워 PID 1 이었는데, 운행 중 Redis 재시작에 rq 가
  스스로 끝나자 컨테이너째 멈췄다(Railway ON_FAILURE 는 정상 종료를 실패로 안 본다).
  → ``start.sh`` 에 셸 감시 루프를 붙였지만 **rq 하나만** 지켰다.
- 2026-09-10: ``&`` 로 한 번 띄운 네이버 정산 루프가 매일 05:31 성공 직후 죽었고, 감독자가
  없어 다음 배포까지 조용히 멈췄다. 나머지 루프 4개도 같은 처지였다.

이 모듈이 지키는 것
-------------------
- 작업 목록의 **정본**: :func:`worker_jobs`. 켜짐 조건 env·기본값은 예전 ``start.sh`` 의 ``&``
  줄들과 같다(``${VAR:-기본}`` = 비었거나 없으면 기본).
- 어떤 이유로 끝나든 다시 켠다. 대기는 작업마다 5초에서 두 배씩 최대 60초, 60초 이상 살았으면
  5초로 되돌린다(예전 셸 rq 감시 루프와 같은 규칙).
- 큐 소비자는 켜기 전마다 Redis PING 을 기다린다(실패해도 켠다 — 다음 바퀴에서 다시 기다림).
- TERM/INT: 모든 자식에 TERM → 최대 ``FOMS_SUPERVISOR_STOP_GRACE_SECONDS``(기본 25)초 기다림 →
  남은 자식 KILL → exit 0. rq 는 TERM 에 진행 중 잡을 마치고 끝난다.
- PID 1 이면 떠돌이 손자 프로세스(rq 작업 자식 등)도 거둬 좀비가 쌓이지 않게 한다.
- 부팅 순서: 큐 소비자(rq)를 **혼자 먼저** 켜고, 나머지 루프(``Job.deferred``)는 rq 가 큐를 듣기
  시작했다는 표식 파일이 생기거나 ``FOMS_SUPERVISOR_DEFER_LOOPS_SECONDS``(기본 30)초가 지나면 켠다.
  재배포 때 Railway 는 새 컨테이너 시작 약 7초 뒤 옛 컨테이너를 내리는데, 자식 6개가 CPU 1개를
  나눠 앱을 import 하느라 새 rq 준비가 p50 20초 걸려 그 사이 큐를 처리하는 프로세스가 0개였다
  (2026-10-01 운영 실측 30일 157회, 합계 44분). 값 0 이면 예전처럼 모두 동시에 켠다. 한 번 열린
  문은 다시 닫지 않는다 — 운행 중 rq 재시작이 다른 루프를 멈추지 않는다.
- 매달린 자식(설계서 ``docs/specs/2026-12-21-railway-risk-three-bundles_SPEC.md`` 3.5 ③): 죽지 않고 멈춘
  자식은 위 재시작 규칙에 안 걸린다. 자식의 ``emit_heartbeat`` 가 ``ALIVE_DIR_ENV`` 폴더에
  ``<pid>.<worker_kind>`` 파일을 tick 마다 다시 쓰고, 감독자는 그 파일이 ``max(예산 × 2, 600초)``
  넘게 묵으면 ``FOMS_SUPERVISOR_STALL_ACTION`` 대로 한다 — ``log``(기본: 기록 + Sentry, 같은 자식엔 한
  번) | ``kill``(TERM → 정지 기한 뒤 KILL, 다시 띄우기는 위 규칙) | ``off``. 파일을 한 번도 안 쓴 자식은
  판단할 근거가 없어 보지 않는다. 감독자는 DB 를 열지 않는다(예산은 등록부를 import 해 읽는다).
"""
from __future__ import annotations

import argparse
import os
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Callable, Mapping, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parents[2]
# 멈춤 감시 모듈(같은 폴더) — 경로로 직접 실행하거나 시험이 경로로 불러와도 찾도록 폴더를 sys.path 에 둔다.
sys.path[:0] = [p for p in [str(Path(__file__).resolve().parent)] if p not in sys.path]
from worker_stall_watch import (  # noqa: E402,F401 - 일부는 다시 내보내기(시험이 이 모듈 이름으로 쓴다)
    ALIVE_DIR_ENV, DEFAULT_STALL_ACTION, FALLBACK_STALL_BUDGET_SECONDS, STALL_ACTION_ENV, STALL_ACTIONS,
    StallWatchMixin, _ensure_repo_on_path, prepare_alive_dir, report_stall_to_sentry, stall_action_from_env,
)

BACKOFF_START_SECONDS = 5
BACKOFF_MAX_SECONDS = 60
HEALTHY_RUN_SECONDS = 60
STOP_GRACE_ENV = "FOMS_SUPERVISOR_STOP_GRACE_SECONDS"
#: 자식에게 "부팅 템플릿 워밍을 건너뛰라" 고 알리는 env. 정본은
#: ``foms.services.common.template_warm.SKIP_ENV`` — 감독자는 앱을 import 하지 않으므로 글자로 둔다
#: (같은 글자임을 tests/performance/test_template_warm.py 가 지킨다). 자식들은 HTML 을 그리지 않는데
#: 각자 워밍까지 하느라 재배포 때 rq 준비가 늦어졌다(2026-10-01 운영 실측 p50 20초).
TEMPLATE_WARM_SKIP_ENV = "FOMS_SKIP_TEMPLATE_WARM"
#: 부팅 때 미룬 루프(``Job.deferred``)를 rq 준비까지 기다려 줄 최대 초. 0 이하면 미루지 않는다.
DEFER_LOOPS_ENV = "FOMS_SUPERVISOR_DEFER_LOOPS_SECONDS"
#: 기본 30초 — 지금 rq 준비 p90(약 30초)를 덮고, 루프 쪽 시각 창(자동발송·정산 10분, 수집 간격
#: 30분, 알림 재촉 60초)에 비해 충분히 짧다. rq 가 일찍 준비되면 그때 바로 연다.
DEFAULT_DEFER_LOOPS_SECONDS = 30.0
#: rq 러너에게 "큐를 듣기 시작하면 이 경로에 파일을 만들라" 고 알리는 env. 정본은
#: ``tools/ops/run_rq_worker.py`` 의 ``READY_FILE_ENV`` — 감독자는 앱을 import 하지 않으므로 글자로
#: 둔다(같은 글자임을 tests/contracts/runtime/test_worker_boot_order.py 가 지킨다).
RQ_READY_FILE_ENV = "FOMS_RQ_READY_FILE"
DEFAULT_STOP_GRACE_SECONDS = 25
#: 컨테이너 시작 때 한 번 돌리는 '끊긴 상담 AI 시험 풀기'(큐 소비자를 켜기 전) — 스크립트 경로 · 기다릴 최대 초.
RELEASE_EVALS_SCRIPT = "tools/ops/release_interrupted_evals.py"
RELEASE_EVALS_TIMEOUT_SECONDS = 30
TICK_SECONDS = 0.5


@dataclass(frozen=True)
class Job:
    """감독할 작업 하나.

    Attributes:
        name: 로그에 쓰는 이름.
        argv: 실행 명령(저장소 루트 기준 상대 경로).
        pre_argv: 켜기 **전마다** 먼저 돌릴 명령(끝날 때까지 기다리고, 실패해도 본 명령을 켠다).
        deferred: 부팅 때 큐 소비자가 준비될 때까지(최대 ``defer_seconds``) 켜지 않는다.
    """

    name: str
    argv: tuple[str, ...]
    pre_argv: Optional[tuple[str, ...]] = None
    deferred: bool = False


def _env(env: Mapping[str, str], key: str, default: str) -> str:
    """셸 ``${KEY:-default}`` 와 같다 — 없거나 빈 값이면 기본값."""
    return env.get(key) or default


def worker_jobs(env: Mapping[str, str], python: str = sys.executable) -> list[Job]:
    """WORKER 컨테이너가 돌리는 작업 목록(배선의 정본).

    Args:
        env: 환경 변수(켜짐 조건·간격).
        python: 자식 프로세스에 쓸 파이썬.

    Returns:
        켤 작업 목록. 큐 소비자(``rq_worker``)는 항상 마지막에 있고, 그 앞의 루프는 모두
        ``deferred`` 다(새 루프를 배선해도 자동으로 rq 뒤에 켜진다).
    """
    jobs: list[Job] = []

    # P0 긴급 알림 escalation 스윕 (알림 Phase 3C): FOMS 에 in-process 스케줄러가 없어 WORKER 에서
    # long-running 루프로 돈다(--loop = 앱 1회 부팅 후 주기 스윕). 다중 replica 여도 멱등.
    if env.get("FOMS_ESCALATION_LOOP_ENABLED") == "1":
        jobs.append(Job("notification_escalation", (
            python, "scripts/maintenance/run_notification_escalation.py", "--loop",
            "--interval", _env(env, "FOMS_ESCALATION_INTERVAL_SECONDS", "60"), "--json")))

    # '상담 먼저' 알림톡 카톡 실패 → 링크 문자 자동 발송(설계서 2026-10-21). 기본 off.
    if env.get("FOMS_SHARE_CONSULT_SMS_FALLBACK_ENABLED") == "1":
        jobs.append(Job("share_consult_sms_fallback", (
            python, "scripts/maintenance/run_share_consult_fallback.py", "--loop",
            "--interval", _env(env, "FOMS_SHARE_CONSULT_SMS_INTERVAL_SECONDS", "60"), "--json")))

    # 네이버 스마트스토어 주문 수집 (NAVER-INGEST-01). **WORKER 에서만** 돈다 — 커머스API센터 호출 IP
    # 한도 3 = Railway static IP 3 이라 네이버로 나가는 HTTP 는 이 서비스 한 곳으로 모은다. 기본 off.
    if env.get("FOMS_NAVER_SYNC_ENABLED") == "1":
        jobs.append(Job("naver_order_sync", (
            python, "scripts/maintenance/run_naver_order_sync.py", "--loop",
            "--interval", _env(env, "FOMS_NAVER_SYNC_INTERVAL_SECONDS", "300"), "--json")))

    # 네이버 발송처리 자동 실행 (NAVER-AUTODISPATCH-01). 평일 정해진 시각(기본 16:50 KST)에 일괄
    # 발송처리를 대신한다. 되돌릴 수 없는 조작이라 기본 off, 하루 1회 계약은 서비스가 DB 로 지킨다.
    if env.get("FOMS_NAVER_AUTO_DISPATCH_ENABLED") == "1":
        jobs.append(Job("naver_auto_dispatch", (
            python, "scripts/maintenance/run_naver_auto_dispatch.py", "--loop",
            "--at", _env(env, "FOMS_NAVER_AUTO_DISPATCH_AT", "16:50"),
            "--window", _env(env, "FOMS_NAVER_AUTO_DISPATCH_WINDOW_MINUTES", "10"), "--json")))

    # 네이버 정산 동기화 (SETTLE-CHANNEL-01 §4). 새벽(기본 05:30 KST)에 돈다. 파티션 통째 교체라
    # 창 안에서 여러 번 깨어나도 결과가 같다(멱등). 기본 off.
    if env.get("FOMS_NAVER_SETTLE_SYNC_ENABLED") == "1":
        jobs.append(Job("naver_settle_sync", (
            python, "scripts/maintenance/run_naver_settle_sync.py", "--loop",
            "--at", _env(env, "FOMS_NAVER_SETTLE_SYNC_AT", "05:30"),
            "--window", _env(env, "FOMS_NAVER_SETTLE_SYNC_WINDOW_MINUTES", "10"), "--json")))

    # 좌표 스윕 (GEO-SWEEP-01): 좌표 없는 주문을 미리 지오코딩 큐에 넣는다. 스윕은 멱등(enqueue 전에
    # pending + 시도 표식을 커밋)이라 replica 가 여럿이어도 큐가 부풀지 않는다.
    if env.get("FOMS_GEOCODE_SWEEP_ENABLED") == "1":
        jobs.append(Job("geocode_sweep", (
            python, "scripts/maintenance/run_geocode_sweep.py", "--loop",
            "--interval", _env(env, "FOMS_GEOCODE_SWEEP_INTERVAL_SECONDS", "60"), "--json")))

    # AI 상담팀원 감시 루프(설계서 2026-10-27-cs-ai-agent 3.2 · 플랜 C1-3). 두 브랜드 상담을 읽기만 하고(채널톡 GET 만)
    # 아침 보고 · 약속 넘김 · 웹훅 경보를 FOMS 앱 안 알림으로 낸다 — 채널톡 쓰기 · AI · RQ 없음. 15분 바퀴, 기본 off.
    # 바로 끄기는 SystemSetting(매 바퀴 읽음) — env 는 켜기용이라 간격 env 도 두지 않는다. 바퀴는 대표 잠금으로
    # 하나씩 돌고(재배포 겹침) TERM 을 받으면 쓰기를 시작하지 않고 끝난다.
    # 빠른 길(설계서 17.3 · 플랜 C10-1)은 같은 env 로 켜는 따로 도는 자식이다 — 5초 차례 · 15분 바퀴와 다른 대표 잠금이라
    # 15분 바퀴가 보정 · 아침 보고로 잠금을 쥐어도 막히지 않는다. 실제 일은 관리 화면 빠른 길 스위치(처음 끔)가 켜야 한다.
    if env.get("FOMS_CS_LOOP_ENABLED") == "1":
        jobs.append(Job("cs_loop", (
            python, "scripts/maintenance/run_cs_loop.py", "--loop", "--interval", "900", "--json")))
        jobs.append(Job("cs_realtime", (python, "scripts/maintenance/run_cs_realtime.py", "--loop", "--json")))

    # AI 상담팀원 그림 미리 읽기(설계서 17.11 (b)) — 손님 그림이 온 순간 따로 읽어 두는 2초 차례. 빠른 길 · 15분 바퀴와 다른
    # 대표 잠금이다. 처음 끔인 기능이라 따로 켠다(끈 동안 WORKER 메모리가 늘지 않게) — 실제 일은 관리 화면 '그림 읽기'가 켠다.
    if env.get("FOMS_CS_IMAGE_READ_ENABLED") == "1":
        jobs.append(Job("cs_image_read", (python, "scripts/maintenance/run_cs_image_read.py", "--loop", "--json")))

    # 큐 소비 본체. `rq worker` CLI 대신 러너를 쓰는 이유: rq 하트비트 자리에서 RQ_WORKER 행을
    # side_effect_worker_heartbeats 에 함께 남긴다(2026-02 워커 offline 을 표만 봐서 몰랐다).
    # 루프는 전부 rq 뒤로 미룬다. 수집·정산은 같은 결과, 자동발송은 DB 로 하루 1회가 막혀 있어
    # 몇 초 늦게 켜도 안전하다. 큐 소비가 멎는 쪽이 사용자에게 바로 보인다(버튼 무반응).
    jobs = [replace(job, deferred=True) for job in jobs]

    redis_url = env.get("REDIS_URL", "")
    jobs.append(Job(
        "rq_worker",
        (python, "tools/ops/run_rq_worker.py", "--url", redis_url, "--queues", "default"),
        pre_argv=(python, "tools/ops/wait_for_redis.py", "--url", redis_url,
                  "--timeout", _env(env, "FOMS_REDIS_WAIT_SECONDS", "300")),
    ))
    return jobs


@dataclass
class _Slot:
    job: Job
    proc: Any = None
    phase: str = "idle"  # idle | pre | main
    started_at: float = 0.0
    next_start: float = 0.0
    backoff: int = BACKOFF_START_SECONDS
    started_wall: float = 0.0  # 파일 수정 시각과 견줄 벽시계 시작 시각
    stall_alerted_pid: Optional[int] = None  # 이 pid 엔 이미 알렸다(log 반복 억제)
    kill_deadline: Optional[float] = None  # kill: TERM 을 보냈고, 이 시각까지 안 끝나면 KILL


def next_backoff(previous: int, ran_seconds: float) -> int:
    """다음 재시작까지 기다릴 초. 오래 살았으면 되돌리고, 즉사가 반복되면 두 배씩(상한 60)."""
    if ran_seconds >= HEALTHY_RUN_SECONDS:
        return BACKOFF_START_SECONDS
    return min(previous * 2, BACKOFF_MAX_SECONDS)


class Supervisor(StallWatchMixin):
    """작업들을 켜고, 끝나면 대기 뒤 다시 켜고, 정지 신호에 모두 정리한다."""

    def __init__(
        self,
        jobs: Sequence[Job],
        *,
        spawn: Optional[Callable[[Sequence[str]], Any]] = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        log: Callable[[str], None] = lambda line: print(line, flush=True),
        stop_grace: float = DEFAULT_STOP_GRACE_SECONDS,
        reap_orphans: Optional[bool] = None,
        defer_seconds: float = 0.0,
        ready_probe: Optional[Callable[[], bool]] = None,
        stall_action: str = "off",
        alive_dir: Optional[str] = None,
        wall_clock: Callable[[], float] = time.time,
        stall_budget: Optional[Callable[[str, Optional[int]], float]] = None,
        alert: Optional[Callable[[str], None]] = None,
    ) -> None:
        """
        Args:
            defer_seconds: 부팅 때 ``deferred`` 작업을 붙잡아 둘 최대 초. 0 이하면 처음부터 연다.
            ready_probe: 큐 소비자가 준비됐는지 묻는 함수. 참이면 기한 전이라도 연다.
                없으면 기한만 본다.
            stall_action: 매달린 자식 처리(``log``/``kill``/``off``). 생성자 기본은 ``off`` —
                운영 기본값(``log``)은 :func:`main` 이 env 에서 고른다.
            alive_dir: 자식의 "살아 있음" 파일 폴더. 없으면 멈춤 감시를 하지 않는다.
            wall_clock: 파일 수정 시각과 견줄 벽시계.
            stall_budget: ``(worker_kind, 신고 간격) -> 예산 초``. 없으면 등록부를 읽는다.
            alert: 멈춤을 Sentry 로 올리는 함수. 없으면 :func:`report_stall_to_sentry`.
        """
        self.slots = [_Slot(job) for job in jobs]
        self._spawn = spawn or self._default_spawn
        self._clock = clock
        self._sleep = sleep
        self._log = log
        self._stop_grace = stop_grace
        self._reap = (os.name == "posix" and os.getpid() == 1) if reap_orphans is None else reap_orphans
        self.stopping = False
        self._defer_seconds = defer_seconds
        self._ready_probe = ready_probe
        self._boot_at: Optional[float] = None
        self._gate_open = False
        self._stall_action = stall_action if stall_action in STALL_ACTIONS else DEFAULT_STALL_ACTION
        self._alive_dir = alive_dir
        self._wall = wall_clock
        self._stall_budget = stall_budget or registry_stall_budget
        self._alert = alert or report_stall_to_sentry
        self._next_stall_check: Optional[float] = None

    @staticmethod
    def _default_spawn(argv: Sequence[str]) -> subprocess.Popen:
        # 자식은 표준 출력·오류를 그대로 물려받는다 — 로그가 지금처럼 Railway 로 바로 간다.
        return subprocess.Popen(list(argv), cwd=str(REPO_ROOT))

    def request_stop(self, *_args: Any) -> None:
        """신호 처리기. 다음 tick 에 정리를 시작한다."""
        self.stopping = True

    # --- 한 tick ---------------------------------------------------------------------------
    def step(self) -> None:
        """끝난 자식을 거두고, 때가 된 작업을 켠다."""
        now = self._clock()
        self._reap_orphans()
        gate_open = self._boot_gate_open(now)
        for slot in self.slots:
            if slot.proc is None:
                if now >= slot.next_start and (gate_open or not slot.job.deferred):
                    self._start(slot, now)
                continue
            rc = slot.proc.poll()
            if rc is None:
                continue
            if slot.phase == "pre":
                self._launch_main(slot, now)
                continue
            ran = now - slot.started_at
            slot.backoff = next_backoff(slot.backoff, ran)
            self._log(f"[supervisor] {slot.job.name} exited rc={rc} after {int(ran)}s "
                      f"- restarting in {slot.backoff}s")
            self._forget_alive_files(getattr(slot.proc, "pid", None))
            slot.proc, slot.phase, slot.next_start = None, "idle", now + slot.backoff
            slot.kill_deadline = None
        self._watch_stalls(now)

    def _boot_gate_open(self, now: float) -> bool:
        """부팅 문 — 미룬 작업을 켜도 되는가. 한 번 열리면 다시 닫지 않는다."""
        if self._gate_open:
            return True
        deferred = [s.job.name for s in self.slots if s.job.deferred]
        if not deferred or self._defer_seconds <= 0:
            self._gate_open = True
            return True
        if self._boot_at is None:
            self._boot_at = now
            self._log(f"[supervisor] deferring {', '.join(deferred)} until the queue consumer is ready "
                      f"(max {self._defer_seconds:g}s)")
        if self._probe_ready():
            reason = "queue consumer ready"
        elif now - self._boot_at >= self._defer_seconds:
            reason = "queue consumer not ready yet"
        else:
            return False
        self._gate_open = True
        self._log(f"[supervisor] {reason} after {now - self._boot_at:.1f}s - starting deferred jobs")
        return True

    def _probe_ready(self) -> bool:
        if self._ready_probe is None:
            return False
        try:
            return bool(self._ready_probe())
        except OSError:
            return False

    def _start(self, slot: _Slot, now: float) -> None:
        if slot.job.pre_argv:
            slot.proc, slot.phase = self._spawn(slot.job.pre_argv), "pre"
        else:
            self._launch_main(slot, now)

    def _launch_main(self, slot: _Slot, now: float) -> None:
        slot.proc, slot.phase, slot.started_at = self._spawn(slot.job.argv), "main", now
        slot.started_wall = self._wall()
        self._log(f"[supervisor] start {slot.job.name} pid={getattr(slot.proc, 'pid', '?')}")

    def _reap_orphans(self) -> None:
        """PID 1 일 때 떠돌이 자식을 거둔다. 우리 자식이면 종료 코드를 Popen 에 넘겨준다."""
        if not self._reap:
            return
        mine = {getattr(s.proc, "pid", None): s.proc for s in self.slots if s.proc is not None}
        while True:
            try:
                pid, status = os.waitpid(-1, os.WNOHANG)
            except ChildProcessError:
                return
            if pid == 0:
                return
            proc = mine.get(pid)
            if proc is not None and getattr(proc, "returncode", None) is None:
                proc.returncode = os.waitstatus_to_exitcode(status)

    # --- 수명 ------------------------------------------------------------------------------
    def run(self) -> int:
        """정지 신호까지 돌고, 정리한 뒤 0 을 돌려준다."""
        names = ", ".join(slot.job.name for slot in self.slots)
        self._log(f"[supervisor] managing {len(self.slots)} job(s): {names}")
        while not self.stopping:
            self.step()
            self._sleep(TICK_SECONDS)
        return self.shutdown()

    def shutdown(self) -> int:
        """모든 자식에 TERM → 기한까지 기다림 → 남은 자식 KILL."""
        live = [s for s in self.slots if s.proc is not None and s.proc.poll() is None]
        self._log(f"[supervisor] stopping: TERM -> {', '.join(s.job.name for s in live) or '(none)'}")
        for slot in live:
            try:
                slot.proc.terminate()
            except OSError:
                pass
        deadline = self._clock() + self._stop_grace
        while self._clock() < deadline and any(s.proc.poll() is None for s in live):
            self._reap_orphans()
            self._sleep(0.2)
        for slot in live:
            if slot.proc.poll() is None:
                self._log(f"[supervisor] {slot.job.name} did not stop in {self._stop_grace}s - KILL")
                try:
                    slot.proc.kill()
                except OSError:
                    pass
        self._log("[supervisor] stopped")
        return 0


def _float_env(env: Mapping[str, str], key: str, default: float) -> float:
    """숫자 env. 없거나 숫자가 아니면 기본값(잘못된 값으로 감독자가 죽으면 안 된다)."""
    try:
        return float(env.get(key) or default)
    except ValueError:
        return default


def prepare_ready_file(env: Any) -> str:
    """rq 준비 표식 파일 경로를 정해 자식 env 에 심고, 남아 있던 옛 표식을 지운다.

    env 에 이미 경로가 있으면 그것을 쓴다. 옛 표식을 지우지 않으면 같은 컨테이너의 재시작에서
    그것을 보고 rq 가 준비되기 전에 문을 연다.

    Args:
        env: 자식이 물려받을 env(``os.environ``). 경로를 여기에 심는다.

    Returns:
        표식 파일 경로.
    """
    path = env.get(RQ_READY_FILE_ENV) or os.path.join(
        tempfile.gettempdir(), f"foms-rq-ready-{os.getpid()}")
    env[RQ_READY_FILE_ENV] = path
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError as exc:
        print(f"[supervisor] could not clear stale ready file: {exc}", flush=True)
    return path


_REGISTRY_BUDGET: Any = None  # 처음 한 번만 import 한다 — 함수, 또는 실패하면 False


def registry_stall_budget(kind: str, declared_interval: Optional[int]) -> float:
    """worker_kind 의 신선도 예산(초) — ``foms.services.sidefx_worker.effective_heartbeat_budget``(DB 감시와 같은 정본).

    파일이 바닥(600초)보다 묵었을 때만 불리므로 평소엔 import 하지 않는다. import 자체가 안 되거나
    등록부에 없는 종류면 :data:`FALLBACK_STALL_BUDGET_SECONDS`. DB 는 열지 않는다(함수가 표만 읽는다).
    """
    global _REGISTRY_BUDGET
    if _REGISTRY_BUDGET is None:
        try:
            _ensure_repo_on_path()
            from foms.services.sidefx_worker import effective_heartbeat_budget

            _REGISTRY_BUDGET = effective_heartbeat_budget
        except Exception as exc:  # noqa: BLE001 - 등록부를 못 읽어도 감독자는 돈다
            print(f"[supervisor] stall budget registry unavailable: {type(exc).__name__} - using "
                  f"{FALLBACK_STALL_BUDGET_SECONDS:g}s", flush=True)
            _REGISTRY_BUDGET = False
    if _REGISTRY_BUDGET is False:
        return FALLBACK_STALL_BUDGET_SECONDS
    try:
        return float(_REGISTRY_BUDGET(kind, declared_interval))
    except Exception:  # noqa: BLE001 - 모르는 종류(KeyError) 등
        return FALLBACK_STALL_BUDGET_SECONDS


def release_interrupted_evals(python: str = sys.executable, run: Callable[..., Any] = subprocess.run) -> bool:
    """컨테이너가 켜질 때 한 번, 큐 소비자를 켜기 **전에** 끊긴 상담 AI 시험 줄을 '멈춤'으로 바꾼다.

    별도 프로세스로 돌려 감독자가 앱을 import 하지 않게 한다. 실패 · 시간 초과여도 워커는 떠야 하므로 로그 한 줄만 남기고 거짓을 낸다
    (로그에는 예외 종류만 — 접속 주소 · 비밀 없음). :func:`main` 에서만 부른다 — 감독자의 자식 재시작 길(``Supervisor.step``)에는 없다.

    Returns:
        스크립트가 0 으로 끝났으면 참.
    """
    try:
        done = run([python, RELEASE_EVALS_SCRIPT], cwd=str(REPO_ROOT), timeout=RELEASE_EVALS_TIMEOUT_SECONDS)
        return getattr(done, "returncode", 1) == 0
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"[supervisor] release_interrupted_evals skipped: {type(exc).__name__}", flush=True)
        return False


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI 진입점. ``--print-jobs`` 는 켤 작업 목록만 출력한다(확인용)."""
    parser = argparse.ArgumentParser(description="WORKER background job supervisor")
    parser.add_argument("--print-jobs", action="store_true", help="켤 작업 목록만 출력하고 끝낸다")
    args = parser.parse_args(argv)
    jobs = worker_jobs(os.environ)
    if args.print_jobs:
        for job in jobs:
            shown = list(job.argv[1:])
            for i, part in enumerate(shown[:-1]):
                if part == "--url":
                    shown[i + 1] = "<redacted>"  # REDIS_URL 에 비밀번호가 들어 있다
            print(f"{job.name}: {' '.join(shown)}")
        return 0
    grace = _float_env(os.environ, STOP_GRACE_ENV, DEFAULT_STOP_GRACE_SECONDS)
    defer = _float_env(os.environ, DEFER_LOOPS_ENV, DEFAULT_DEFER_LOOPS_SECONDS)
    # 자식은 Popen 기본값대로 이 프로세스의 env 를 물려받는다.
    os.environ.setdefault(TEMPLATE_WARM_SKIP_ENV, "1")
    ready_file = prepare_ready_file(os.environ)
    stall_action = stall_action_from_env(os.environ)
    alive_dir = prepare_alive_dir(os.environ) if stall_action != "off" else None
    release_interrupted_evals()  # 컨테이너 시작 때 한 번 — 큐 소비자가 아직 없어 끊긴 시험 줄만 남아 있다
    supervisor = Supervisor(jobs, stop_grace=grace, defer_seconds=defer,
                            ready_probe=lambda: os.path.exists(ready_file),
                            stall_action=stall_action, alive_dir=alive_dir)
    signal.signal(signal.SIGTERM, supervisor.request_stop)
    signal.signal(signal.SIGINT, supervisor.request_stop)
    return supervisor.run()


if __name__ == "__main__":
    sys.exit(main())
