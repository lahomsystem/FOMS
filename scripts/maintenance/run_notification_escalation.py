"""미확인 긴급 알림 에스컬레이션 스윕 실행 (알림 Phase 3C).

긴급(is_urgent) 알림이 일정 시간 내 확인(ack)되지 않으면 팀 매니저 → ADMIN 순으로
단계적 에스컬레이션한다. 코어 로직은 ``foms.services.notifications.escalation`` 참조.

주기 실행 배선(설계 결정): FOMS 는 in-process 주기 스케줄러가 없고, 새 인프라 의존성
(rq-scheduler 등) 추가는 금지다. 따라서 이 스윕은 **외부 스케줄러가 주기 호출하는 CLI**
로 제공한다. 배지/hot path 에 절대 넣지 않는다. 권장 간격은 60초 이상이며, 여러 replica
가 동시에 돌아도 idempotent(중복 알림/이벤트 없음)라 안전하다.

사용 예 (PowerShell 5.x)::

    python scripts/maintenance/run_notification_escalation.py
    python scripts/maintenance/run_notification_escalation.py --json
    python scripts/maintenance/run_notification_escalation.py --dry-run
"""
import argparse
import json
import logging
import os
import sys
import time
import traceback
from datetime import datetime

from sqlalchemy.exc import IntegrityError

sys.path.append(
    os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
)

from app import app  # noqa: E402
from db import engine, get_db  # noqa: E402
from foms.services.loop_heartbeat import (  # noqa: E402
    capture_exception,
    emit_heartbeat,
    init_sentry_once,
    safe_metadata,
)
from foms.services.notifications.escalation import (  # noqa: E402
    escalate_overdue_urgent,
    finalize_escalation_delivery,
)
from foms.api.notifications import invalidate_badge_cache_for_user_ids  # noqa: E402
from foms.api.partner.channel_push import catch_up_measure_pushes  # noqa: E402
from foms.services.notifications import draft_send_reminder  # noqa: E402
from foms.services.notifications import drawing_deadline_alert  # noqa: E402
from foms.services.notifications import drawing_handoff_due  # noqa: E402
from foms.services.notifications import regional_missing_alert  # noqa: E402
from foms.services.order_hold import morning as order_hold_morning  # noqa: E402
from foms.services.partners import statement_reminder  # noqa: E402
from foms.services.production import floor_alarm_timed  # noqa: E402
from foms.services.notifications.push_sender import enqueue_push_for_notification  # noqa: E402
from foms.services.notifications.realtime_notifications import (  # noqa: E402
    emit_erp_notification_to_users,
)
from foms.services.sidefx_worker import (  # noqa: E402
    WORKER_KIND_NOTIFICATION_ESCALATION,
)

_LOGGER = logging.getLogger("notification_escalation")

#: 이 루프의 heartbeat PK 값. 정본은 sidefx_worker 의 WORKER_KIND_SPECS 등록부다.
HEARTBEAT_WORKER_KIND = WORKER_KIND_NOTIFICATION_ESCALATION

#: 못 보낸 협력사 영발을 언제 다시 해 볼지(catch_up_measure_pushes). 이 프로세스가 사는 동안만 기억한다 — 다시 뜨면 바로 한 번 해 본다.
_MEASURE_PUSH_WAITS: dict[int, tuple[int, datetime]] = {}


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Escalate overdue urgent notifications.")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="스윕을 실행하되 커밋하지 않고 롤백(집계만 확인).",
    )
    parser.add_argument("--json", action="store_true", help="기계 판독용 JSON 요약 출력.")
    parser.add_argument(
        "--loop",
        action="store_true",
        help="장기 실행 루프 모드: 앱을 1회만 부팅하고 interval 간격으로 스윕을 반복. "
        "Railway worker 컨테이너 백그라운드 배선용 (start.sh 참조).",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="--loop 모드 스윕 간격(초, 기본 60, 최소 15).",
    )
    return parser.parse_args()


