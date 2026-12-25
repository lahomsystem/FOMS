"""처리할 묶음을 모은다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy import or_

from foms.areas.naver_desk.queries.counts import _place_pending_clause
from foms.areas.naver_desk.queries.links import _fetch_links, _orders_by_id
from foms.areas.naver_desk.schemas.labels import CONFIRMED_PLACE_VALUES, QUEUE_LINK_FETCH_LIMIT, WORK_GROUP_LIMIT
from foms.areas.naver_desk.service.group_queue import _group_queue
from foms.areas.naver_desk.service.household_counts import _attach_household_counts, _mark_sibling_claims
from foms.areas.naver_desk.service.rows import _attach_row_flags, _attach_row_view, _sort_groups
from foms.areas.naver_desk.service.siblings import (
    _SiblingIndex,
    _attach_household_orders,
    _build_sibling_index,
    _claim_blocked_group_keys,
    _source_order_nos,
)
from foms.services.common.ept_b7_profile import phase
from models import ExternalOrderLink

logger = logging.getLogger("foms.web.admin.naver_ingest")


def _place_groups(db, *, display: bool = True, links: Optional[list[Any]] = None,
                  truncated: Optional[bool] = None,
                  sibling: Optional["_SiblingIndex"] = None,
                  orders: Optional[dict] = None
                  ) -> tuple[list[dict[str, Any]], bool]:
    """발주확인이 아직인 집의 목록. 취소 · 반품에 걸린 집은 발주확인을 보낼 수 없으므로 뺀다.

    고르는 조건은 거르는 단추의 숫자와 같다. 이미 읽어 둔 것을 넘기면 다시 읽지 않는다.

    Args:
        db: DB 세션.
        display: 목록에 보여 줄 값까지 읽는지(:func:`_fetch_links`).
        links: 이미 읽어 둔, 발주확인이 아직인 연결 줄.
        truncated: ``links`` 를 읽을 때 상한에 걸렸는지. ``links`` 를 줬을 때만 쓴다.
        sibling: 미리 만든 :class:`_SiblingIndex`.
        orders: 이미 읽어 둔 ``{주문 id: 주문}``.

    Returns:
        ``(집 목록, 잘렸는지)``.
    """
    if links is None:
        links = _place_pending_links(db, display=display)
        truncated = len(links) == QUEUE_LINK_FETCH_LIMIT
    if not links:
        return [], False
    # 주문은 화면에 보여 줄 때만 쓴다. 세기만 할 때는 읽지 않는다.
    if orders is None:
        orders = _orders_by_id(db, links) if display else {}
    # 집 상한은 빠질 집을 다 빼고 나서 건다. 먼저 자르면 잘렸다는 사실이 가려진다.
    groups = _group_queue(links, orders, truncated=bool(truncated),
                          limit=QUEUE_LINK_FETCH_LIMIT, orders_loaded=display)
    # 발주확인이 끝난 상품주문이 취소된 집도 뺀다. ``links`` 에는 그 상품주문이 없어 따로 봐야 한다.
    # 그런 집에 발주확인을 보내면 네이버가 거절해 집 전체가 실패한다.
    blocked = (sibling.confirmed_claim_blocked if sibling is not None
               else _claim_blocked_group_keys(db, links, display=display))
    visible = [group for group in groups
               if not group["canceled"] and not group["claim_blocking"] and group["key"] not in blocked]
    return visible[:WORK_GROUP_LIMIT], bool(len(visible) > WORK_GROUP_LIMIT or truncated)


def _place_pending_links(db, *, display: bool) -> list[Any]:
    """발주확인이 아직인 연결 줄을 최근에 받아 온 순서로 읽는다.

    제대로 받아 온 줄만 읽는다. 발주확인은 되돌릴 수 없어, 원본이 덜 온 줄을 보낼 수 있는 집으로 올리면 안 된다.
    """
    return _fetch_links(
        db,
        ExternalOrderLink.channel == "NAVER",
        ExternalOrderLink.sync_status.in_(("COLLECTED", "LINKED")),
        _place_pending_clause(),
        display=display,
        order_by=(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc()),
        limit=QUEUE_LINK_FETCH_LIMIT,
    )


def _row_place_pending(row: Any) -> bool:
    """발주확인이 아직인 연결 줄인지. :func:`_place_pending_clause` 와 같은 조건을 Python 으로 본다.

    한 번 읽은 줄을 둘로 가를 때 쓴다. SQL 조건과 갈리면 거르는 단추의 숫자가 목록과 어긋난다.

    Args:
        row: 연결 줄(ORM 또는 :class:`_ThinLink`).
    """
    status = row.place_order_status
    return status is None or status not in CONFIRMED_PLACE_VALUES


def _work_source_links(db, *, display: bool) -> tuple[list[Any], bool]:
    """확인할 연결 줄과 발주확인이 아직인 연결 줄을 한 번에 읽는다.

    둘은 크게 겹치므로 조건을 OR 로 합쳐 읽고, 부르는 쪽이 Python 으로 가른다. 상한은 합친 것에 하나만 걸고,
    걸리면 양쪽 모두 덜 읽은 것으로 본다.

    Args:
        db: DB 세션.
        display: 목록에 보여 줄 값까지 읽는지(:func:`_fetch_links`).

    Returns:
        ``(연결 줄(최근 것부터), 상한에 걸렸는지)``.
    """

    rows = _fetch_links(
        db,
        ExternalOrderLink.channel == "NAVER",
        # 받아 오다 멈추거나 실패한 줄은 전체 내역 탭과 실패 띠에서 보여 준다.
        ExternalOrderLink.sync_status.in_(("COLLECTED", "LINKED")),
        or_(ExternalOrderLink.reviewed_at.is_(None), _place_pending_clause()),
        display=display,
        order_by=(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc()),
        limit=QUEUE_LINK_FETCH_LIMIT,
    )
    return rows, len(rows) == QUEUE_LINK_FETCH_LIMIT


def _work_groups(db, *, display: bool = True,
                 sort: str = "new") -> tuple[list[dict[str, Any]], bool]:
    """처리 탭의 집 목록. 확인할 집과 발주확인이 아직인 집을 집마다 한 줄로 합친다.

    메뉴 배지도 이 함수로 센다. ``display`` 를 끄면 보여 주기만 하는 값(제품 이름 · 고객 이름 · 금액)이 빠질 뿐,
    집과 그 수는 같다. 배지 · 탭 · 거르는 단추의 숫자가 같으려면 그래야 한다.

    Args:
        db: DB 세션.
        display: 목록에 보여 줄 값과 주문까지 읽는지. 세기만 하면 끈다.
        sort: 줄 세우는 차례(:data:`WORKBENCH_SORTS`).

    Returns:
        ``(집 목록, 잘렸는지)``.
    """
    with phase("wg_fetch"):
        source, truncated = _work_source_links(db, display=display)
    pending = [row for row in source if row.reviewed_at is None]
    place_links = [row for row in source if _row_place_pending(row)]
    # 같은 집의 상품주문과 주문은 여기서 한 번만 읽어 아래에서 함께 쓴다.
    order_nos = _source_order_nos(source)
    with phase("wg_sibling"):
        sibling = _build_sibling_index(db, order_nos, display=display, loaded=source)
    with phase("wg_orders"):
        orders = _attach_household_orders(db, sibling, source, display=display)
    # 상한보다 하나 더 받아야 넘쳤는지 알 수 있다. 자르는 일은 합친 뒤 :func:`_cut_groups` 가 한 번만 한다.
    with phase("wg_group_queue"):
        queue = _group_queue(pending, orders, truncated=truncated,
                             limit=WORK_GROUP_LIMIT + 1, orders_loaded=display)
    place_groups, place_truncated = _place_groups(
        db, display=display, links=place_links, truncated=truncated, sibling=sibling,
        orders=orders)
    groups = _merge_groups(queue, place_groups)
    with phase("wg_sibling_claims"):
        _mark_sibling_claims(db, pending, groups, display=display, sibling=sibling)
    with phase("wg_household"):
        _attach_household_counts(db, groups, display=display, sibling=sibling)
    _finish_rows(groups, sort)
    groups, capped = _cut_groups(groups)
    return groups, bool(truncated or place_truncated or capped)


def _merge_groups(queue: list[dict[str, Any]],
                  place_groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """확인할 집 뒤에 발주확인만 남은 집을 잇는다. 양쪽에 다 있는 집은 확인할 집의 값을 쓴다.

    다만 발주확인이 아직인지(``place_pending``)는 한쪽이라도 참이면 참이다. 확인할 집에는 확인할 상품주문만 들어 있어
    나머지 상품주문의 발주확인을 모른다.
    """
    merged = {group["key"]: dict(group, in_queue=True) for group in queue}
    for group in place_groups:
        seen = merged.get(group["key"])
        if seen is None:
            merged[group["key"]] = dict(group, in_queue=False)
        else:
            seen["place_pending"] = bool(seen["place_pending"] or group["place_pending"])
    return list(merged.values())


def _finish_rows(groups: list[dict[str, Any]], sort: str) -> None:
    """막을지 · 고를 수 있는지 · 무엇으로 보일지를 정하고 줄을 세운다.

    집 전체의 취소 · 반품과 상품주문 수가 붙은 뒤에 불러야 막힌 집을 열린 집으로 읽지 않는다.
    """
    with phase("wg_row_flags"):
        _attach_row_flags(groups)
    with phase("wg_row_view"):
        _attach_row_view(groups)
    with phase("wg_sort"):
        _sort_groups(groups, sort)


def _cut_groups(groups: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], bool]:
    """집 상한을 넘으면 앞에서부터 상한만큼만 남기고 기록을 남긴다. 둘째 값은 잘랐는지다.

    줄을 세운 뒤에 자른다. 먼저 자르면 발송기한이 급한 오래된 집이 목록에서 빠진다.
    """
    if len(groups) <= WORK_GROUP_LIMIT:
        return groups, False
    logger.warning("[NAVER] 처리 목록 캡 발동: %s집 중 %s집만 보여준다",
                   len(groups), WORK_GROUP_LIMIT)
    return groups[:WORK_GROUP_LIMIT], True
