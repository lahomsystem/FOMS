"""모아 둔 연결 줄을 처리할 묶음으로 만든다."""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

from foms.areas.naver.service.claim_phase import extract_claim
from foms.areas.naver.service.claim_reasons import CLOSE_NOW_RELATIONS
from foms.areas.naver.service.claim_state import is_partial_canceled
from foms.areas.naver.service.household import is_place_pending
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver.service.promotion import is_promotable
from foms.areas.naver_desk.schemas.labels import PAGE_SIZE
from foms.areas.naver_desk.service.axis_views import place_view
from foms.areas.naver_desk.service.group_actions import (
    approval_view,
    cancel_view,
    dispatch_view,
    return_record_view,
    return_view,
    superseded_cancels,
)
from foms.areas.naver_desk.service.history_axes import household_claim_badge
from foms.areas.naver_desk.service.members import canceled_ours
from foms.areas.naver_desk.service.order_facts import order_has_spec_rows
from foms.services.datetime_kst import format_datetime_kst
from models import ExternalOrderLink


class _House(NamedTuple):
    """한 집의 연결 줄. ``shown`` 은 대표를 맨 앞에 둔 차례이고 ``summaries`` 는 그 차례의 원본 요약이다."""

    key: tuple
    members: list[ExternalOrderLink]
    lead: ExternalOrderLink
    shown: list[ExternalOrderLink]
    summaries: list[dict[str, Any]]


def group_queue(links: list[ExternalOrderLink], orders: dict,
                 *, truncated: bool, limit: Optional[int] = None,
                 orders_loaded: bool = True) -> list[dict[str, Any]]:
    """연결 줄을 한 집에 한 줄로 묶는다.

    네이버는 본품과 구성 옵션을 저마다 다른 상품주문으로 준다. 연결 줄마다 한 줄씩 보여 주면 같은 사람이 서너 번
    되풀이돼 몇 집이 밀렸는지 셀 수 없다. 집을 가르는 규칙은 주문을 만들 때와 같은 :func:`household_key` 다.
    규칙이 다르면 화면에서는 한 줄인데 주문은 두 건이 만들어진다.

    Args:
        links: 연결 줄. 최근에 받아 온 것이 앞이다.
        orders: ``{order_id: Order}``. 우리 주문의 이름을 먼저 보여 주려고 쓴다.
        truncated: 읽는 상한에 걸렸는지. 걸렸으면 마지막 집은 일부만 읽혔을 수 있어 뺀다.
        limit: 돌려줄 집 수의 상한(안 주면 :data:`PAGE_SIZE`). 하나 더 달라고 하면 넘쳤는지 알 수 있다.
        orders_loaded: ``orders`` 를 정말 읽었는지. 메뉴 배지는 주문을 읽지 않는다. 그때 규격이 없다고 하면 틀린 말이라
            ``spec_filled`` 는 ``None`` (모름), ``next_step`` 은 빈 글로 둔다.

    Returns:
        집 목록. 차례는 ``links`` 에서 처음 나온 차례다.
    """
    groups: dict[tuple, list[ExternalOrderLink]] = {}
    for link in links:
        groups.setdefault(household_key(link), []).append(link)
    keys = list(groups)
    if truncated and keys:
        keys.pop()
    return [_group_row(_house_of(key, groups[key]), orders, orders_loaded=orders_loaded)
            for key in keys[:(limit if limit is not None else PAGE_SIZE)]]


def _house_of(key: tuple, members: list[ExternalOrderLink]) -> _House:
    """집의 대표를 정하고 대표가 앞에 오게 세운다.

    대표는 금액이 가장 큰 줄이고, 같으면 먼저 들어온 줄이다. 0원 구성이 대표가 되면 길이 추가 옵션이 제목으로 보인다.
    원본을 푸는 일이 무거워 요약은 줄마다 한 번만 만든다.
    """
    summary_of = {row.id: summarize_snapshot(row.raw_snapshot) for row in members}
    lead = max(members, key=lambda row: (summary_of[row.id]["amount"] or 0, -row.id))
    shown = [lead, *(row for row in members if row.id != lead.id)]
    return _House(key, members, lead, shown, [summary_of[row.id] for row in shown])


def _group_row(house: _House, orders: dict, *, orders_loaded: bool) -> dict[str, Any]:
    """집 한 줄. 화면과 뒤의 함수들이 읽는 칸을 모두 담는다."""
    order = orders.get(int(house.lead.order_id or 0))
    return {
        **_lead_view(house, order),
        **_claim_view(house),
        **_place_view_of_house(house.members),
        **cancel_view(house.members),
        **dispatch_view(house.members),
        "promotable_count": sum(1 for row in house.members if is_promotable(row)),
        # 우리가 취소한 줄은 서버도 발주확인을 보내지 않으므로 세지 않는다.
        "place_pending_count": sum(1 for row in house.members
                                   if is_place_pending(row) and not canceled_ours(row)),
        **return_view(house.members),
        **approval_view(house.members),
        **return_record_view(house.members),
        "cancel_superseded": superseded_cancels(house.members),
        "promotable_lead_id": _promotable_lead_id(house),
        # 가장 이른 발송기한이다. 넘기면 네이버가 저절로 취소하므로 급한 집이 목록 아래로 내려가면 안 된다.
        # ISO 날짜 글자라 글자 차례가 날짜 차례와 같다.
        "shipping_due": min((summary["shipping_due"] for summary in house.summaries
                             if summary["shipping_due"]), default=""),
        **_next_step_view(house.lead, order, orders_loaded=orders_loaded),
        "link_ids": [row.id for row in house.members],
        "members": [
            {"id": row.id,
             "product": summary["product"],
             "place_confirmed": summary["place_confirmed"],
             "is_lead": row.id == house.lead.id}
            for row, summary in zip(house.shown, house.summaries)
        ],
    }


