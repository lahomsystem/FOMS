"""Nightly FOMS-cron runner — runs each cleanup step as its own process.

Railway builds the FOMS-cron service from the root ``Dockerfile``, and a Dockerfile
service's start command is exec'd **without a shell**. The old start command
``A && B && C`` therefore only ever ran ``A``: the two retention purges never started
(docs/specs/2026-09-29-nightly-cron-single-runner-spec.md). This runner needs no shell —
the start command is just ``python tools/cron/nightly.py``.

Steps are independent: a failing step does not stop the next one (they clean unrelated
tables, and each is batch-committed and advisory-locked, so the next night resumes).
Each step has a timeout because Railway skips the next scheduled run while a previous
one is still running — one hung step would otherwise stop every later night.

Exit 0 only when every step exited 0.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import time
from datetime import datetime, timezone
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Sequence

logger = logging.getLogger("nightly")

REPO_ROOT = Path(__file__).resolve().parents[2]
STEP_TIMEOUT_SECONDS = 20 * 60
TIMEOUT_EXIT_CODE = 124
LAUNCH_ERROR_EXIT_CODE = 127


@dataclass(frozen=True)
class NightlyStep:
    """One nightly cleanup: a repo-relative script and its CLI arguments."""

    name: str
    script: str
    args: tuple[str, ...]
    timeout: int = STEP_TIMEOUT_SECONDS


# ``--execute`` / ``--apply`` are part of the contract: without them each tool is a
# dry-run that "succeeds" every night while deleting nothing.
#
# 보류(2026-10-05 사용자 결정): 초안 표식 규칙 감시 ``tools/ops/check_draft_flag_invariant.py``
# (읽기만, 위반 시 exit 3)는 운영 숨은 초안 7건을 정리한 뒤에 ``cleanup_order_drafts`` 바로
# 다음 단계로 넣는다. 지금 넣으면 그 7건 때문에 매일 밤 실패로 울린다.
NIGHTLY_STEPS: tuple[NightlyStep, ...] = (
    NightlyStep("cleanup_order_drafts", "tools/cron/cleanup_order_drafts.py", ("--execute",)),
    NightlyStep(
        "purge_order_mutation_receipts",
        "tools/ops/purge_order_mutation_receipts.py",
        ("--retention-days", "7", "--batch-size", "1000", "--apply"),
    ),
    NightlyStep("purge_audit_logs", "tools/ops/purge_audit_logs.py", ("--apply",)),
    # AI 도면팀원 주간 노트 — 그 주 노트가 이미 있으면 아무것도 안 한다(설계서 2026-10-27-drawing-ai-teammate-spec A3).
    NightlyStep("drawing_agent_note", "tools/cron/drawing_agent_note.py", ("--apply",)),
    # AI 상담 [수정하기] 자세한 이유 사진 원본 90일 지우기(설계서 2026-10-27-cs-ai-agent 17.6.1 (b) · D94). 지울 줄이 없으면
    # 저장소를 열지 않는다. 저장소가 R2 가 아니면(이 서비스에 R2 env 없음) 줄을 '지움'으로 적지 않고 실패(exit 3)로 알린다.
    NightlyStep("purge_cs_edit_photos", "tools/cron/purge_cs_edit_photos.py", ("--apply",)),
    # 회사 지식 AI 제안 4주 '기간 끝남' 닫기 · 기준 판 바뀐 열린 제안 표시(설계서 2026-11-02-haud-master-brain 7.7 · D103 · D104).
    # 사람 제안은 닫지 않는다. 닫을 것이 없으면 아무것도 쓰지 않고 exit 0.
    NightlyStep("expire_brain_proposals", "tools/cron/expire_brain_proposals.py", ("--apply",)),
    # 회사 지식 밤 쓸기(설계서 2026-12-11-born-links 4절) — 만들 때 못 들어간 딸린 연결을 다시 넣고, 그래도 안 이어진 지식은 연결 카드로
    # 올린다(하루 10장 안 · 사장님이 보는 카드만). 아래 '저절로' 카드 넣기가 같은 밤 그 카드를 받도록 그 앞에 돈다. 넣을 것이 없으면
    # 아무것도 안 쓰고 exit 0 · 별도 스위치는 없다(올리는 길이 하루 상한으로 막는다).
    NightlyStep("brain_link_sweep", "scripts/maintenance/brain_link_sweep.py", ("--apply", "--i-have-owner-approval")),
    # 회사 지식 제안함 '저절로' 카드 넣기(12-08 사장님 결정, 설계서 2026-12-08-brain-inbox-ask-redesign 일 5). 가르기가 auto 로 가른
    # 열린 연결 더하기만 30장까지 넣는다(금액 · 수량 · 가격 규칙 · 사장님 결정 · 답 틀은 안 넣음). 운영은 승인 표시가 있어야 써서
    # --i-have-owner-approval 을 붙였다. 한국 02:00 에 돈다(이 cron 의 시각 — 03:00 이 필요하면 cron 을 따로 만들어야 한다).
    NightlyStep("brain_auto_lane", "scripts/maintenance/brain_auto_lane.py", ("--apply", "--i-have-owner-approval")),
    # 위의 주 1회 다시 확인(지난 7일 저절로 넣은 연결 5장 다시 묻기 · '아니요'가 많은 종류 끄기). 월요일(한국) 밤에만 돌고 다른 요일엔
    # 아무것도 안 하고 exit 0.
    NightlyStep(
        "brain_auto_lane_weekly",
        "scripts/maintenance/brain_auto_lane.py",
        ("--weekly", "--apply", "--only-weekday", "0", "--i-have-owner-approval"),
    ),
    # 회사 지식 물어보기 기록 1년 지우기(설계서 2026-11-02-haud-master-brain 10.3). 지울 것이 없으면 exit 0.
    NightlyStep("purge_brain_questions", "tools/cron/purge_brain_questions.py", ("--apply",)),
    # 회사 지식 빈 지식 목록 주 1회(10.3 — 설정 '빈 지식 묶기'가 꺼져 있으면(처음 값) 아무것도 안 하고 exit 0,
    # 이번 주 목록이 있으면 exit 0, 켜 놓고 부를 수 없으면 exit 3).
    NightlyStep("brain_chat_gaps", "tools/cron/brain_chat_gaps.py", ("--apply",)),
    # 회사 지식 의미 찾기 벡터 다시 넣기(사장님 D114 — 설정 '의미 찾기'가 꺼져 있으면(처음 값) · 열쇠 env · 돈 상한 · pgvector
    # 표가 없으면 아무것도 안 하고 exit 0, 켜 놓고 부르다 실패하면 exit 3).
    NightlyStep("brain_embed", "tools/cron/brain_embed.py", ("--apply",)),
    # 접목판 ERP 할 일 제안 기간 끝남 닫기 · 되맞추기(설계서 2026-11-14-foms-graft 3.4). 제안이 없으면 아무것도 안 쓰고 exit 0.
    NightlyStep("erp_actions_expire", "tools/cron/erp_actions_expire.py", ("--apply",)),
    # 접목판 운영 AI · 일정 AI 규칙 훑기(3.10 — 제안만, 알림톡은 보내지 않는다). 이 서비스에 FOMS_GRAFT_PUSH_ENABLED 가 켜져 있으면
    # 새 제안마다 받는 사람(담당 → 관리자 → 팀)에게 폰 알림이 간다(한국 02:00 무렵). FOMS_GRAFT_PROPOSERS_ENABLED 가 꺼져 있으면
    # (처음 값) 아무것도 안 하고 exit 0. 기간 끝남 닫기 뒤에 돈다 — 훑기 제안의 7일은 7일째 0시(한국)에 끝나 그 밤 닫기가 닫고 이 단계가
    # 같은 밤 다시 만든다.
    NightlyStep("ai_staff_sweep", "tools/cron/ai_staff_sweep.py", ("--apply",)),
    # 설치 시공비 거리 재기(설계서 2026-12-09-installer-pay 5.2.5). 시공일이 지난달 · 이번 달 · 다음 달인 주문의 주소 가운데 거리 기억이
    # 없거나 RETRY · REFRESH 인 것만 카카오로 잰다(밤 한 번에 150곳 · 15분 상한). 시공비 설정에 본사 좌표가 없으면 아무것도 안 하고 exit 0.
    NightlyStep("installer_pay_distances", "tools/cron/installer_pay_distances.py", ("--apply",)),
    # 짧은 낱말 검색용 칸 나눠 채우기(설계서 2026-12-19-short-term-search (나)). predeploy 가 다 못 채운 줄만 채운다.
    # 자동 진행 · 자동 완료는 자료를 고치는 마지막 두 단계여야 해서 그 앞에 둔다. 칸이 없거나 남은 줄이 없으면 아무것도 안 하고 exit 0.
    NightlyStep("backfill_erp_search_text", "tools/ops/backfill_erp_search_text.py", ("--apply",)),
    # 공장이 ERP 를 안 쓰는 동안 새벽 2시에 시공일이 오늘(지난 날짜 포함)인 생산 주문을 시공 대기로(설계서 2026-12-09-construction-team-
    # flow-without-production). 스위치 env FOMS_AUTO_ADVANCE_PRODUCTION 이 없으면 세기만 하고 exit 0. 자동 완료보다 먼저 돈다.
    NightlyStep("auto_advance_production", "tools/cron/auto_advance_production.py", ("--apply",)),
    # 시공일이 여유 날짜(env FOMS_AUTO_COMPLETE_GRACE_DAYS, 처음 값 7) 넘게 지난 미완료 ERP 주문 완료(설계서 2026-11-23-daily-backlog-
    # auto-complete · 2026-12-09 여유). 대상이 200건을 넘거나 FOMS_AUTO_COMPLETE_ACTOR_ID 가 없으면 아무것도 안 바꾸고 exit 3. AS 주문은 stage 만.
    NightlyStep("auto_complete_past_construction", "tools/cron/auto_complete_past_construction.py", ("--apply",)),
    # 옛 화면과 새 화면 견주기(설계서 2026-12-25-night-compare). 읽기만 하고, 자료를 고치는 단계가 모두 끝난 뒤에 돌아야 견주는
    # 사이에 자료가 덜 바뀐다. 환경값 FOMS_NIGHT_COMPARE 에 구역 이름이 없으면 아무것도 안 하고 exit 0. 다른 것이 있어도 exit 0.
    # 구역이 늘면 한 시간 안팎이 걸린다. 마지막 단계라 오래 돌아도 다른 단계를 막지 않는다.
    NightlyStep("compare_areas", "tools/cron/compare_areas.py", (), timeout=2 * 60 * 60),
)

Runner = Callable[..., subprocess.CompletedProcess]


def run_step(step: NightlyStep, runner: Runner = subprocess.run) -> int:
    """Run one step in a child process (inheriting stdout/stderr) and return its exit code."""
    command = [sys.executable, str(REPO_ROOT / step.script), *step.args]
    try:
        completed = runner(command, cwd=REPO_ROOT, timeout=step.timeout, check=False)
    except subprocess.TimeoutExpired:
        logger.error("[nightly] step=%s timed out after %ds", step.name, step.timeout)
        return TIMEOUT_EXIT_CODE
    except OSError:
        logger.exception("[nightly] step=%s could not start", step.name)
        return LAUNCH_ERROR_EXIT_CODE
    return completed.returncode


WORKER_KIND = "NIGHTLY_CRON"
SCHEMA_WAIT_STEP = "schema_wait"
SCHEMA_WAIT_TIMEOUT_SECONDS = 600
SENTRY_FLUSH_SECONDS = 5


def _sys_path_ready() -> None:
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))


def write_heartbeat(
    phase: str,
    failed_steps: Sequence[str],
    step_count: int,
    duration_seconds: int | None,
    started_at: str | None = None,
) -> None:
    """밤 작업 하트비트를 쓴다. 실패는 호출한 쪽이 잡는다(단계는 계속 돈다).

    ``started_at``(ISO UTC)은 running 때 싣고 done 때도 그대로 유지한다 — 신선도를 끝낸 시각이 아니라
    시작한 시각으로 재야, 전날 오래 걸린 작업이 오늘 안 돈 것을 가리지 않는다.
    """
    _sys_path_ready()
    from db import engine
    from foms.services.sidefx_worker import upsert_heartbeat

    upsert_heartbeat(
        engine,
        WORKER_KIND,
        metadata={
            "phase": phase,
            "failed_steps": list(failed_steps),
            "step_count": step_count,
            "duration_seconds": duration_seconds,
            "started_at": started_at,
        },
    )


def check_schema(runner: Runner = subprocess.run) -> bool:
    """wait_for_schema 를 자식 프로세스로 돌려 최신이면 True."""
    command = [
        sys.executable,
        str(REPO_ROOT / "tools/ops/wait_for_schema.py"),
        "--timeout",
        str(SCHEMA_WAIT_TIMEOUT_SECONDS),
    ]
    try:
        completed = runner(command, cwd=REPO_ROOT, timeout=SCHEMA_WAIT_TIMEOUT_SECONDS + 60, check=False)
    except (subprocess.TimeoutExpired, OSError):
        logger.exception("[nightly] schema check could not finish")
        return False
    return completed.returncode == 0


def report_sentry(message: str) -> None:
    """Sentry 에 메시지 한 건. 보고 배선이 본 작업을 막으면 안 된다."""
    try:
        _sys_path_ready()
        from foms.services.loop_heartbeat import capture_exception

        capture_exception(message)
    except Exception:  # noqa: BLE001
        logger.warning("[nightly] sentry report failed", exc_info=True)


def flush_sentry() -> None:
    try:
        import sentry_sdk

        sentry_sdk.flush(timeout=SENTRY_FLUSH_SECONDS)
    except Exception:  # noqa: BLE001
        logger.warning("[nightly] sentry flush failed", exc_info=True)


def _safe_heartbeat(
    phase: str,
    failed: Sequence[str],
    step_count: int,
    duration: int | None,
    started_at: str | None = None,
) -> None:
    try:
        write_heartbeat(phase, failed, step_count, duration, started_at=started_at)
    except Exception:  # noqa: BLE001 - 하트비트가 밤 작업을 막으면 안 된다
        logger.warning("[nightly] heartbeat write failed phase=%s", phase, exc_info=True)
        report_sentry(f"nightly heartbeat write failed phase={phase}")


def main(steps: Sequence[NightlyStep] = NIGHTLY_STEPS, runner: Runner = subprocess.run) -> int:
    """Run every step in order; one summary line per step, exit 1 if any step failed."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    _sys_path_ready()
    try:
        from foms.services.loop_heartbeat import init_sentry_once

        init_sentry_once()
    except Exception:  # noqa: BLE001
        logger.warning("[nightly] sentry init failed", exc_info=True)
    overall_started = time.monotonic()
    started_at = datetime.now(timezone.utc).isoformat()
    _safe_heartbeat("running", [], len(steps), None, started_at)

    failed: list[str] = []
    codes: dict[str, int] = {}
    if not check_schema():
        failed.append(SCHEMA_WAIT_STEP)
        logger.error("[nightly] schema not ready — no step was run")
        _safe_heartbeat("done", failed, len(steps), int(time.monotonic() - overall_started), started_at)
        report_sentry("nightly failed: schema_wait")
        flush_sentry()
        return 1

    for step in steps:
        started = time.monotonic()
        code = run_step(step, runner)
        logger.info(
            "[nightly] step=%s rc=%d elapsed=%.1fs", step.name, code, time.monotonic() - started
        )
        if code != 0:
            failed.append(f"{step.name}")
            codes[step.name] = code
    logger.info("[nightly] done steps=%d failed=%s", len(steps), ",".join(failed) or "none")
    _safe_heartbeat("done", failed, len(steps), int(time.monotonic() - overall_started), started_at)
    if failed:
        detail = ", ".join(f"{name}(rc={codes[name]})" for name in failed)
        report_sentry(f"nightly failed steps: {detail}")
    flush_sentry()
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
