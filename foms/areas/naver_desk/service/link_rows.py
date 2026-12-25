"""전체 내역 한 쪽의 줄을 읽어 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver_desk.queries.counts import _group_key_col, _history_group_key
from foms.areas.naver_desk.queries.history_page import (
    _history_page_keys,
    _links_of_keys,
    _orders_of_links,
)
from foms.areas.naver_desk.service.axis_views import _place_view
from foms.areas.naver_desk.service.history_axes import _history_member_axes
from foms.areas.naver_desk.service.history_rows import _history_group_row
from foms.areas.naver_desk.service.order_facts import _payment_summary
from foms.services.datetime_kst import format_datetime_kst
from models import ExternalOrderLink, Order


def _history_member(link: ExternalOrderLink, order: Optional[Order]) -> dict[str, Any]:
    """연결 줄 하나를 집 한 줄의 재료로 편다.

    아직 주문이 없는 수집분은 네이버 원본에서 표시할 값을 뽑는다. 사람이 무엇을 받았는지
    보고 주문을 만들지 정해야 하기 때문이다.
    """
    summary = summarize_snapshot(link.raw_snapshot)
    return {
        "id": link.id,
        "external_id": link.external_id,
        "external_order_no": link.external_order_no,
        "sync_status": link.sync_status,
        "failure_reason": link.failure_reason,
        "created_at": format_datetime_kst(link.created_at),
        "order_id": link.order_id,
        "customer_name": getattr(order, "customer_name", None) or summary["customer_name"],
        "product": getattr(order, "product", None) or summary["product"],
        "options": summary["options"],
        "quantity": summary["quantity"],
        "amount": summary["amount"],
        "order_date": summary["order_date"],
        "payment": _payment_summary(link.raw_snapshot),
        "claim_label": summary["claim_label"],
        "claim_blocking": summary["claim_blocking"],
        "claim_money_back": summary["claim_money_back"],
        "place_confirmed": _place_view(link)["confirmed"],
        "place_label": _place_view(link)["label"],
        # 상태 칸의 재료다. 화면은 연결 줄의 이 값을 바로 읽지 않는다.
        **_history_member_axes(link, summary),
        "_order": order,
    }


def _members_by_house(links: list[ExternalOrderLink],
                      orders: dict[int, Order]) -> list[list[dict[str, Any]]]:
    """연결 줄을 집별로 묶는다. 집의 차례는 연결 줄에서 처음 나온 차례다."""
    houses: dict[str, list[dict[str, Any]]] = {}
    for link in links:
        order = orders.get(int(link.order_id)) if link.order_id else None
        houses.setdefault(_history_group_key(link), []).append(_history_member(link, order))
    return list(houses.values())


def _link_rows(db, *, status: Optional[str], page: int,
               place_pending: bool = False, dispatch_pending: bool = False,
               relation_filter: bool = False,
               find: str = "",
               mine_user_id: Optional[int] = None,
               mine_is_freelancer: bool = False) -> tuple[list[dict], int]:
    """수집 이력을 한 집에 한 줄로 묶어 돌려준다.

    걸러 보기는 집을 고를 때만 쓴다. 고른 집의 상품주문은 상태와 상관없이 전부 싣는다.
    어느 집에서 문제가 났는지 앞뒤 사정까지 보여야 하기 때문이다.

    상태 칸의 값은 이미 읽은 연결 줄로만 만든다. 줄마다 DB 를 더 읽지 않는다.

    Args:
        db: 요청 하나 동안 쓰는 DB 세션.
        status: 수집 상태 걸러 보기 또는 ``None``.
        page: 1부터 세는 쪽 번호.
        place_pending: '발주확인 남음' 단추.
        dispatch_pending: '발송처리 남음' 단추.
        relation_filter: '추가결제 · 재결제' 단추.
        find: 찾는 말.
        mine_user_id: '내 담당만' 단추를 누른 사람.
        mine_is_freelancer: 그 사람이 프리랜서인지.

    Returns:
        ``(집 줄 목록, 걸러 낸 집의 총수)``.
    """
    key_col = _group_key_col()
    page_keys, total = _history_page_keys(
        db, key_col, page=page, status=status, place_pending=place_pending,
        dispatch_pending=dispatch_pending, relation_filter=relation_filter, find=find,
        mine_user_id=mine_user_id, mine_is_freelancer=mine_is_freelancer)
    if not page_keys:
        return ([], total)
    links = _links_of_keys(db, key_col, page_keys)
    houses = _members_by_house(links, _orders_of_links(db, links))
    return ([_history_group_row(members) for members in houses], total)