def _sweep_once(dry_run: bool) -> dict:
    """단일 스윕 실행 후 결과 dict 반환 (호출측이 app_context 보유).

    commit 이후에만 finalize(badge/realtime/push). dry-run 은 롤백만 하고 배달 생략.
    """
    db = get_db()
    try:
        result = escalate_overdue_urgent(db)
        if dry_run:
            db.rollback()
            result["delivery"] = {"pushed": 0, "realtime_sent": 0, "recipients": 0}
            result["regional_missing_alert"] = regional_missing_alert.preview_regional_missing_alerts(db)
            return result
        db.commit()
        result["delivery"] = finalize_escalation_delivery(
            db,
            created_notification_ids=result.get("created_notification_ids"),
            recipient_user_ids=result.get("recipient_user_ids"),
        )
        result["draft_reminder"] = _draft_reminder_once(db)
        result["draft_idle_reminder"] = _idle_draft_reminder_once(db)
        result["partner_statement_reminder"] = _partner_statement_reminder_once(db)
        result["drawing_deadline_alert"] = _drawing_deadline_alert_once(db)
        result["drawing_handoff_due"] = _drawing_handoff_due_once(db)
        result["order_hold_check"] = _order_hold_check_once(db)
        result["floor_alarm_due"] = _floor_alarm_due_once(db)
        result["regional_missing_alert"] = _regional_missing_alert_once(db)
        result["partner_measure_catch_up"] = _partner_measure_catch_up_once(db)
        return result
    except Exception:
        db.rollback()
        raise


def _deliver_draft_reminders(
    db, notification_ids, recipient_user_ids,
    notification_type=draft_send_reminder.NOTIFICATION_TYPE,
    title=draft_send_reminder.TITLE,
    label="draft-reminder",
) -> int:
    """커밋된 미등록 알림의 배지 무효화 + 실시간 + 웹푸시 enqueue. 푸시 enqueue 수를 준다(실패는 알림마다 ``label`` 로 기록)."""
    recipients = sorted({int(x) for x in (recipient_user_ids or [])})
    if recipients:
        invalidate_badge_cache_for_user_ids(recipients)
        emit_erp_notification_to_users(
            recipients,
            {
                "title": title,
                "message": "",
                "notification_type": notification_type,
                "kind": "erp_notification",
            },
        )
    pushed = 0
    for nid in notification_ids or []:
        try:
            if enqueue_push_for_notification(int(nid), db=db).get("enqueued"):
                pushed += 1
        except Exception:
            _LOGGER.exception("[%s] push enqueue failed notification_id=%s", label, nid)
    return pushed


def _draft_reminder_once(db) -> dict:
    """발송 후 미등록 마법사 초안 알림(같은 1분 루프에 얹는다 — 새 루프·새 인프라 없이).

    실패해도 에스컬레이션 결과는 이미 커밋됐으므로 기록만 하고 넘어간다.
    """
    try:
        reminder = draft_send_reminder.remind_unregistered_sent_drafts(db)
        db.commit()
    except Exception:
        db.rollback()
        _LOGGER.exception("[draft-reminder] sweep failed")
        return {"error": "sweep_failed"}
    pushed = _deliver_draft_reminders(
        db, reminder["created_notification_ids"], reminder["recipient_user_ids"]
    )
    return {
        "checked": reminder["checked"],
        "owner_reminded": reminder["owner_reminded"],
        "admin_reminded": reminder["admin_reminded"],
        "pushed": pushed,
    }


def _idle_draft_reminder_once(db) -> dict:
    """안 보낸 초안(고객명·연락처까지 적고 떠난 것) 작성자 알림 — 같은 루프, 실패는 기록만.

    설계서: docs/plans/2026-10-26-wizard-unsent-draft-reminder-spec.md.
    """
    try:
        reminder = draft_send_reminder.remind_idle_unsent_drafts(db)
        db.commit()
    except Exception:
        db.rollback()
        _LOGGER.exception("[draft-idle-reminder] sweep failed")
        return {"error": "sweep_failed"}
    pushed = _deliver_draft_reminders(
        db,
        reminder["created_notification_ids"],
        reminder["recipient_user_ids"],
        notification_type=draft_send_reminder.IDLE_NOTIFICATION_TYPE,
    )
    return {
        "checked": reminder["checked"],
        "owner_reminded": reminder["owner_reminded"],
        "pushed": pushed,
    }


