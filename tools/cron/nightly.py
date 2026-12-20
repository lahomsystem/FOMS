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
    # 자동 진행 · 자동 완료가 늘 끝 두 단계여야 해서 그 앞에 둔다. 칸이 없거나 남은 줄이 없으면 아무것도 안 하고 exit 0.
    NightlyStep("backfill_erp_search_text", "tools/ops/backfill_erp_search_text.py", ("--apply",)),
    # 공장이 ERP 를 안 쓰는 동안 새벽 2시에 시공일이 오늘(지난 날짜 포함)인 생산 주문을 시공 대기로(설계서 2026-12-09-construction-team-
    # flow-without-production). 스위치 env FOMS_AUTO_ADVANCE_PRODUCTION 이 없으면 세기만 하고 exit 0. 자동 완료보다 먼저 돈다.
    NightlyStep("auto_advance_production", "tools/cron/auto_advance_production.py", ("--apply",)),
    # 시공일이 여유 날짜(env FOMS_AUTO_COMPLETE_GRACE_DAYS, 처음 값 7) 넘게 지난 미완료 ERP 주문 완료(설계서 2026-11-23-daily-backlog-
    # auto-complete · 2026-12-09 여유). 대상이 200건을 넘거나 FOMS_AUTO_COMPLETE_ACTOR_ID 가 없으면 아무것도 안 바꾸고 exit 3. AS 주문은 stage 만.
    NightlyStep("auto_complete_past_construction", "tools/cron/auto_complete_past_construction.py", ("--apply",)),
)

Runner = Callable[..., subprocess.CompletedProcess]


def run_step(step: NightlyStep, runner: Runner = subprocess.run) -> int:
    """Run one step in a child process (inheriting stdout/stderr) and return its exit code."""
    command = [sys.executable, str(REPO_ROOT / step.script), *step.args]
    try:
        completed = runner(command, cwd=REPO_ROOT, timeout=STEP_TIMEOUT_SECONDS, check=False)
    except subprocess.TimeoutExpired:
        logger.error("[nightly] step=%s timed out after %ds", step.name, STEP_TIMEOUT_SECONDS)
        return TIMEOUT_EXIT_CODE
    except OSError:
        logger.exception("[nightly] step=%s could not start", step.name)
        return LAUNCH_ERROR_EXIT_CODE
    return completed.returncode


def main(steps: Sequence[NightlyStep] = NIGHTLY_STEPS, runner: Runner = subprocess.run) -> int:
    """Run every step in order; one summary line per step, exit 1 if any step failed."""
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    failed: list[str] = []
    for step in steps:
        started = time.monotonic()
        code = run_step(step, runner)
        logger.info(
            "[nightly] step=%s rc=%d elapsed=%.1fs", step.name, code, time.monotonic() - started
        )
        if code != 0:
            failed.append(step.name)
    logger.info("[nightly] done steps=%d failed=%s", len(steps), ",".join(failed) or "none")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
