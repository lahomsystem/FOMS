"""한 집의 네이버 상태를 다시 읽어 온다."""

from __future__ import annotations

import logging

from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.queries.claim_watch import links_by_external_ids
from foms.areas.naver.queries.link_marks import lock_links
from foms.areas.naver.service.claim_notify import (
    STATE_KEY,
    notify_claim,
    pending_groups,
    refresh_link,
    changed_external_ids,
)
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.detail import extract_external_id
from foms.areas.naver.service.household import links_of_group
from foms.services.datetime_kst import now_utc_naive, to_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.claim_watch")


def refresh_claims(
    session: Session, *, client: Any, changed: list[dict],
    now: Optional[datetime] = None, notify: bool = True,
) -> dict[str, int]:
    """바뀌었다고 온 상품주문 가운데 이미 모아 둔 것의 상세를 다시 받아 취소 · 반품을 반영한다.

    반영은 상품주문마다 하고 알림은 집마다 한 번 보낸다(:func:`pending_groups`).

    Args:
        session: DB 세션. 커밋은 부르는 쪽이 한다.
        client: 네이버 클라이언트. 상세 조회만 쓴다.
        changed: 바뀐 상품주문 목록.
        now: 알림에 적을 시각.
        notify: False 면 상태만 반영하고 알림을 만들지 않는다. 지난 기간을 다시 훑을 때 쓴다.
            이미 지난 취소까지 알리면 진짜 알림이 묻힌다.

    Returns:
        ``{"refreshed", "claimed", "notified", "self_claimed"}``. ``notified`` 는 알림을 받은 사람 수,
        ``self_claimed`` 는 우리가 낸 취소 · 반품이라 알리지 않은 건수다.
    """
    stamp = now or now_utc_naive()
    result = {"refreshed": 0, "claimed": 0, "notified": 0, "self_claimed": 0}
    ids = changed_external_ids(changed)
    if not ids:
        return result
    links = links_by_external_ids(session, ids, channel=CHANNEL)
    if not links:
        return result

    by_id = {str(link.external_id): link for link in links}
    details = client.get_product_orders(list(by_id.keys()))
    # 네이버의 답을 받은 뒤에 잠그고 다시 읽는다. 그사이 적힌 발송 · 체크 표시를 지우지 않고,
    # 다른 곳에서 겹쳐 읽어 이미 알린 취소를 또 알리지 않는다.
    lock_links(session, links)
    syncs, pending = _refresh_links(by_id, details, stamp=stamp, result=result)
    if not notify and pending:
        logger.info("[NAVER] 클레임 알림 억제(백필) — 대상 링크 %d건", len(pending))
        pending = []
    notified_status = _notify_households(session, pending, stamp=stamp, result=result)
    _write_syncs(syncs, notified_status)
    return result


def _refresh_links(
    by_id: dict[str, ExternalOrderLink], details: Optional[list[dict]], *, stamp: datetime, result: dict[str, int],
) -> tuple[list[tuple[ExternalOrderLink, dict, dict]], list[tuple[ExternalOrderLink, dict]]]:
    """받아 온 상세를 연결 줄에 반영한다.

    Returns:
        ``(되써야 할 기록, 알림 대기)``. 기록은 ``(연결 줄, state, sync)``, 알림 대기는 ``(연결 줄, 클레임)`` 이다.
    """
    syncs: list[tuple[ExternalOrderLink, dict, dict]] = []
    pending: list[tuple[ExternalOrderLink, dict]] = []
    for detail in details or []:
        link = by_id.get(extract_external_id(detail))
        if link is None:
            continue
        state, sync, claim = refresh_link(link, detail, stamp=stamp, result=result)
        if claim is not None:
            pending.append((link, claim))
        syncs.append((link, state, sync))
    return syncs, pending


def _notify_households(session: Session, pending: list[tuple[ExternalOrderLink, dict]], *,
                       stamp: datetime, result: dict[str, int]) -> dict[int, str]:
    """집마다 한 번씩 알리고, 알린 연결 줄마다 어떤 상태로 알렸는지 돌려준다."""
    notified_status: dict[int, str] = {}
    for group_links, claim, holders, admins in pending_groups(session, pending):
        sent = notify_claim(session, group_links, claim, holders, admins, now=stamp)
        if not sent:
            continue
        result["notified"] += sent
        for link in group_links:
            notified_status[int(link.id)] = claim["status"]
        logger.warning("[NAVER] 수집 후 클레임 감지 집=링크 %d건 status=%s 알림 %d명",
                       len(group_links), claim["status"], sent)
    return notified_status


def _write_syncs(syncs: list[tuple[ExternalOrderLink, dict, dict]], notified_status: dict[int, str]) -> None:
    """다시 읽은 기록을 연결 줄에 적는다. 알린 줄에는 알린 상태도 적어 같은 일로 두 번 알리지 않게 한다."""
    for link, state, sync in syncs:
        status = notified_status.get(int(link.id))
        if status is not None:
            sync["notified_status"] = status
        state[STATE_KEY] = sync
        link.triage_state = state
        flag_modified(link, "triage_state")


def is_recent_refresh(refreshed_at: Optional[str], cutoff: datetime) -> bool:
    """이 상품주문을 ``cutoff`` 뒤에 이미 읽었는가. 값이 없거나 깨졌으면 안 읽은 것으로 본다.

    Args:
        refreshed_at: 다시 읽은 시각(ISO 글자).
        cutoff: 이 시각부터는 최근으로 본다.
    """
    if not refreshed_at:
        return False
    try:
        stamp = datetime.fromisoformat(str(refreshed_at))
    except (TypeError, ValueError):
        return False
    stamp = to_utc_naive(stamp)
    return stamp >= cutoff


def refresh_household(
    session: Session, *, client: Any, link_id: int,
    now: Optional[datetime] = None,
) -> dict[str, int]:
    """집 하나를 골라 네이버에서 지금 상태를 다시 읽는다.

    네이버가 바뀌었다고 알려 주지 않은 건은 저절로 다시 읽히지 않아, 사람이 이 길로 직접 읽는다.
    :func:`refresh_claims` 를 그대로 쓰므로 새로 찾은 취소 · 반품은 담당자와 관리자에게 알림으로 나간다.
    네이버에 등록된 IP 가 워커 것뿐이라 워커에서만 부른다.

    Args:
        session: DB 세션. 커밋은 부르는 쪽이 한다.
        client: 네이버 클라이언트. 상세 조회만 쓴다.
        link_id: 이 연결 줄이 속한 집 전체를 읽는다.
        now: 알림에 적을 시각.

    Returns:
        :func:`refresh_claims` 의 답에 다시 읽으려 한 상품주문 수 ``targets`` 를 더한 것.

    Raises:
        FulfillmentError: 연결 줄이 없을 때. 네이버를 부르기 전에 멈춘다.
    """
    links = links_of_group(session, int(link_id))
    ids = [str(link.external_id).strip() for link in links
           if str(link.external_id or "").strip()]
    if not ids:
        return {"refreshed": 0, "claimed": 0, "notified": 0, "self_claimed": 0,
                "targets": 0}
    result = refresh_claims(
        session, client=client,
        changed=[{"productOrderId": external_id} for external_id in ids],
        now=now,
    )
    result["targets"] = len(ids)
    return result
