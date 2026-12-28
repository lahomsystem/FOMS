"""새 코드를 한 곳씩 일부러 틀리게 바꾸고, 쌍둥이 견주기와 저장소 시험이 잡는지 본다(GitHub 에서만 돌린다)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

T = "foms/services/jobs/tasks.py"
S = "foms/services/jobs/job_steps.py"
MUTATIONS = [
    ("오류를 다시 올리지 않음", S, 'logger.error(f"{head}: {e}", exc_info=True)\n        raise\n',
     'logger.error(f"{head}: {e}", exc_info=True)\n'),
    ("오류 로그의 원인 빼기", S, 'f"{head}: {e}", exc_info=True', 'f"{head}: {e}", exc_info=False'),
    ("오류 로그 글", S, 'f"{head}: {e}"', 'f"{head} {e}"'),
    ("오류 로그 높이", S, 'logger.error(f"{head}', 'logger.warning(f"{head}'),
    ("로거 이름", S, 'getLogger("foms.services.jobs.tasks")', 'getLogger("foms.services.jobs.job_steps")'),
    ("되돌리기 뒤집기", S, "        if rollback:\n", "        if not rollback:\n"),
    ("세션 close 빼기", S, "        db.close()\n", "        pass\n"),
    ("세션 remove 빼기", S, "        sessions.remove()\n", "        pass\n"),
    ("close · remove 차례", S, "        db.close()\n        sessions.remove()\n",
     "        sessions.remove()\n        db.close()\n"),
    ("다시 읽기 rollback 끔", T, "with _job_session(db_session, rollback=True) as db:\n            baseline = _naver_notification_baseline(db)\n            result",
     "with _job_session(db_session) as db:\n            baseline = _naver_notification_baseline(db)\n            result"),
    ("기준선 실패 때 0", S, "        return None\n\n\ndef enqueue_one", "        return 0\n\n\ndef enqueue_one"),
    ("기준선 빈 표 1", S, ".scalar() or 0)", ".scalar() or 1)"),
    ("기준선 실패 로그 글", S, "이번 실행은 push 를 건너뛴다", "이번 실행은 push 를 넘긴다"),
    ("푸시 넘어짐을 skipped", S, 'return "failed"', 'return "skipped"'),
    ("푸시 판정 뒤집기", S, 'if result.get("enqueued"):', 'if not result.get("enqueued"):'),
    ("푸시 미발송 로그 높이", S, 'logger.warning("[RQ] 네이버 알림 push 미발송', 'logger.info("[RQ] 네이버 알림 push 미발송'),
    ("푸시에 세션 안 넘김", S, "enqueue(notification_id, db=db)", "enqueue(notification_id)"),
    ("대상 목록을 그대로", S, '"product_order_ids": list(product_order_ids)', '"product_order_ids": product_order_ids'),
    ("빈 대상 목록 버림", S, "if product_order_ids is not None else {}", "if product_order_ids else {}"),
    ("반품 거부를 접수로", S, "return fulfillment.reject_return(", "return fulfillment.request_return("),
    ("승인 두 갈래 바꿈", S, "return fulfillment.approve_cancel(db", "return fulfillment.approve_return(db"),
    ("approve 그대로 넘김", S, "approve=bool(approve)", "approve=approve"),
    ("모르는 조작의 오류 글", S, "알 수 없는 작업입니다", "모르는 작업입니다"),
    ("실패 적기 앞 rollback 빼기", S, '    db.rollback()\n    try:\n        fulfillment.record', '    try:\n        fulfillment.record'),
    ("실패 적기 commit 빼기", S, 'reason=f"작업이 실패했습니다: {exc}")\n        db.commit()\n',
     'reason=f"작업이 실패했습니다: {exc}")\n'),
    ("실패 사유 글", S, "작업이 실패했습니다: ", "작업 실패: "),
    ("기록 실패 뒤 rollback 빼기", S, "        db.rollback()\n        logger.warning", "        logger.warning"),
    ("거절 때 commit 빼기", T, "                db.commit()\n                # 부분 성공분은", "                # 부분 성공분은"),
    ("거절 때 다시 읽기 빼기", T, "                _enqueue_refresh_after(action, link_id, actor_user_id)\n                raise\n",
     "                raise\n"),
    ("다시 읽는 조작에서 cancel 빼기", T, '"dispatch", "cancel", "return"', '"dispatch", "return"'),
    ("조작에 reason 안 넘김", T, "reason=reason, detail=detail", "reason=None, detail=detail"),
    ("푸시 후보 수 안 셈", T, '        summary["candidates"] += 1\n', ""),
    ("채널톡 로그 머리", T, "process_channeltalk_inbound error for log", "process_channeltalk_inbound error log"),
    ("좌표 작업도 rollback", T, "with _job_session(db_session) as db:\n            order", "with _job_session(db_session, rollback=True) as db:\n            order"),
    ("푸시 작업 번호 그대로", T, "send_push_for_notification(int(notification_id)", "send_push_for_notification(notification_id"),
]


def run(args: list[str], **env: str) -> tuple[int, str]:
    done = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:cacheprovider", *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          env={**os.environ, **env})
    out = done.stdout + done.stderr
    failed = [line for line in out.splitlines() if line.startswith("FAILED ")]
    return done.returncode, failed[0][7:150] if failed else out.strip().splitlines()[-1][:150]


def main() -> None:
    twin = ["tests/areas/frame/test_zz_w2_twin.py"]
    repo = ["-n", "4", *[name for name in (
        "tests/areas/frame/test_worker_job_names.py", "tests/areas/naver/test_worker_tasks.py",
        "tests/areas/naver/test_twin_j4b.py", "tests/areas/naver/test_twin_frame.py",
        "tests/domains/test_brain_change_request.py", "tests/domains/test_part_thumb_worker.py",
        "tests/domains/test_mid_thumb.py", "tests/domains/test_list_thumb_route.py",
        "tests/domains/test_geocode_sweep.py", "tests/domains/test_push_sender.py",
        "tests/domains/test_jobs_queue_failopen.py", "tests/domains/test_rq_failed_jobs.py",
        "tests/services/integrations/test_naver_fulfillment.py",
        "tests/services/integrations/test_naver_push_enqueue.py",
        "tests/services/integrations/test_naver_refresh_after_action.py",
        "tests/services/integrations/test_naver_refresh_household.py",
        "tests/services/integrations/test_naver_settle_sync.py",
        "tests/services/integrations/test_naver_sync_wiring.py",
        "tests/services/integrations/test_naver_cancel.py") if Path(name).exists()]]
    print("BASE twin", run(twin, W2_ROUNDS="80"), flush=True)
    print("BASE repo", run(repo), flush=True)
    low, high = map(int, os.environ.get("W2_MUT", "1:999").split(":"))
    for index, (label, name, old, new) in enumerate(MUTATIONS, 1):
        if not low <= index <= high:
            continue
        path = Path(name)
        original = path.read_text(encoding="utf-8")
        if original.count(old) != 1:
            print(f"MUT {index} {label} BADPATTERN {original.count(old)}", flush=True)
            continue
        path.write_text(original.replace(old, new), encoding="utf-8")
        try:
            by_twin = run(twin, W2_ROUNDS="80")
            by_repo = run(repo)
        finally:
            path.write_text(original, encoding="utf-8")
        print(f"MUT {index} {label} | twin={'CAUGHT ' + by_twin[1] if by_twin[0] else 'MISS'} "
              f"| repo={'CAUGHT ' + by_repo[1] if by_repo[0] else 'MISS'}", flush=True)


main()