def _partner_statement_reminder_once(db) -> dict:
    """협력사 명세서 발행 대기 CS 알림(출고 전날 9시 · 주문마다 한 번) — 같은 루프, 실패는 기록만(설계서 2026-11-03 0.1-13)."""
    try:
        reminder = statement_reminder.remind_unissued_partner_statements(db)
        db.commit()
    except Exception:
        db.rollback()
        _LOGGER.exception("[partner-statement-reminder] sweep failed")
        return {"error": "sweep_failed"}
    pushed = _deliver_draft_reminders(
        db, reminder["created_notification_ids"], reminder["recipient_user_ids"],
        notification_type=statement_reminder.NOTIFICATION_TYPE, title=statement_reminder.TITLE,
    )
    return {"checked": reminder["checked"], "reminded": reminder["reminded"], "pushed": pushed}


def _partner_measure_catch_up_once(db) -> dict:
    """협력사 주문의 빠진 영발 챙겨 보내기(도면 단계로 들어온 지 10분 뒤) — 같은 루프의 맨 끝, 실패는 기록만.

    설계서 docs/specs/2026-12-29-partner-measure-push-catch-up_SPEC.md. 운영에서만 보낸다(급히 끌 때
    ``FOMS_PARTNER_MEASURE_CATCH_UP=0``). 채널톡 답을 기다릴 수 있어(한 번에 10초까지) 알림을 다 보낸 뒤에 한다.
    """
    try:
        return catch_up_measure_pushes(db, _MEASURE_PUSH_WAITS)
    except Exception:
        db.rollback()
        _LOGGER.exception("[partner-measure-catch-up] sweep failed")
        return {"error": "sweep_failed"}


def _drawing_handoff_due_once(db) -> dict:
    """시공일이 오늘~모레인데 아직 고객컨펌 단계인 주문 도면팀 알림(9시 이후 · 주문마다 하루 한 번) — 같은 루프, 실패는 기록만."""
    try:
        reminder = drawing_handoff_due.remind_confirm_orders_near_construction(db)
        db.commit()
    except Exception:
        db.rollback()
        _LOGGER.exception("[drawing-handoff-due] sweep failed")
        return {"error": "sweep_failed"}
    pushed = _deliver_draft_reminders(
        db, reminder["created_notification_ids"], reminder["recipient_user_ids"],
        notification_type=drawing_handoff_due.NOTIFICATION_TYPE, title=drawing_handoff_due.TITLE,
        label="drawing-handoff-due",
    )
    return {"checked": reminder["checked"], "reminded": reminder["reminded"], "pushed": pushed}


def _order_hold_check_once(db) -> dict:
    """보류한 주문을 다시 확인할 날 확인 담당 알림(9시 이후 · 주문마다 하루 한 번) — 같은 루프, 실패는 기록만."""
    try:
        reminder = order_hold_morning.remind_holds_to_check(db)
        db.commit()
    except Exception:
        db.rollback()
        _LOGGER.exception("[order-hold-check] sweep failed")
        return {"error": "sweep_failed"}
    pushed = _deliver_draft_reminders(
        db, reminder["created_notification_ids"], reminder["recipient_user_ids"],
        notification_type=order_hold_morning.NOTIFICATION_TYPE, title=order_hold_morning.TITLE,
        label="order-hold-check",
    )
    return {"checked": reminder["checked"], "reminded": reminder["reminded"], "pushed": pushed}


