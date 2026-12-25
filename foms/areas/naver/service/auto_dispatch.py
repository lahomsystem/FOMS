"""정한 시각에 그날 발송 대상을 저절로 보낸다."""

from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.auto_dispatch_state import (
    already_ran,
    write_run_state,
    is_enabled,
    read_state,
)
from foms.areas.naver.service.dispatch_day import BulkDispatchTarget, build_day_summary
from foms.areas.naver.service.dispatch_preview import select_sendable
from foms.areas.naver.service.dispatch_targets import BULK_DISPATCH_LIMIT
from foms.core.jobs import enqueue_naver_fulfillment
from foms.core.notify import fan_out_new_notification
from foms.services.common.business_calendar import is_business_day
from foms.services.datetime_kst import now_kst, now_utc_naive
from foms.services.notifications.facts import safe_facts
from models import Notification, SecurityLog

logger = logging.getLogger("foms.services.integrations.naver_commerce.auto_dispatch")

#: 보안 기록에 남기는 이름. 사람이 누른 발송(``NAVER_INGEST_BULK_DISPATCH_ENQUEUE``)과 나중에 가려볼 수 있어야 한다.
AUDIT_ACTION = "NAVER_INGEST_BULK_DISPATCH_AUTO"

#: 결과를 알리는 알림의 종류.
NOTIFICATION_TYPE = "NAVER_AUTO_DISPATCH"


def _record(session: Session, *, day: str, now: datetime, outcome: str,
            summary: Optional[dict[str, Any]] = None) -> None:
    """이번에 어떻게 끝났는지 적는다. commit 은 부르는 쪽이 한다.

    보낼 집을 세어 본 날에만 ``last_run_date`` 를 적는다. 쉬는 날이라 건너뛰었으면 ``last_outcome`` 만 남는다.

    Args:
        day: ``YYYY-MM-DD``.
        outcome: ``"sent"`` · ``"no_target"`` · ``"holiday"`` · ``"queue_failed"``.
        summary: 집 수를 센 것. 있으면 함께 적는다.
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
    write_run_state(session, state)


def _notify(session: Session, *, day: str, queued: int, blocked: int, truncated: bool,
            now: datetime) -> int:
    """저절로 보낸 결과를 관리자에게 알린다. commit 은 부르는 쪽이 한다.

    관리자가 여럿이어도 알림 줄은 하나만 만들고, 읽었는지는 받는 사람마다 따로 적는다.

    Args:
        day: ``YYYY-MM-DD``.
        queued: 대기열에 넣은 집 수.
        blocked: 막혀서 보내지 않은 집 수.
        truncated: 한 번에 보낼 수 있는 수를 넘어 일부만 보냈는가.
        now: 알림을 만든 때(UTC, 시간대 표시 없음).

    Returns:
        만든 알림 줄 수. 늘 1 이다.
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
        # 알림을 누르면 네이버 주문 처리 화면에서 '오늘 실측한 네이버 건'이 펼쳐진다.
        facts=safe_facts("naver_auto_dispatch", date=day),
    )
    session.add(notification)
    session.flush()
    fan_out_new_notification(session, notification)
    return 1


def _skip_reason(session: Session, *, day: str, force: bool) -> str:
    """오늘 보내지 않고 끝낼 까닭. 보내도 되면 빈 글자다. 스위치가 꺼져 있으면 ``force`` 로도 보내지 않는다."""
    if not is_enabled():
        return "disabled"
    if force:
        return ""
    if not is_business_day(date.fromisoformat(day)):
        logger.info("[NAVER][자동발송] %s 은 영업일이 아니다 — 건너뛴다", day)
        return "holiday"
    if already_ran(session, day):
        logger.info("[NAVER][자동발송] %s 은 이미 실행했다 — 건너뛴다", day)
        return "already_ran"
    return ""


def _count_blocked(session: Session, day: str) -> int:
    """보낼 상품주문이 남았는데 막혀서 못 보내는 집 수. 알림에 적어야 사람이 화면을 열어 까닭을 본다."""
    return sum(1 for target in build_day_summary(session, on_date=day)
               if target.pending_link_ids and not target.eligible)


def _record_queue_failure(session: Session, *, day: str, now: datetime,
                          summary: dict[str, Any]) -> None:
    """한 집도 넣지 못했다고 적는다. 오늘 돌았다는 날짜는 지워서, 대기열이 살아나면 오늘 다시 보내게 한다."""
    _record(session, day=day, now=now, outcome="queue_failed", summary=summary)
    state = read_state(session)
    state.pop("last_run_date", None)
    write_run_state(session, state)


