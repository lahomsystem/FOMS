"""전체 내역 한 쪽의 줄을 읽어 만든다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import func

from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver_desk.queries.counts import (
    _dispatch_pending_clause,
    _group_key_col,
    _history_group_key,
    _linked_order_trashed_clause,
    _place_pending_clause,
    _relation_clause,
)
from foms.areas.naver_desk.queries.history_scope import _apply_history_scope
from foms.areas.naver_desk.schemas.labels import PAGE_SIZE, VALID_STATUSES
from foms.areas.naver_desk.service.axis_views import _place_view
from foms.areas.naver_desk.service.history_axes import _history_member_axes
from foms.areas.naver_desk.service.history_rows import _history_group_row
from foms.areas.naver_desk.service.order_facts import _payment_summary
from foms.services.datetime_kst import format_datetime_kst
from models import ExternalOrderLink, Order


def _link_rows(db, *, status: Optional[str], page: int,
               place_pending: bool = False, dispatch_pending: bool = False,
               relation_filter: bool = False,
               find: str = "",
               mine_user_id: Optional[int] = None,
               mine_is_freelancer: bool = False) -> tuple[list[dict], int]:
    """수집 이력을 **한 집 = 한 줄**로 묶어 돌려준다(T14-H).

    페이지는 묶음(네이버 주문번호) 단위로 센다 — 상품주문 단위로 자르면 페이지 끝에서 한
    집의 일부만 보인다. 상태 필터는 **묶음 선정에만** 쓰고, 뽑힌 묶음의 상품주문은 상태와
    무관하게 전부 싣는다(2026-08-18 사용자 확정: "해당 줄이 하나라도 있으면 보이기" —
    문제가 어느 집에서 났는지 맥락까지 보여야 한다).

    상태 칸이 읽는 축 필드(관계·발주확인/발송 N/M·어긋남·실패·클레임·발송기한)는 **이미
    읽은 페이지 링크로만** 만든다 — 추가 쿼리 0. 행마다 도는 함수(``origin_facts`` ·
    ``find_ghost_orders`` · ``find_order_candidates``)는 여기서 부르지 않는다(계약 §8).

    Args:
        db: 요청 스코프 DB 세션.
        status: 수집 상태 필터(:data:`VALID_STATUSES`) 또는 ``None``.
        page: 1부터 세는 쪽 번호.
        place_pending: '발주확인 남음' 칩.
        dispatch_pending: '발송처리 남음' 칩(:func:`_dispatch_pending_clause`).
        relation_filter: '추가결제·재결제' 칩(:func:`_relation_clause`).
        find: 찾기 낱말(:func:`_history_find_clause`). 다른 필터와 **같은 규약**이다 —
            해당 링크가 하나라도 있는 집을 고르고, 뽑힌 집의 상품주문은 전부 싣는다.
            ``total`` 도 좁혀진 총계라 쪽수·"N주문" 이 찾은 결과와 어긋나지 않는다.
        mine_user_id: '내 담당만' 칩(:func:`_history_mine_clause`). ``find`` 와 같은 규약.
        mine_is_freelancer: 그 사용자가 프리랜서인지.

    Returns:
        ``(묶음 목록, 묶음 총 개수)``.
    """

    key_col = _group_key_col()

    key_query = (
        db.query(key_col, func.max(ExternalOrderLink.created_at).label("last_at"))
        .filter(ExternalOrderLink.channel == "NAVER")
    )
    if status in VALID_STATUSES:
        key_query = key_query.filter(ExternalOrderLink.sync_status == status)
        if status == "LINKED":
            # 칩 숫자(:func:`_status_group_counts`)와 같은 술어 — 휴지통 주문 집은 `주문 만듦` 이 아니다.
            key_query = key_query.filter(~_linked_order_trashed_clause())
    if place_pending:
        # 상태 필터와 같은 규약: "해당 링크가 하나라도 있는 집"을 고른다.
        key_query = key_query.filter(_place_pending_clause())
    if dispatch_pending:
        # 같은 규약 — 발송 기록이 아직 없는 링크가 하나라도 있으면 그 집을 고른다.
        key_query = key_query.filter(_dispatch_pending_clause())
    if relation_filter:
        key_query = key_query.filter(_relation_clause())
    key_query = _apply_history_scope(key_query, find=find, mine_user_id=mine_user_id,
                                     mine_is_freelancer=mine_is_freelancer)
    key_query = key_query.group_by(key_col)

    total = key_query.count()
    page_keys = [
        row[0] for row in key_query.order_by(func.max(ExternalOrderLink.created_at).desc(),
                                             key_col.desc())
        .offset((page - 1) * PAGE_SIZE)
        .limit(PAGE_SIZE)
        .all()
    ]
    if not page_keys:
        return ([], total)

    links = (
        db.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == "NAVER",
                key_col.in_(page_keys))  # perf-ok: 페이지 키 batch(최대 PAGE_SIZE)
        .order_by(ExternalOrderLink.created_at.desc(), ExternalOrderLink.id.desc())
        .all()
    )
    order_ids = [int(link.order_id) for link in links if link.order_id]
    orders = {}
    if order_ids:
        # N+1 금지 — 한 번에 당겨 dict 로 붙인다.
        orders = {
            order.id: order
            for order in db.query(Order).filter(Order.id.in_(order_ids)).all()
        }

    members: dict[str, list[dict]] = {}
    order_of_key: list[str] = []
    for link in links:
        order = orders.get(int(link.order_id)) if link.order_id else None
        # 주문이 아직 없는 수집분(COLLECTED)은 원본 스냅샷에서 표시값을 뽑는다 —
        # 사람이 무엇을 받았는지 보고 "주문 만들기"를 누를지 판단해야 하기 때문이다.
        summary = summarize_snapshot(link.raw_snapshot)
        key = _history_group_key(link)
        if key not in members:
            members[key] = []
            order_of_key.append(key)
        members[key].append({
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
            # 상태 칸이 쓰는 축 원재료(관계·클레임 단계·발송·실패·발송기한).
            # 화면은 멤버를 직접 안 읽는다 — 아래 집계의 재료다(계약 §2.1).
            **_history_member_axes(link, summary),
            "_order": order,
        })

    rows = [_history_group_row(members[key]) for key in order_of_key]
    return (rows, total)