def _drawing_deadline_alert_once(db) -> dict:
    """도면 마감 알림(일하는 날 아침 하루 한 번, 사람마다 한 줄) — 같은 루프, 실패는 그 단계만 되돌리고 기록.

    설계서 docs/specs/2026-11-22-production-drawing-arrival-upgrade_SPEC.md §9. 스위치
    ``FOMS_DRAWING_DEADLINE_ALERT_ENABLED`` 가 꺼져 있으면(기본) 쿼리 0 · 안 보냄.
    """
    try:
        alert = drawing_deadline_alert.run_drawing_deadline_alerts(db)
        db.commit()
        drawing_deadline_alert.remember_committed(alert)
    except IntegrityError:
        # 기록 줄이 아직 없을 때 WORKER 둘이 같은 바퀴에 처음 만들면 늦은 쪽이 여기 온다 — 그쪽 알림은 함께 되돌아간다.
        db.rollback()
        _LOGGER.warning("[drawing-deadline-alert] state row created by another worker; next pass retries")
        return {"error": "state_race"}
    except Exception:
        db.rollback()
        _LOGGER.exception("[drawing-deadline-alert] sweep failed")
        return {"error": "sweep_failed"}
    pushed = _deliver_draft_reminders(
        db, alert["created_notification_ids"], alert["recipient_user_ids"],
        notification_type=drawing_deadline_alert.NOTIFICATION_TYPE, title=alert["title"],
        label="drawing-deadline-alert",
    )
    return {"slot": alert["slot"], "checked": alert["checked"], "due": alert["due"], "sent": alert["sent"],
            "notifications": alert["notifications"], "skipped": alert["skipped"],
            "missed_slot": alert["missed_slot"], "pushed": pushed}


def _floor_alarm_due_once(db) -> dict:
    """생산 현장 알람 #21 "오늘 나가는 주문이 아직 안 끝났어요"(한국 시각 9시 · 13시 칸마다 한 번, 공장 반장 띠) — 같은 루프, 실패는
    그 단계만 되돌리고 기록.

    설계서 docs/specs/2026-11-28-production-floor-alarm_SPEC.md §4-6. 스위치 ``FOMS_PRODUCTION_FLOOR_ALARM`` 이 꺼져 있으면(기본)
    쿼리 0 · 안 보냄. 이 루프(``FOMS_ESCALATION_LOOP_ENABLED=1``)가 켜진 WORKER 에서만 울린다.
    """
    try:
        due = floor_alarm_timed.run(db)
        db.commit()
    except Exception:
        db.rollback()
        _LOGGER.exception("[floor-alarm-due] sweep failed")
        return {"error": "sweep_failed"}
    floor_alarm_timed.deliver(db, due)  # 커밋 뒤 — 종 숫자 · 실시간(띠라 폰 알림 없음, 실패는 안에서 기록만)
    return {"slot": due["slot"], "orders": due["orders"], "notifications": due["notifications"]}


def _regional_missing_alert_once(db) -> dict:
    """지방 주문 누락 알림을 커밋한 다음 배지와 화면 쪽지를 전달한다."""
    try:
        summary, deliveries = regional_missing_alert.sweep_regional_missing_alerts(db)
        db.commit()
    except Exception:
        db.rollback()
        _LOGGER.exception("[regional-missing-alert] sweep failed")
        return {"error": "sweep_failed"}
    if deliveries:
        invalidate_badge_cache_for_user_ids([delivery.user_id for delivery in deliveries])
    for delivery in deliveries:
        try:
            emit_erp_notification_to_users([delivery.user_id], delivery.socket_payload())
        except Exception:
            _LOGGER.exception("[regional-missing-alert] realtime failed notification_id=%s", delivery.notification_id)
    return summary


def _print_result(result: dict, as_json: bool) -> None:
    """스윕 결과를 사람/기계 판독 형식으로 출력."""
    if as_json:
        print(json.dumps(result, ensure_ascii=False), flush=True)
        return
    ts = datetime.now().strftime("%H:%M:%S")
    print(
        f"[{ts}] escalation sweep: checked={result['checked']} "
        f"escalated={result['escalated']} operator_escalated={result['operator_escalated']} "
        f"dry_run={result['dry_run']}",
        flush=True,
    )


