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
from foms.areas.naver.service.ingest_feed import (
    CHANNEL,
    SyncResult,
    _feed_status_map,
    _new_link,
    _partition_feed,
    _record_pending,
    existing_external_ids,
)
from foms.areas.naver.service.order_fields import map_detail
from foms.services.datetime_kst import get_today_kst, now_utc_naive

logger = logging.getLogger("foms.services.integrations.naver_commerce.ingest")


def ingest_detail(
    session: Session, detail: dict, *, today: str, now: Optional[datetime] = None,
    reviewed: bool = False, reviewed_reason: str = "backfill",
) -> str:
    """상세 1건을 **링크로만** 보관한다. 결과 코드를 돌려준다.

    주문은 사람이 "주문 만들기"를 누를 때 만든다. 그래도 필수값이 다 있는지는 여기서 미리
    보고, 없으면 ``PENDING_REVIEW`` 로 남긴다.

    Args:
        session: 호출자 소유 세션(커밋은 호출자).
        detail: 상품주문 상세 1건.
        today: 접수일 대체값(매핑 검증용).
        now: 테스트용 시각 주입.
        reviewed: True 면 만든 링크를 **확인 완료로 표시**해 처리 큐에 넣지 않는다.
        reviewed_reason: ``reviewed`` 표식을 남길 때 쓸 ``triage_state`` 키
            (``"backfill"`` = 과거 긁어오기, ``"sweep_unknown"`` = 스윕이 처음 본 건).

    Returns:
        ``"collected"`` / ``"skipped"`` / ``"pending_review"``.

    Raises:
        NaverMappingError: 상품주문번호가 없어 링크를 만들 수 없을 때.
    """
    external_id = extract_external_id(detail)
    if not external_id:
        # 멱등 키가 없으면 링크 행조차 만들 수 없다(UNIQUE 키의 절반이 빈다).
        raise NaverMappingError("productOrderId 가 없어 링크를 만들 수 없다")

    try:
        map_detail(detail, today=today)
    except NaverMappingError as exc:
        _record_pending(session, external_id=external_id, detail=detail, reason=str(exc))
        return "pending_review"

    # 확인 시각만 남기면 사람이 확인한 것과 구분되지 않아 까닭도 함께 남긴다.
    stamp = now_utc_naive() if reviewed else None
    state = {reviewed_reason: {"at": stamp.isoformat()}} if reviewed else None
    savepoint = session.begin_nested()
    try:
        session.add(_new_link(external_id, detail, sync_status="COLLECTED",
                              reviewed_at=stamp, triage_state=state))
        session.flush()
        savepoint.commit()
    except IntegrityError:
        # UNIQUE (channel, external_id) — 동시 실행이 먼저 만든 것. 실패가 아니라 skip.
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
    """한 구간을 수집한다(호출자가 commit 을 소유한다).

    Args:
        session: DB 세션.
        client: 네이버 클라이언트.
        start: 구간 시작(워터마크).
        end: 구간 끝(보통 지금).
        dry_run: True 면 조회까지만 하고 링크를 만들지 않는다.
        now: 테스트용 시각 주입.
        notify_claims: False 면 취소·반품 상태는 반영하되 **알림을 만들지 않는다**.
        collect_all: True 면 **상태로 거르지 않고** 전부 후보로 삼는다(과거 구간 소급 수집).
            변경 목록에는 **지금** 상태가 실려서, 오래된 주문은 결제완료로 거르면 안 걸린다.
        mark_reviewed: True 면 만든 링크를 모두 확인 완료로 표시해 처리 큐에 넣지 않는다.

    Returns:
        :class:`SyncResult` 집계.
    """
    result = SyncResult()
    changed = client.get_last_changed_statuses(start, end)
    result.changed = len(changed)
    if not dry_run:
        # 이미 모은 주문에 뒤늦게 생긴 취소·반품을 같은 변경 목록으로 반영한다.
        claim_stats = refresh_claims(session, client=client, changed=changed, now=now,
                                     notify=notify_claims)
        result.claims_refreshed = claim_stats["refreshed"]
        result.claims_flagged = claim_stats["claimed"]
        result.claims_notified = claim_stats["notified"]

    fresh_ids, quiet_ids = _pick_fresh(session, result, changed, collect_all=collect_all)
    if not fresh_ids:
        return result

    details = client.get_product_orders(fresh_ids)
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
        ``(새 번호 목록, 그중 처리 큐에 넣지 않을 번호)``. 가르는 규칙은 :func:`_partition_feed` 에 있다.
    """
    folded = _feed_status_map(changed)
    known = existing_external_ids(session, list(folded.keys()))
    candidate_ids, quiet_ids, dropped = _partition_feed(folded, known, collect_all=collect_all)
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
    """워터마크 구간을 1회 수집하고 결과 dict 를 돌려준다(러너·rq job 공용 진입점).

    성공하면 워터마크를 구간 끝으로 전진시키고, 실패하면 **전진시키지 않고** 사유만
    기록한다 — 다음 실행이 같은 구간을 다시 훑는다(유실 방지). 커밋은 이 함수가 한다
    (러너/워커가 tx 를 소유하지 않는 단발 실행이라).

    Args:
        session: DB 세션.
        client: 미지정이면 환경변수로 클라이언트를 만든다(WORKER 전용).
        dry_run: True 면 조회까지만 하고 아무것도 만들지 않으며 워터마크도 안 움직인다.
        now: 테스트용 시각 주입(KST aware).

    Returns:
        집계 dict(``window`` 구간 + :meth:`SyncResult.as_dict`).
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
        wm.record_failure(session, error=str(exc), now=current)
        session.commit()
        payload.update(SyncResult().as_dict())
        payload["failed"] = str(exc)
        raise
    payload.update(result.as_dict())
    if not dry_run:
        wm.advance(session, success_to=end, summary=result.as_dict(), now=current)
        payload["expiry_alert"] = _check_app_expiry(session, current)
    session.commit()
    return payload


def _check_app_expiry(session: Session, current: datetime) -> Optional[int]:
    """앱 인증 만료 임박 알림을 태운다. 여기서 나는 오류가 수집을 되돌리면 안 된다.

    수집은 이미 성공했고 워터마크도 전진했다. 부가 알림 실패로 예외를 올리면 호출자가
    tx 를 롤백해 **성공한 수집이 통째로 사라진다** — 부가 기능이 본체를 죽이는 구조는 금지.
    """
    try:
        return app_expiry.check_and_notify(session, today=current.date(), now=now_utc_naive())
    except Exception as exc:  # noqa: BLE001 — 부가 알림 실패가 수집을 되돌리지 않게
        logger.warning("[NAVER] 앱 만료 알림 실패(수집은 유지): %s", exc, exc_info=True)
        return None
