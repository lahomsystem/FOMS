"""정한 시각에 그날 발송 대상을 저절로 보낸다."""

from __future__ import annotations

import logging

from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.auto_dispatch_state import _already_ran, _write_state, is_enabled, read_state
from foms.areas.naver.service.dispatch_day import build_day_summary
from foms.areas.naver.service.dispatch_preview import select_sendable
from foms.areas.naver.service.dispatch_targets import BULK_DISPATCH_LIMIT
from foms.services.common.business_calendar import is_business_day
from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.core.jobs import enqueue_naver_fulfillment
from foms.services.notifications.facts import safe_facts
from foms.services.notifications.recipients import fan_out_new_notification
from models import Notification, SecurityLog

logger = logging.getLogger("foms.services.integrations.naver_commerce.auto_dispatch")

#: 감사 원장 태그. 수동 실행(``NAVER_INGEST_BULK_DISPATCH_ENQUEUE``)과 **가른다** —
#: 나중에 "이건 사람이 눌렀나 자동인가"를 물을 때 답할 수 있어야 한다.
AUDIT_ACTION = "NAVER_INGEST_BULK_DISPATCH_AUTO"

#: 결과 알림 종류.
NOTIFICATION_TYPE = "NAVER_AUTO_DISPATCH"


def _record(session: Session, *, day: str, now: datetime, outcome: str,
            summary: Optional[dict[str, Any]] = None) -> None:
    """실행 결과를 상태에 남긴다.

    **건너뛴 날도 기록한다** — "안 돌았다"와 "돌았는데 보낼 게 없었다"를 나중에 갈라야
    한다. 다만 ``last_run_date`` 는 실제로 판정까지 간 날에만 찍는다.

    Args:
        session: DB 세션(커밋은 호출자).
        day: ``YYYY-MM-DD``.
        now: 실행 시각.
        outcome: ``"sent"`` / ``"no_target"`` / ``"holiday"`` / ``"disabled"`` 등.
        summary: 집계(있으면 함께 저장).
    """
    state = read_state(session)
    state["last_outcome"] = outcome
    state["last_checked_at"] = now.isoformat()
    if outcome in {"sent", "no_target", "queue_failed"}:
        state["last_run_date"] = day
        state["last_run_at"] = now.isoformat()
    if summary is not None:
        state["last_summary"] = summary
    state["rev"] = int(state.get("rev") or 0) + 1
    _write_state(session, state)


def _notify(session: Session, *, day: str, queued: int, blocked: int, truncated: bool,
            now: datetime) -> int:
    """자동 발송 결과를 관리자에게 알린다 — ``ROLE`` 알림 **1건**.

    관리자 수만큼 복제하지 않는다(NOTIF-ROLE-01). 수신자별 읽음 상태는
    :func:`~foms.services.notifications.recipients.fan_out_new_notification` 이 만든다.

    Args:
        session: DB 세션(커밋은 호출자).
        day: ``YYYY-MM-DD``.
        queued: 큐에 넣은 집 수.
        blocked: 막혀서 안 보낸 집 수.
        truncated: 상한에 걸려 잘렸는가.
        now: 알림 생성 시각(UTC naive).

    Returns:
        만든 알림 row 수(0 또는 1).
    """

    parts = [f"오늘 실측한 네이버 건 {queued}집을 자동 발송처리했습니다."]
    if blocked:
        parts.append(f"막힌 집 {blocked}집은 보내지 않았습니다 — 화면에서 사유를 확인하세요.")
    if truncated:
        parts.append("대상이 상한을 넘어 일부만 보냈습니다 — 남은 건은 화면에서 눌러 주세요.")
    notification = Notification(
        target_type="ROLE", target_role="ADMIN",
        notification_type=NOTIFICATION_TYPE, is_urgent=False,
        title=f"네이버 자동 발송처리 {queued}집 ({day})",
        message=" ".join(parts), created_at=now,
        # 누르면 네이버 주문 처리 화면의 '오늘 실측한 네이버 건' 띠를 펼친다(link_target).
        facts=safe_facts("naver_auto_dispatch", date=day),
    )
    session.add(notification)
    session.flush()
    fan_out_new_notification(session, notification)
    return 1