def _heartbeat_metadata(result, interval: int = 0) -> dict:
    """하트비트에 실을 집계값. 알림 내용·수신자 식별자는 싣지 않는다(운영 감시용).

    ``interval_seconds`` 는 판정부가 예산을 잡는 근거다 — 간격을 env 로 바꿔도 감시가
    따라온다(:meth:`ReadinessThresholds.heartbeat_age_limit`).
    """
    payload = result or {}
    delivery = payload.get("delivery") or {}
    return {
        "interval_seconds": int(interval or 0),
        "outcome": "ok" if result is not None else "sweep_failed",
        "checked": int(payload.get("checked") or 0),
        "escalated": int(payload.get("escalated") or 0),
        "operator_escalated": int(payload.get("operator_escalated") or 0),
        "pushed": int(delivery.get("pushed") or 0),
        # 도면 마감 알림 줄 수(받는 사람 이름 · 주문 번호는 싣지 않는다, 설계서 2026-11-22 §9-8).
        "deadline_alerts": int((payload.get("drawing_deadline_alert") or {}).get("notifications") or 0),
        "regional_missing_alerts": int((payload.get("regional_missing_alert") or {}).get("notifications") or 0),
    }


def _run_loop(interval: int, dry_run: bool, as_json: bool) -> int:
    """앱 1회 부팅 후 interval 간격으로 스윕 반복. 스윕 실패는 기록 후 계속."""
    interval = max(15, interval)
    print(f"[escalation-loop] started (interval={interval}s)", flush=True)
    while True:
        result = None
        try:
            with app.app_context():
                result = _sweep_once(dry_run)
            result["dry_run"] = bool(dry_run)
            _print_result(result, as_json)
        except Exception:
            # 스윕 1회 실패가 루프를 죽이면 escalation이 통째로 꺼진다.
            print("[escalation-loop] sweep failed:", flush=True)
            traceback.print_exc()
            capture_exception()
        # 스윕이 터진 tick 도 하트비트를 남긴다 — "죽었다" 와 "이번 스윕만 실패" 를 가른다.
        # 조립은 가드 안에서 한다(2026-09-10 정산 루프 사고와 같은 모양 — 조립 결함이 루프를 죽였다).
        metadata = safe_metadata(
            lambda: _heartbeat_metadata(result, interval),
            {"interval_seconds": interval, "outcome": "ok" if result is not None else "sweep_failed",
             "checked": 0, "escalated": 0, "operator_escalated": 0, "pushed": 0, "deadline_alerts": 0, "regional_missing_alerts": 0},
            logger=_LOGGER, label="escalation",
        )
        emit_heartbeat(engine, HEARTBEAT_WORKER_KIND, metadata=metadata, logger=_LOGGER)
        time.sleep(interval)


def run() -> int:
    """CLI 진입점.

    Returns:
        종료 코드(정상 종료 0).
    """
    # 이 프로세스의 Sentry 를 명시로 붙인다. 지금은 상단 ``from app import app`` 이
    # build_app -> init_sentry 를 태워 우연히 붙어 있지만(실측 is_active=True), 그 우연이
    # 사라지면 capture_exception()(_run_loop) 이 통째로 no-op 이 된다. 게이트는 이미 붙어
    # 있으면 다시 init 하지 않는다. --loop 이 아니라 여기 두는 이유: 손으로 1회 돌리는
    # 운영 실행도 같은 관측을 받아야 한다.
    init_sentry_once(_LOGGER)
    args = _parse_args()
    if args.loop:
        return _run_loop(args.interval, args.dry_run, args.json)

    with app.app_context():
        result = _sweep_once(args.dry_run)

    result["dry_run"] = bool(args.dry_run)
    _print_result(result, args.json)
    return 0


if __name__ == "__main__":
    sys.exit(run())
