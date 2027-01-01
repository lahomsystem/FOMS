"""네이버 주문을 한 바퀴 모아 연결 줄로 남긴다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from foms.areas.naver.queries.collected_links import link_by_external_id
from foms.areas.naver.service import app_expiry, watermark as wm
from foms.areas.naver.service.claim_refresh import refresh_claims
from foms.areas.naver.service.client import NaverCommerceClient
from foms.areas.naver.service.client_base import KST
from foms.areas.naver.service.detail import NaverMappingError, extract_external_id
from foms.areas.naver.service.failure_reason import stopped_because
from foms.areas.naver.service.ingest_feed import (
    CHANNEL,
    SyncResult,
    feed_status_map,
    new_link,
    partition_feed,
    record_pending,
    existing_external_ids,
)
from foms.areas.naver.service.order_fields import map_detail
from foms.services.datetime_kst import get_today_kst, now_utc_naive

logger = logging.getLogger("foms.services.integrations.naver_commerce.ingest")


def ingest_detail(
    session: Session, detail: dict, *, today: str, now: Optional[datetime] = None,
    reviewed: bool = False, reviewed_reason: str = "backfill",
) -> str:
    """상세 1건을 연결 줄로만 보관하고 결과 코드를 돌려준다.

    주문은 사람이 "주문 만들기"를 누를 때 만든다. 그래도 필수값이 다 있는지는 여기서 미리
    보고, 없으면 ``PENDING_REVIEW`` 로 남긴다.

    Args:
        session: 부르는 쪽의 세션. commit 도 부르는 쪽이 한다.
        detail: 상품주문 상세 1건.
        today: 주문 날짜를 읽을 수 없을 때 접수일로 쓸 오늘 날짜.
        now: 테스트에서 넣는 현재 시각.
        reviewed: True 면 만든 줄을 확인 완료로 표시해 처리할 목록에 넣지 않는다.
        reviewed_reason: 확인 완료로 표시한 까닭. ``triage_state`` 의 키로 쓴다. ``"backfill"`` 은
            지난 구간을 가져온 것이고, ``"sweep_unknown"`` 은 정해진 때마다 도는 수집이 처음 본 것이다.

    Returns:
        ``"collected"`` / ``"skipped"`` / ``"pending_review"``.

    Raises:
        NaverMappingError: 상품주문번호가 없어 연결 줄을 만들 수 없을 때.
    """
    external_id = extract_external_id(detail)
    if not external_id:
        # 상품주문번호로 같은 주문이 두 번 들어오는 것을 막으므로, 없으면 연결 줄도 만들 수 없다.
        raise NaverMappingError("productOrderId 가 없어 링크를 만들 수 없다")

    try:
        map_detail(detail, today=today)
    except NaverMappingError as exc:
        record_pending(session, external_id=external_id, detail=detail, reason=str(exc))
        return "pending_review"

    # 확인 시각만 남기면 사람이 확인한 것과 구분되지 않아 까닭도 함께 남긴다.
    stamp = now_utc_naive() if reviewed else None
    state = {reviewed_reason: {"at": stamp.isoformat()}} if reviewed else None
    savepoint = session.begin_nested()
    try:
        session.add(new_link(external_id, detail, sync_status="COLLECTED",
                              reviewed_at=stamp, triage_state=state))
        session.flush()
        savepoint.commit()
    except IntegrityError:
        # 함께 돌던 다른 수집이 같은 상품주문을 먼저 넣었다. 실패가 아니므로 건너뛴다.
        savepoint.rollback()
        logger.info("[NAVER] 중복 수집 차단(UNIQUE) — productOrderId=%s", external_id)
        return "skipped"
    return "collected"


def sync_naver_orders(
    session: Session, *, client: Any, start: datetime, end: datetime,
    dry_run: bool = False, now: Optional[datetime] = None,
    notify_claims: bool = True, collect_all: bool = False,
    mark_reviewed: bool = False,
) -> SyncResult:
    """한 구간의 주문을 모은다. commit 은 부르는 쪽이 한다.

    Args:
        session: DB 세션.
        client: 네이버 클라이언트.
        start: 구간 시작. 보통 지난번에 어디까지 받았는지 적어 둔 시각이다.
        end: 구간 끝(보통 지금).
        dry_run: True 면 조회만 하고 연결 줄을 만들지 않는다.
        now: 테스트에서 넣는 현재 시각.
        notify_claims: False 면 취소 · 반품 상태는 반영하되 알림은 만들지 않는다.
        collect_all: True 면 상태로 거르지 않고 모두 가져온다. 지난 구간을 가져올 때 쓴다.
            변경 목록에는 주문의 지금 상태가 실려서, 결제완료만 고르면 오래된 주문이 빠진다.
        mark_reviewed: True 면 만든 줄을 모두 확인 완료로 표시해 처리할 목록에 넣지 않는다.

    Returns:
        :class:`SyncResult` 에 담은 건수.
    """
    result = SyncResult()
    changed = client.get_last_changed_statuses(start, end)
    result.changed = len(changed)
    fresh_ids, quiet_ids = _pick_fresh(session, result, changed, collect_all=collect_all)
    # 네이버에 묻는 일을 모두 마친 뒤에 적는다. 줄을 잠근 채 기다리면 그 주문을 저장하는 사람이 함께 멈춘다.
    details = client.get_product_orders(fresh_ids) if fresh_ids else []
    if not dry_run:
        # 이미 모은 주문에 뒤늦게 생긴 취소·반품을 같은 변경 목록으로 반영한다.
        claim_stats = refresh_claims(session, client=client, changed=changed, now=now,
                                     notify=notify_claims)
        result.claims_refreshed = claim_stats["refreshed"]
        result.claims_flagged = claim_stats["claimed"]
        result.claims_notified = claim_stats["notified"]
    if not fresh_ids:
        return result

    result.fetched = len(details)
    if dry_run:
        logger.info("[NAVER] dry-run — 상세 %d건 조회, 저장 없음", len(details))
        return result

    today = get_today_kst().strftime("%Y-%m-%d")
    for detail in details:
        quiet = extract_external_id(detail) in quiet_ids
        _keep_detail(session, result, detail, today=today, now=now, quiet=quiet,
                     reviewed=mark_reviewed or quiet)
    return result


def _pick_fresh(
    session: Session, result: SyncResult, changed: list[dict], *, collect_all: bool,
) -> tuple[list[str], set[str]]:
    """변경 목록에서 상세를 받아 올 새 번호를 고르고, 거른 수를 집계에 적는다.

    Returns:
        ``(새 번호 목록, 그중 처리할 목록에 넣지 않을 번호)``. 가르는 규칙은 :func:`partition_feed` 에 있다.
    """
    folded = feed_status_map(changed)
    known = existing_external_ids(session, list(folded.keys()))
    candidate_ids, quiet_ids, dropped = partition_feed(folded, known, collect_all=collect_all)
    result.candidates = len(candidate_ids)
    result.dropped_by_status = dropped
    fresh_ids = [oid for oid in candidate_ids if oid not in known]
    result.skipped += len(candidate_ids) - len(fresh_ids)
    return fresh_ids, quiet_ids


def _keep_detail(
    session: Session, result: SyncResult, detail: dict, *, today: str, now: Optional[datetime],
    quiet: bool, reviewed: bool,
) -> None:
    """상세 1건을 보관하고 결과를 집계에 더한다. 번호가 없는 건은 오류로 적고 넘어간다."""
    try:
        outcome = ingest_detail(session, detail, today=today, now=now, reviewed=reviewed,
                                reviewed_reason="sweep_unknown" if quiet else "backfill")
    except NaverMappingError as exc:
        result.errors.append(str(exc))
        return
    if outcome == "skipped":
        result.skipped += 1
        return
    if outcome == "pending_review":
        result.pending_review += 1
        return
    result.collected += 1
    if quiet:
        result.quiet_collected += 1
    link = link_by_external_id(session, extract_external_id(detail), channel=CHANNEL)
    if link:
        result.link_ids.append(int(link.id))


def run_sweep(
    session: Session, *, client: Any = None, dry_run: bool = False,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """지난번에 받은 곳부터 지금까지를 한 번 모으고 결과를 dict 로 돌려준다.

    성공하면 어디까지 받았는지 적어 둔 시각을 구간 끝으로 옮긴다. 실패하면 옮기지 않고 까닭만
    적어, 다음 수집이 같은 구간을 다시 읽게 한다. 그래야 빠지는 주문이 없다. commit 은 이 함수가 한다.

    Args:
        session: DB 세션.
        client: 없으면 환경변수로 만든다. 네이버가 허락한 IP 에서 도는 WORKER 에서만 된다.
        dry_run: True 면 조회만 하고, 연결 줄도 어디까지 받았는지 적어 둔 시각도 그대로 둔다.
        now: 테스트에서 넣는 현재 시각. KST 시간대가 붙어 있어야 한다.

    Returns:
        모은 구간(``window``)과 :meth:`SyncResult.as_dict` 의 건수.
    """
    current = now or datetime.now(KST)
    start, end = wm.resolve_window(session, now=current)
    payload: dict[str, Any] = {
        "window": {"from": start.isoformat(), "to": end.isoformat()},
        "dry_run": bool(dry_run),
    }
    if start >= end:
        payload.update(SyncResult().as_dict())
        payload["note"] = "구간 없음(워터마크가 최신)"
        return payload

    client = client if client is not None else NaverCommerceClient()
    try:
        result = sync_naver_orders(session, client=client, start=start, end=end,
                                   dry_run=dry_run)
    except Exception as exc:
        session.rollback()
        wm.record_failure(session, error=stopped_because(exc), now=current)
        session.commit()
        payload.update(SyncResult().as_dict())
        payload["failed"] = stopped_because(exc)
        raise
    payload.update(result.as_dict())
    if not dry_run:
        wm.advance(session, success_to=end, summary=result.as_dict(), now=current)
        payload["expiry_alert"] = _check_app_expiry(session, current)
    session.commit()
    return payload


def _check_app_expiry(session: Session, current: datetime) -> Optional[int]:
    """앱 인증이 끝날 날이 가까우면 알린다. 알림에 실패해도 오류를 올리지 않는다.

    이때는 수집이 끝났지만 아직 commit 전이다. 여기서 오류를 올리면 모은 주문까지 저장되지 않는다.
    """
    try:
        return app_expiry.check_and_notify(session, today=current.date(), now=now_utc_naive())
    except Exception as exc:  # noqa: BLE001 — 부가 알림 실패가 수집을 되돌리지 않게
        logger.warning("[NAVER] 앱 만료 알림 실패(수집은 유지): %s", exc, exc_info=True)
        return None