def _lead_view(house: _House, order: Any) -> dict[str, Any]:
    """대표 줄에서 온 이름 · 제품 · 번호 · 시각과 집의 상품주문 수."""
    lead, summary = house.lead, house.summaries[0]
    return {
        "id": lead.id,
        # 부르는 쪽이 이 집에 다른 값을 붙일 때 쓰는 열쇠다.
        "key": house.key,
        "external_id": lead.external_id,
        # 네이버 주문번호. ``order_id`` 는 우리 주문번호라 서로 다르다.
        "external_order_no": lead.external_order_no or "",
        # 이름 옆에 붙는 값이라 짧게 적는다. 길면 이름이 잘린다.
        "created_at": format_datetime_kst(lead.created_at, "%m-%d %H:%M"),
        # 줄을 세울 때만 쓴다. 위의 글자에는 연도가 없어 연말에 차례가 뒤집힌다.
        "created_sort": lead.created_at,
        "customer_name": (getattr(order, "customer_name", None)
                          or summary["customer_name"]),
        "product": summary["product"],
        "order_id": lead.order_id,
        "sync_status": lead.sync_status,
        "count": len(house.members),
        "extra_count": len(house.shown) - 1,
    }


def _claim_view(house: _House) -> dict[str, Any]:
    """집 전체를 모아 본 취소 · 반품 배지와 집을 막을지."""
    claim = household_claim_badge(
        [extract_claim(row.raw_snapshot or {}) for row in house.shown],
        fallback_label=next((summary["claim_label"] for summary in house.summaries
                             if summary["claim_label"]), ""))
    return {
        "claim_label": claim["claim_label"],
        "claim_code": claim["claim_code"],
        "claim_kind": claim["claim_kind"],
        # 우리가 일부만 취소한 줄은 집을 막지 않는다. 남은 줄은 발주확인과 발송을 이어 간다.
        "claim_blocking": any(summary["claim_blocking"]
                              for summary, row in zip(house.summaries, house.shown)
                              if not is_partial_canceled(row)),
        "claim_money_back": any(summary["claim_money_back"] for summary in house.summaries),
    }


def _place_view_of_house(members: list[ExternalOrderLink]) -> dict[str, Any]:
    """발주확인이 남았는지와 추가결제 · 재결제 관계.

    ``relation`` 은 배지에 쓰는 값이라 줄마다 다르면 추가결제를 먼저 적는다. ``close_now`` 는 발주확인 전에도 발송처리를
    열지를 정한다. 서버와 같은 상수를 쓰고 집의 모든 줄이 맞아야 한다. 하나만 맞아도 열면 새 주문 줄까지 발주확인
    없이 나간다.
    """
    return {
        "place_pending": any(not place_view(row)["confirmed"]
                             for row in members if not canceled_ours(row)),
        "relation": ("ADDON" if any((row.relation or "") == "ADDON" for row in members)
                     else next((row.relation for row in members
                                if (row.relation or "") == "REPAY"), "")),
        "close_now": all((row.relation or "").upper() in CLOSE_NOW_RELATIONS
                         for row in members),
    }


def _promotable_lead_id(house: _House) -> Optional[int]:
    """주문 만들기를 보낼 연결 줄. 아직 주문이 없는 줄 가운데 금액이 가장 큰 것이고, 없으면 ``None`` 이다.

    집의 대표에 이미 주문이 있으면 대표로 보내도 나머지 줄이 하나도 옮겨지지 않는다.
    """
    waiting = [(row, summary) for row, summary in zip(house.shown, house.summaries) if is_promotable(row)]
    if not waiting:
        return None
    return max(waiting, key=lambda pair: (pair[1]["amount"] or 0, -pair[0].id))[0].id


def _next_step_view(lead: ExternalOrderLink, order: Any, *, orders_loaded: bool) -> dict[str, Any]:
    """다음에 할 일과 규격을 적었는지. 주문을 읽지 않았으면 할 일은 빈 글, 규격은 ``None`` (모름)이다."""
    if not orders_loaded:
        return {"next_step": "", "spec_filled": None}
    filled = order_has_spec_rows(order)
    if not lead.order_id:
        step = "주문 만들기"
    else:
        step = "" if filled else "규격 입력"
    return {"next_step": step, "spec_filled": filled}