def run_auto_dispatch(session: Session, *, now: Optional[datetime] = None,
                      on_date: Optional[str] = None, force: bool = False) -> dict[str, Any]:
    """오늘 보낼 수 있는 집을 자동으로 발송처리 큐에 넣는다(커밋은 이 함수가 한다).

    Args:
        session: DB 세션.
        now: 기준 시각(KST aware 권장, 테스트 주입).
        on_date: 대상 날짜(생략하면 ``now`` 의 날짜).
        force: True 면 영업일·하루1회 규칙을 건너뛴다(운영자가 러너를 ``--once`` 로
            직접 돌리는 경우 — 사람이 지금 그러기로 한 것이라 막지 않는다).
            **기능 스위치는 force 로도 못 넘는다.**

    Returns:
        ``{"outcome", "date", "queued", "blocked", "total", "truncated", "failed"}``.
    """

    current = now or now_kst()
    day = on_date or current.strftime("%Y-%m-%d")
    result: dict[str, Any] = {"outcome": "", "date": day, "queued": 0, "blocked": 0,
                              "total": 0, "truncated": False, "failed": 0}

    if not is_enabled():
        result["outcome"] = "disabled"
        return result
    if not force and not is_business_day(date.fromisoformat(day)):
        # 주말·공휴일은 대상을 세지도 않는다 — 세면 "보낼 게 있었다"는 기록이 남아
        # 다음날 판단을 흐린다.
        logger.info("[NAVER][자동발송] %s 은 영업일이 아니다 — 건너뛴다", day)
        _record(session, day=day, now=current, outcome="holiday")
        session.commit()
        result["outcome"] = "holiday"
        return result
    if not force and _already_ran(session, day):
        logger.info("[NAVER][자동발송] %s 은 이미 실행했다 — 건너뛴다", day)
        result["outcome"] = "already_ran"
        return result

    targets, total = select_sendable(session, on_date=day)
    # 막힌 집은 "보낼 수 있는 집"에서 빠진 나머지다. 세는 이유는 알림이 그 수를 말해야
    # 사람이 화면을 열어 사유를 보기 때문이다 — 침묵하면 안 나간 집이 없는 것처럼 읽힌다.
    blocked = sum(1 for target in build_day_summary(session, on_date=day)
                  if target.pending_link_ids and not target.eligible)
    result["total"] = total
    result["blocked"] = blocked
    if not targets:
        # 사람이 이미 손으로 보냈거나, 오늘 네이버 집이 없다. 둘 다 조용히 지나간다.
        logger.info("[NAVER][자동발송] %s 보낼 집 0 (막힌 집 %d) — 조용히 지나간다", day, blocked)
        _record(session, day=day, now=current, outcome="no_target",
                summary={"queued": 0, "blocked": blocked, "total": 0})
        session.commit()
        result["outcome"] = "no_target"
        return result

    queued = [target.link_id for target in targets
              if enqueue_naver_fulfillment(target.link_id, "dispatch", None)]
    failed = len(targets) - len(queued)
    truncated = total > len(targets)
    result.update({"queued": len(queued), "failed": failed, "truncated": truncated})
    if not queued:
        # 큐가 죽었으면 **성공한 척하지 않는다.** 날짜를 찍어 오늘을 닫아 버리면 큐가
        # 살아난 뒤에도 자동은 내일까지 아무것도 안 한다 — 그래서 outcome 만 남긴다.
        logger.error("[NAVER][자동발송] %s 큐에 한 집도 넣지 못했다(대상 %d집)", day, total)
        _record(session, day=day, now=current, outcome="queue_failed",
                summary={"queued": 0, "blocked": blocked, "total": total, "failed": failed})
        state = read_state(session)
        state.pop("last_run_date", None)  # 오늘을 닫지 않는다 — 다음 창에서 다시 시도한다
        _write_state(session, state)
        session.commit()
        result["outcome"] = "queue_failed"
        return result

    session.add(SecurityLog(
        user_id=None,  # 사람이 아니라 스케줄이 한 일이다(행위자 없음이 사실이다)
        message=(f"네이버 자동 발송처리 ({len(queued)}집 / 대상 {total}집"
                 + (f" · 상한 {BULK_DISPATCH_LIMIT}집으로 잘림" if truncated else "")
                 + (f" · 큐 실패 {failed}집" if failed else "") + ")"),
        action=AUDIT_ACTION,
        detail={"date": day, "link_ids": queued, "total": total, "blocked": blocked,
                "failed": failed, "truncated": truncated},
    ))
    _notify(session, day=day, queued=len(queued), blocked=blocked, truncated=truncated,
            now=now_utc_naive())
    _record(session, day=day, now=current, outcome="sent",
            summary={"queued": len(queued), "blocked": blocked, "total": total,
                     "failed": failed, "truncated": truncated})
    session.commit()
    logger.info("[NAVER][자동발송] %s 요청 %d집 / 대상 %d집 · 막힌 집 %d · 잘림=%s",
                day, len(queued), total, blocked, truncated)
    result["outcome"] = "sent"
    return result
