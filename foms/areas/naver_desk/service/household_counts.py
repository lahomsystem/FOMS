"""한 집에 딸린 상품주문 수와 클레임을 묶음에 붙인다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from foms.areas.naver.service.claim_phase import extract_claim
from foms.areas.naver.service.claim_state import cancel_locks_household_state, is_partial_canceled
from foms.areas.naver.service.household import is_place_pending
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver_desk.queries.links import _fetch_links
from foms.areas.naver_desk.queries.work_links import _order_nos_of_links
from foms.areas.naver_desk.service.siblings import _SiblingIndex, _claim_blocked_group_keys
from models import ExternalOrderLink

logger = logging.getLogger("foms.web.admin.naver_ingest")


def _mark_sibling_claims(db, queue_links: list[Any],
                         groups: list[dict[str, Any]], *, display: bool = True,
                         sibling: Optional["_SiblingIndex"] = None) -> None:
    """발주확인이 끝난 다른 상품주문의 취소 · 반품을 집 전체에 반영한다.

    확인할 집 목록에는 발주확인이 끝난 상품주문이 없어 그 클레임을 모른다. 여기서 반영하지 않으면 목록은 보내도 된다고
    하고 상세 화면은 취소 · 반품이라 닫혀 있다고 한다.

    Args:
        db: DB 세션.
        queue_links: 확인할 연결 줄. 같은 집의 다른 상품주문을 찾는 기준이다.
        groups: 합친 집 목록. ``claim_blocking`` 을 그 자리에서 고친다.
        display: 목록에 보여 줄 값까지 읽는지(:func:`_fetch_links`).
        sibling: 미리 만든 :class:`_SiblingIndex`. 없으면 여기서 다시 읽는다.
    """
    if not groups:
        return
    blocked = (sibling.confirmed_claim_blocked if sibling is not None
               else _claim_blocked_group_keys(db, queue_links, display=display))
    if not blocked:
        return
    for group in groups:
        if group["key"] in blocked:
            group["claim_blocking"] = True


def _attach_household_counts(db, groups: list[dict[str, Any]], *,
                             display: bool = True,
                             sibling: Optional["_SiblingIndex"] = None) -> None:
    """집마다 실제로 처리될 상품주문 수를 ``household_count`` 로 붙인다.

    ``count`` 는 목록에 오른 상품주문만 센 수라, 확인이 끝난 상품주문이 있는 집은 실제보다 작다. 그 수를 한꺼번에 보내기
    창에 쓰면 "1건 보냅니다"라고 읽고 3건이 나간다.

    Args:
        db: DB 세션.
        groups: 합친 집 목록. 그 자리에서 고친다.
        display: 목록에 보여 줄 값까지 읽는지(:func:`_fetch_links`).
        sibling: 미리 만든 :class:`_SiblingIndex`. 주면 DB 를 읽지 않는다.
    """
    if sibling is None:
        sibling = _index_of_groups(db, groups, display=display)
    _apply_household_counts(groups, sibling)


def _index_of_groups(db, groups: list[dict[str, Any]], *, display: bool) -> "_SiblingIndex":
    """목록에 오른 집의 상품주문을 모두 읽어 집마다 세고, 막을 집과 취소한 집을 가린다."""
    index = _SiblingIndex()
    # 집 목록에는 주문번호가 없어 대표 연결 줄에서 읽는다.
    order_nos = _order_nos_of_links(db, [int(group["id"]) for group in groups if group.get("id")])
    if not order_nos:
        return index
    rows = _fetch_links(
        db,
        ExternalOrderLink.channel == "NAVER",
        ExternalOrderLink.external_order_no.in_(sorted(order_nos)),
        display=display,
    )
    for row in rows:
        _count_row(index, row)
    return index


def _count_row(index: "_SiblingIndex", row: Any) -> None:
    """연결 줄 하나를 제 집의 수와 상태에 더한다."""
    hkey = household_key(row)
    # 발주확인은 이미 끝난 상품주문을 빼고 나가므로, 보낼 수는 따로 센다.
    if is_place_pending(row):
        index.pending_counts[hkey] = index.pending_counts.get(hkey, 0) + 1
    index.counts[hkey] = index.counts.get(hkey, 0) + 1
    if _row_claim_blocks(row):
        index.blocking.add(hkey)
    # 집 전체를 취소했을 때만 막는다. 일부만 취소한 집은 남은 상품주문을 보낼 수 있다.
    if cancel_locks_household_state((row.triage_state or {}).get("fulfillment") or {}):
        index.canceled.add(hkey)


def _row_claim_blocks(row: Any) -> bool:
    """이 상품주문의 취소 · 반품이 집을 막는지. 우리가 일부만 취소한 줄은 막지 않는다.

    원본이 깨져 읽지 못하면 기록만 남기고 막지 않는 것으로 본다.
    """
    try:
        return (not is_partial_canceled(row)
                and bool((extract_claim(row.raw_snapshot or {}) or {}).get("blocking")))
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        logger.warning("[NAVER] 형제 클레임 판정 실패(link %s): %s", row.id, exc)
        return False


def _apply_household_counts(groups: list[dict[str, Any]], sibling: "_SiblingIndex") -> None:
    """집 전체에서 센 수와 상태를 집 목록에 그 자리에서 얹는다.

    Args:
        groups: 합친 집 목록.
        sibling: :class:`_SiblingIndex`.
    """
    for group in groups:
        # 세지 못한 집은 목록에서 센 수를 쓴다.
        group["household_count"] = sibling.counts.get(group["key"], group["count"])
        group["household_place_pending"] = sibling.pending_counts.get(
            group["key"], group.get("place_pending_count") or group["count"])
        if group["key"] in sibling.blocking:
            group["claim_blocking"] = True
        if group["key"] in sibling.canceled:
            group["canceled"] = True
        # 줄에 보일 상태를 고르는 :func:`_row_view` 가 읽는 값이다. ``dispatched`` · ``order_id`` · ``spec_filled`` 를
        # 덮어쓰지 않고 새 칸에 담는다. 그 값들은 되돌릴 수 없는 일을 확인하는 창이 건수를 말할 때 쓴다.
        if sibling.axes_ready and group["key"] in sibling.counts:
            group["household_dispatched"] = group["key"] in sibling.dispatched_all
            household_order_id = sibling.order_id_by_key.get(group["key"])
            if household_order_id:
                group["household_order_id"] = household_order_id
            if sibling.orders_loaded:
                group["household_spec_filled"] = group["key"] in sibling.spec_filled


def _household_has_claim(db, link: Optional[ExternalOrderLink]) -> bool:
    """고른 집의 상품주문 가운데 하나라도 취소 · 반품에 걸려 있는지.

    목록의 ``claim_blocking`` 은 확인할 상품주문만 본 값이라, 확인이 끝난 상품주문의 취소를 모른다. 발송처리는 되돌릴 수
    없으므로 고른 집은 상품주문을 모두 읽어 다시 본다. 우리가 일부만 취소한 줄은 집을 막지 않는다.

    Args:
        db: DB 세션.
        link: 고른 연결 줄. 없으면 거짓이다.
    """

    if link is None:
        return False
    order_no = (link.external_order_no or "").strip()
    if not order_no:
        return (bool(summarize_snapshot(link.raw_snapshot)["claim_blocking"])
                and not is_partial_canceled(link))

    base_key = household_key(link)
    rows = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER",
                ExternalOrderLink.external_order_no == order_no)
        .all()
    )
    return any(summarize_snapshot(row.raw_snapshot)["claim_blocking"]
               for row in rows
               if household_key(row) == base_key and not is_partial_canceled(row))
