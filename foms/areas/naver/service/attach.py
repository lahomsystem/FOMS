"""네이버 주문을 우리 주문에 붙이고 뗀다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_phase import extract_claim
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.extra_payments import (
    ATTACHABLE_RELATIONS,
    erase_extra_payments,
    record_extra_payments,
    stamp_link_marker,
)
from foms.areas.naver.service.link_summary import group_siblings_for_attach
from foms.areas.naver.service.promotion import PromotionError
from foms.areas.naver.service.repay_marks import DISCARDABLE_STATUSES, read_repay_expected, stage_label
from foms.core.order_doc import lock_order_row
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.soft_delete import soft_delete_order
from foms.services.orders.state_axes import read_deleted
from models import ExternalOrderLink, Order

logger = logging.getLogger("foms.services.integrations.naver_commerce.promotion")


def _find_link(session: Session, link_id: int) -> ExternalOrderLink:
    """연결 줄을 찾는다.

    Raises:
        PromotionError: 그 번호의 연결 줄이 없을 때.
    """
    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )
    if link is None:
        raise PromotionError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    return link


def _lock_live_order(session: Session, order_id: int) -> Order:
    """붙일 주문을 잠그고 읽는다. 없거나 지운 주문이면 막는다.

    다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 것을 옛 문서로 덮어쓴다.
    """
    order = lock_order_row(session, int(order_id))
    if order is None or order.deleted_at is not None or order.status == "DELETED":
        raise PromotionError(f"붙일 주문을 찾을 수 없습니다 (order {order_id}).")
    return order


def _has_no_naver_money(session: Session, order_id: int) -> bool:
    """네이버 결제가 아직 하나도 붙지 않은 주문인가."""
    return (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.order_id == int(order_id),
                ExternalOrderLink.channel == CHANNEL)
        .first()
        is None
    )


def _refuse_claimed_addon(siblings: list[ExternalOrderLink]) -> None:
    """취소 · 반품이 진행 중인 결제는 추가결제로 붙이지 못하게 막는다."""
    blocked = [row for row in siblings if extract_claim(row.raw_snapshot or {})["blocking"]]
    if blocked:
        claim = extract_claim(blocked[0].raw_snapshot or {})
        raise PromotionError(
            f"네이버에서 취소·반품이 진행 중인 주문입니다 ({claim['label']}). "
            "추가결제로 붙일 수 없습니다."
        )


def _trashed_orders_to_release(session: Session, siblings: list[ExternalOrderLink],
                               order_id: int) -> set[int]:
    """다른 주문에 붙어 있는 줄 가운데 풀어서 옮겨도 되는 주문 번호를 모은다.

    휴지통 주문에 묶인 ``NEW`` 줄만 풀어 준다. 추가결제 · 재결제 줄은 옛 주문에 결제 기록이 남아 있어
    붙이기 되돌리기로 걷어내야 한다.

    Raises:
        PromotionError: 살아 있는 다른 주문에 붙어 있거나, 풀 수 없는 관계일 때.
    """
    released: set[int] = set()
    for row in siblings:
        if row.order_id and int(row.order_id) != int(order_id):
            held_by = session.get(Order, int(row.order_id))
            if (held_by is not None and read_deleted(held_by) != "DELETED") \
                    or str(row.relation or "NEW") != "NEW":
                raise PromotionError(
                    f"이미 다른 주문(#{row.order_id})에 붙어 있습니다. 먼저 되돌린 뒤 다시 붙이세요."
                )
            released.add(int(row.order_id))
    return released


def _is_attached_as(row: ExternalOrderLink, order_id: int, relation: str) -> bool:
    """이 줄이 이미 같은 주문에 같은 관계로 탈 없이 붙어 있는가."""
    return (row.order_id is not None and int(row.order_id) == int(order_id)
            and str(row.relation or "") == relation
            and str(row.sync_status or "") == "LINKED"
            and not row.failure_reason)


def _tie_to_order(siblings: list[ExternalOrderLink], order_id: int, relation: str) -> bool:
    """연결 줄을 주문에 붙이고, 하나라도 바뀌었는지 알려 준다."""
    changed = False
    for row in siblings:
        if not _is_attached_as(row, order_id, relation):
            changed = True
        row.order_id = int(order_id)
        row.relation = relation
        row.sync_status = "LINKED"
        row.failure_reason = None
    return changed


def attach_link_to_order(session: Session, *, link_id: int, order_id: int,
                         relation: str, actor_user_id: Optional[int] = None,
                         now: Optional[datetime] = None) -> tuple[int, int, bool]:
    """추가결제나 재결제를 기존 주문에 붙인다. 한 집의 상품주문을 함께 붙이고 commit 은 부른 쪽이 한다.

    Args:
        relation: ``ADDON`` (추가결제) 또는 ``REPAY`` (재결제).

    Returns:
        ``(붙인 줄 수, 주문 번호, 실제로 바뀌었는가)``. 같은 버튼을 두 번 누르면 셋째 값이 ``False`` 다.

    Raises:
        PromotionError: 관계 · 연결 줄 · 주문이 잘못됐거나 붙일 수 없는 상태일 때.
    """
    if relation not in ATTACHABLE_RELATIONS:
        raise PromotionError(f"붙일 수 없는 관계입니다 ({relation}).")
    link = _find_link(session, link_id)
    order = _lock_live_order(session, order_id)
    siblings = group_siblings_for_attach(session, link)
    # 줄을 붙이기 전에 센다. 처음 붙는 주문이면 지금 예약금은 네이버 밖에서 받은 돈이라 따로 적어 둔다.
    first_naver_money = _has_no_naver_money(session, order_id)
    if relation == "ADDON":
        _refuse_claimed_addon(siblings)
    released = _trashed_orders_to_release(session, siblings, order_id)
    changed = _tie_to_order(siblings, order_id, relation)
    session.flush()
    stamped = stamp_link_marker(order)
    recorded = record_extra_payments(session, order_id=int(order_id), links=siblings,
                                      relation=relation, actor_user_id=actor_user_id,
                                      now=now or now_utc_naive(),
                                      stamp_base=first_naver_money)
    logger.info("[NAVER] 수집분 기존 주문 연결 link=%s(+%d) order=%s relation=%s 결제기록 %d건"
                " 휴지통 주문에서 풀림=%s",
                link_id, len(siblings) - 1, order_id, relation, recorded, sorted(released))
    return (len(siblings), int(order_id), bool(changed or recorded or stamped))


def detach_link_from_order(session: Session, *, link_id: int,
                           actor_user_id: Optional[int] = None) -> tuple[int, Optional[int]]:
    """붙이기를 되돌린다. 주문 만들기로 생긴 줄은 되돌리지 않는다. commit 은 부른 쪽이 한다.

    Returns:
        ``(되돌린 줄 수, 원래 붙어 있던 주문 번호)``.

    Raises:
        PromotionError: 연결 줄이 없거나, 붙이기로 연결된 줄이 아닐 때.
    """
    link = _find_link(session, link_id)
    if link.relation not in ATTACHABLE_RELATIONS:
        raise PromotionError("붙이기로 연결된 건이 아닙니다(주문 생성분은 되돌릴 수 없습니다).")

    previous_order_id = int(link.order_id) if link.order_id else None
    siblings = [row for row in group_siblings_for_attach(session, link)
                if row.relation in ATTACHABLE_RELATIONS]
    # 붙일 때 남긴 결제 기록도 걷어낸다. 남겨 두면 되돌린 금액이 주문에 그대로 있다.
    erase_extra_payments(session, order_id=previous_order_id, links=siblings,
                          actor_user_id=actor_user_id)
    for row in siblings:
        row.order_id = None
        row.relation = "NEW"
        row.sync_status = "COLLECTED"
    session.flush()
    logger.info("[NAVER] 붙이기 되돌림 link=%s(+%d) order=%s",
                link_id, len(siblings) - 1, previous_order_id)
    return (len(siblings), previous_order_id)


def _lock_created_order(session: Session, link: ExternalOrderLink) -> Order:
    """이 연결 줄로 만든 주문을 잠그고 새로 읽는다.

    판정하고 휴지통에 넣는 사이에 다른 창이 추가결제를 붙이면, 살아 있는 결제가 휴지통 주문에 남는다.

    Raises:
        PromotionError: 주문 만들기로 생긴 줄이 아니거나, 주문이 없거나, 재결제를 기다리는 주문일 때.
    """
    if not link.order_id or str(link.relation or "NEW") != "NEW":
        raise PromotionError("주문 만들기로 생긴 건이 아닙니다.")
    order_id = int(link.order_id)
    order = (session.query(Order).filter(Order.id == order_id)
             .populate_existing().with_for_update().first())
    if order is None:
        raise PromotionError(f"주문을 찾을 수 없습니다 (order {order_id}).")
    if read_deleted(order) != "DELETED" and read_repay_expected(order):
        raise PromotionError(
            f"주문 #{order_id} 은 재결제 예정으로 표시돼 있습니다 — 표시를 풀고 다시 누르세요."
        )
    return order


def _refuse_other_payments(session: Session, order_id: int,
                           siblings: list[ExternalOrderLink]) -> None:
    """이 집 말고 다른 네이버 결제도 붙어 있으면 막는다. 주문을 지우면 그 결제가 갈 곳을 잃는다."""
    others = (
        session.query(ExternalOrderLink.id)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.order_id == order_id,
                ExternalOrderLink.id.notin_({int(row.id) for row in siblings}))
        .count()
    )
    if others:
        raise PromotionError(
            f"주문 #{order_id} 에는 다른 네이버 결제 {others}건도 붙어 있습니다. "
            "주문을 지우면 그 결제가 갈 곳을 잃습니다 — 주문 화면에서 정리하세요."
        )


def _refuse_late_stage(order_id: int, status: str, is_admin: bool, note: str) -> None:
    """접수 뒤 단계의 주문은 관리자가 사유를 적어야만 되돌리게 한다."""
    if status in DISCARDABLE_STATUSES:
        return
    if not is_admin:
        raise PromotionError(
            f"주문 #{order_id} 이 {stage_label(status)} 단계라 이력이 붙어 있습니다 — "
            "관리자만 사유를 적고 되돌릴 수 있습니다."
        )
    if not note:
        raise PromotionError(
            "왜 되돌리는지 한 줄 적어 주세요 — 접수 이후 단계라 실측·도면 기록이 "
            "함께 휴지통으로 갑니다."
        )


def _release_links(siblings: list[ExternalOrderLink]) -> None:
    """연결 줄을 막 모았을 때의 상태로 돌린다."""
    for row in siblings:
        row.order_id = None
        row.relation = "NEW"
        row.sync_status = "COLLECTED"
        row.failure_reason = None


def undo_created_order(session: Session, *, link_id: int, actor_user_id: int,
                       is_admin: bool, note: str = "",
                       now: Optional[datetime] = None) -> dict[str, Any]:
    """잘못 만든 주문을 되돌린다. 연결 줄은 풀고 주문은 휴지통에 넣는다. commit 은 부른 쪽이 한다.

    이미 휴지통에 있는 주문이면 연결 줄만 푼다.

    Args:
        is_admin: 관리자인가. 접수 뒤 단계의 주문은 관리자만 되돌린다.
        note: 되돌리는 사유. 접수 뒤 단계에서는 꼭 있어야 한다.

    Returns:
        ``{"order_id", "released", "trashed", "stage"}``. ``trashed`` 는 이번에 휴지통에 넣었는가.

    Raises:
        PromotionError: 연결 줄이나 주문이 없거나, 되돌릴 수 없는 주문일 때.
    """
    link = _find_link(session, link_id)
    order = _lock_created_order(session, link)
    order_id = int(order.id)
    siblings = [row for row in group_siblings_for_attach(session, link)
                if row.order_id and int(row.order_id) == order_id]
    _refuse_other_payments(session, order_id, siblings)

    trashed = read_deleted(order) != "DELETED"
    status = str(order.status or "")
    note = (note or "").strip()[:500]
    if trashed:
        _refuse_late_stage(order_id, status, is_admin, note)
    _release_links(siblings)
    session.flush()
    if trashed:
        reason = "네이버 추가결제·재결제를 새 주문으로 잘못 만듦 — 주문 만들기 되돌림"
        soft_delete_order(session, order_id=order_id, actor_user_id=int(actor_user_id or 0),
                          reason=f"{reason} ({note})" if note else reason, now=now)
    logger.info("[NAVER] 주문 만들기 되돌림 link=%s(+%d) order=%s 휴지통=%s",
                link_id, len(siblings) - 1, order_id, trashed)
    return {"order_id": order_id, "released": len(siblings), "trashed": trashed,
            "stage": status}