def _log_sent(session: Session, *, day: str, link_ids: list[int], summary: dict[str, Any]) -> None:
    """저절로 보낸 일을 보안 기록에 남긴다. 사람이 누른 것이 아니라 누른 사람 칸은 비운다."""
    failed, truncated = summary["failed"], summary["truncated"]
    session.add(SecurityLog(
        user_id=None,
        message=(f"네이버 자동 발송처리 ({len(link_ids)}집 / 대상 {summary['total']}집"
                 + (f" · 상한 {BULK_DISPATCH_LIMIT}집으로 잘림" if truncated else "")
                 + (f" · 큐 실패 {failed}집" if failed else "") + ")"),
        action=AUDIT_ACTION,
        detail={"date": day, "link_ids": link_ids, "total": summary["total"],
                "blocked": summary["blocked"], "failed": failed, "truncated": truncated},
    ))


def _send(session: Session, targets: list[BulkDispatchTarget], *, day: str, now: datetime,
          total: int, blocked: int) -> dict[str, Any]:
    """집마다 발송 일을 대기열에 넣고 결과를 적는다. commit 은 부르는 쪽이 한다.

    Returns:
        ``run_auto_dispatch`` 의 답에 덮어쓸 칸들.
    """
    queued = [target.link_id for target in targets
              if enqueue_naver_fulfillment(target.link_id, "dispatch", None)]
    failed = len(targets) - len(queued)
    truncated = total > len(targets)
    summary = {"queued": len(queued), "blocked": blocked, "total": total, "failed": failed}
    if not queued:
        logger.error("[NAVER][자동발송] %s 큐에 한 집도 넣지 못했다(대상 %d집)", day, total)
        _record_queue_failure(session, day=day, now=now, summary=summary)
        return {**summary, "truncated": truncated, "outcome": "queue_failed"}
    summary["truncated"] = truncated
    _log_sent(session, day=day, link_ids=queued, summary=summary)
    _notify(session, day=day, queued=len(queued), blocked=blocked, truncated=truncated,
            now=now_utc_naive())
    _record(session, day=day, now=now, outcome="sent", summary=summary)
    return {**summary, "outcome": "sent"}


def run_auto_dispatch(session: Session, *, now: Optional[datetime] = None,
                      on_date: Optional[str] = None, force: bool = False) -> dict[str, Any]:
    """그날 보낼 수 있는 집의 발송 일을 대기열에 넣고 commit 한다.

    Args:
        now: 기준 시각(한국 시각). 생략하면 지금이다.
        on_date: 보낼 날짜 ``YYYY-MM-DD``. 생략하면 ``now`` 의 날짜다.
        force: 참이면 쉬는 날이거나 오늘 이미 돌았어도 보낸다. 운영하는 사람이 직접 돌릴 때 쓴다.

    Returns:
        ``{"outcome", "date", "queued", "blocked", "total", "truncated", "failed"}``.
    """
    current = now or now_kst()
    day = on_date or current.strftime("%Y-%m-%d")
    result: dict[str, Any] = {"outcome": "", "date": day, "queued": 0, "blocked": 0,
                              "total": 0, "truncated": False, "failed": 0}
    result["outcome"] = _skip_reason(session, day=day, force=force)
    if result["outcome"]:
        if result["outcome"] == "holiday":
            _record(session, day=day, now=current, outcome="holiday")
            session.commit()
        return result

    targets, total = select_sendable(session, on_date=day)
    blocked = _count_blocked(session, day)
    if targets:
        result.update(_send(session, targets, day=day, now=current, total=total, blocked=blocked))
    else:
        logger.info("[NAVER][자동발송] %s 보낼 집 0 (막힌 집 %d) — 조용히 지나간다", day, blocked)
        _record(session, day=day, now=current, outcome="no_target",
                summary={"queued": 0, "blocked": blocked, "total": 0})
        result.update(total=total, blocked=blocked, outcome="no_target")
    session.commit()
    if result["outcome"] == "sent":
        logger.info("[NAVER][자동발송] %s 요청 %d집 / 대상 %d집 · 막힌 집 %d · 잘림=%s",
                    day, result["queued"], total, blocked, result["truncated"])
    return result
