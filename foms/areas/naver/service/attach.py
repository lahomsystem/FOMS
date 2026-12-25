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
    _erase_extra_payments,
    _record_extra_payments,
    _stamp_link_marker,
)
from foms.areas.naver.service.link_summary import _group_siblings_for_attach
from foms.areas.naver.service.promotion import PromotionError
from foms.areas.naver.service.repay_marks import DISCARDABLE_STATUSES, read_repay_expected, stage_label
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.soft_delete import soft_delete_order
from foms.services.orders.state_axes import read_deleted
from models import ExternalOrderLink, Order

logger = logging.getLogger(__name__)


def attach_link_to_order(session: Session, *, link_id: int, order_id: int,
                         relation: str, actor_user_id: Optional[int] = None,
                         now: Optional[datetime] = None) -> tuple[int, int, bool]:
    """수집분을 **기존 주문에 붙인다** — 새 주문을 만들지 않는다 (T16-E).

    차액 결제(ADDON)와 취소 후 재결제(REPAY)가 여기로 온다. 둘 다 새 집이 아니라 이미 있는
    집의 후속이라, 주문을 하나 더 만들면 같은 고객의 시공 건이 둘로 갈린다.

    묶음(집) 단위로 붙인다 — 네이버는 본품과 구성 옵션을 각각 다른 상품주문으로 주므로
    한 건만 붙이면 나머지가 미아가 된다(:func:`_group_siblings` 와 같은 규칙).

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        link_id: 기준 수집 링크 id.
        order_id: 붙일 기존 FOMS 주문 id.
        relation: ``ADDON`` 또는 ``REPAY``.

    Returns:
        ``(붙인 링크 수, 주문 id, 실제로 바뀌었는가)``.

        세 번째 값이 ``False`` = **같은 주문에 같은 관계로 이미 붙어 있었다**(같은 버튼을
        두 번 누른 경우). 금액 기록은 원래 멱등이라 결과가 같지만, 호출자가 주문 변경
        이력에 줄을 더 쌓지 않도록 이 사실을 알려 준다(2026-08-25 정책).

    Raises:
        PromotionError: 관계값·링크·주문이 잘못됐거나, 취소·반품 건을 ADDON 으로 붙이려 할 때,
            또는 이미 **다른** 주문에 붙어 있을 때.
    """
    if relation not in ATTACHABLE_RELATIONS:
        raise PromotionError(f"붙일 수 없는 관계입니다 ({relation}).")

    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )
    if link is None:
        raise PromotionError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")

    order = session.get(Order, int(order_id))
    if order is None or order.deleted_at is not None or order.status == "DELETED":
        raise PromotionError(f"붙일 주문을 찾을 수 없습니다 (order {order_id}).")

    siblings = _group_siblings_for_attach(session, link)
    # 네이버 돈이 **처음** 붙는 주문이면, 지금 예약금은 전부 네이버 아닌 돈이다. 그 값을
    # 새겨 두지 않으면 도크가 "네이버 결제액 = 예약금 정답"이라 말해, ERP 에서 직접 받은
    # 예약금이 안내에서 통째로 사라진다(2026-09-03 주문 #5112 실사례: 100,000원 증발).
    first_naver_money = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.order_id == int(order_id),
                ExternalOrderLink.channel == CHANNEL)
        .first()
        is None
    )
    # 취소·반품 건은 추가결제로 붙이지 않는다 — 재결제(REPAY)는 원 주문이 취소된 경우라 허용.
    if relation == "ADDON":
        blocked = [row for row in siblings if extract_claim(row.raw_snapshot or {})["blocking"]]
        if blocked:
            claim = extract_claim(blocked[0].raw_snapshot or {})
            raise PromotionError(
                f"네이버에서 취소·반품이 진행 중인 주문입니다 ({claim['label']}). "
                "추가결제로 붙일 수 없습니다."
            )

    # 휴지통 주문에 묶인 링크는 **풀어서** 옮긴다(2026-11-12 운영 #6098 정광호). 추가결제를
    # 잘못 "주문 만들기" 한 뒤 그 주문을 휴지통에 넣으면 링크가 접힌 주문을 계속 가리켜,
    # 되돌리기(NEW 는 거절)도 붙이기(다른 주문 거절)도 못 하는 막다른 길이었다. 풀어 주는
    # 것은 **NEW(그 링크로 만든 주문)** 뿐이다 — ADDON·REPAY 는 옛 주문에 결제 기록이 남아
    # 있어 되돌리기(/detach)로 걷어내야 한다. 살아 있는 주문에 붙은 링크는 지금처럼 막는다.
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

    attached = 0
    changed = False
    for row in siblings:
        # 이 줄이 실제로 무엇을 바꾸는지 **쓰기 전에** 본다 — 같은 버튼을 두 번 눌렀을 때
        # 호출자가 이력에 줄을 더 쌓지 않게 하는 근거다.
        if (row.order_id is None or int(row.order_id) != int(order_id)
                or str(row.relation or "") != relation
                or str(row.sync_status or "") != "LINKED"
                or row.failure_reason):
            changed = True
        row.order_id = int(order_id)
        row.relation = relation
        row.sync_status = "LINKED"
        row.failure_reason = None
        attached += 1
    session.flush()
    stamped = _stamp_link_marker(order)
    # 금액은 **기록만** 한다 — 출고가·잔금 계산식은 그대로다(T16-F).
    # 기록 자체는 REV-00 mutation 계약(row lock·version bump·receipt)을 탄다.
    recorded = _record_extra_payments(session, order_id=int(order_id), links=siblings,
                                      relation=relation, actor_user_id=actor_user_id,
                                      now=now or now_utc_naive(),
                                      stamp_base=first_naver_money)
    logger.info("[NAVER] 수집분 기존 주문 연결 link=%s(+%d) order=%s relation=%s 결제기록 %d건"
                " 휴지통 주문에서 풀림=%s",
                link_id, attached - 1, order_id, relation, recorded, sorted(released))
    # 도크 게이트 켜기·금액 기록도 '바뀜'이다 — 링크 행이 그대로여도 주문 쪽이 움직였으면
    # 이력에 남을 값이 있다.
    return (attached, int(order_id), bool(changed or recorded or stamped))


def detach_link_from_order(session: Session, *, link_id: int,
                           actor_user_id: Optional[int] = None) -> tuple[int, Optional[int]]:
    """붙이기를 되돌린다 (T16-E) — 사람이 관계를 잘못 골랐을 때.

    ``NEW`` 로 만든 주문(승격)은 되돌리지 않는다. 그건 주문 삭제 문제라 이 경로의 일이 아니다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        link_id: 기준 수집 링크 id.

    Returns:
        ``(되돌린 링크 수, 원래 붙어 있던 주문 id)``.

    Raises:
        PromotionError: 링크가 없거나, 붙이기로 연결된 건이 아닐 때.
    """
    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )
    if link is None:
        raise PromotionError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    if link.relation not in ATTACHABLE_RELATIONS:
        raise PromotionError("붙이기로 연결된 건이 아닙니다(주문 생성분은 되돌릴 수 없습니다).")

    previous_order_id = int(link.order_id) if link.order_id else None
    siblings = [row for row in _group_siblings_for_attach(session, link)
                if row.relation in ATTACHABLE_RELATIONS]
    # 붙일 때 남긴 결제 기록도 함께 걷어낸다 — 안 지우면 되돌린 금액이 주문에 남는다(T16-F).
    _erase_extra_payments(session, order_id=previous_order_id, links=siblings,
                          actor_user_id=actor_user_id)
    for row in siblings:
        row.order_id = None
        row.relation = "NEW"
        row.sync_status = "COLLECTED"
    session.flush()
    logger.info("[NAVER] 붙이기 되돌림 link=%s(+%d) order=%s",
                link_id, len(siblings) - 1, previous_order_id)
    return (len(siblings), previous_order_id)


def undo_created_order(session: Session, *, link_id: int, actor_user_id: int,
                       is_admin: bool, note: str = "",
                       now: Optional[datetime] = None) -> dict[str, Any]:
    """**주문 만들기를 되돌린다** — 추가결제·재결제를 새 주문으로 잘못 만든 경우 (2026-11-12).

    운영 #6098(정광호): 추가결제 수집분으로 "주문 만들기" 를 눌러 버렸다. 되돌리기는 NEW 를
    거절했고, 주문을 지워도 링크가 접힌 주문을 계속 가리켜 기존 주문(#6020)에 붙일 길이
    없었다. 이 함수가 한 번에 정리한다: 집의 링크를 **수집 직후 상태**로 돌리고, 그 링크로
    만든 주문은 **휴지통**으로 보낸다(soft delete — 휴지통에서 되살릴 수 있다).

    잠그는 조건(유령 주문 접기 :func:`ghost_orders.judge_discard` 와 같은 문턱):

    * 그 주문에 **다른 네이버 결제**(이 집 밖의 링크)가 붙어 있으면 거절 — 주문을 지우면
      그 결제가 미아가 된다.
    * 접수(``RECEIVED``) 이후 단계면 **관리자 + 사유 한 줄**이 있어야 한다 — 실측·도면
      이력이 붙은 주문을 조용히 지우지 않는다.
    * 사람이 켠 **재결제 예정** 표시가 있는 주문은 거절 — 재결제를 기다리는 주문이다.
    * 주문이 이미 휴지통이면 지우지 않고 링크만 푼다(멱등).

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        link_id: 기준 수집 링크 id.
        actor_user_id: 누른 사람(휴지통 기록).
        is_admin: 관리자인가(접수 이후 단계 문턱).
        note: 사람이 적은 사유(접수 이후 단계에서 필수).

    Returns:
        ``{"order_id", "released", "trashed", "stage"}`` — ``trashed`` 는 이번에
        휴지통으로 보냈는가(이미 휴지통이었으면 False).

    Raises:
        PromotionError: 링크·주문이 없거나, NEW 가 아니거나, 위 잠금 조건에 걸릴 때.
    """
    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )
    if link is None:
        raise PromotionError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    if not link.order_id or str(link.relation or "NEW") != "NEW":
        raise PromotionError("주문 만들기로 생긴 건이 아닙니다.")
    order_id = int(link.order_id)
    # 주문 행을 **먼저** 잠그고 새로 읽는다 — 아래 판정(다른 결제 수·단계)과 휴지통 사이에
    # 다른 창이 같은 주문에 추가결제를 붙이면 살아 있는 결제가 휴지통 주문에 남는다.
    order = (session.query(Order).filter(Order.id == order_id)
             .populate_existing().with_for_update().first())
    if order is None:
        raise PromotionError(f"주문을 찾을 수 없습니다 (order {order_id}).")
    if read_deleted(order) != "DELETED" and read_repay_expected(order):
        raise PromotionError(
            f"주문 #{order_id} 은 재결제 예정으로 표시돼 있습니다 — 표시를 풀고 다시 누르세요."
        )

    siblings = [row for row in _group_siblings_for_attach(session, link)
                if row.order_id and int(row.order_id) == order_id]
    sibling_ids = {int(row.id) for row in siblings}
    others = (
        session.query(ExternalOrderLink.id)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.order_id == order_id,
                ExternalOrderLink.id.notin_(sibling_ids))
        .count()
    )
    if others:
        raise PromotionError(
            f"주문 #{order_id} 에는 다른 네이버 결제 {others}건도 붙어 있습니다. "
            "주문을 지우면 그 결제가 갈 곳을 잃습니다 — 주문 화면에서 정리하세요."
        )

    already_trashed = read_deleted(order) == "DELETED"
    status = str(order.status or "")
    note = (note or "").strip()[:500]
    if not already_trashed and status not in DISCARDABLE_STATUSES:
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

    for row in siblings:
        row.order_id = None
        row.relation = "NEW"
        row.sync_status = "COLLECTED"
        row.failure_reason = None
    session.flush()

    trashed = False
    if not already_trashed:
        reason = "네이버 추가결제·재결제를 새 주문으로 잘못 만듦 — 주문 만들기 되돌림"
        if note:
            reason = f"{reason} ({note})"
        soft_delete_order(session, order_id=order_id, actor_user_id=int(actor_user_id or 0),
                          reason=reason, now=now)
        trashed = True
    logger.info("[NAVER] 주문 만들기 되돌림 link=%s(+%d) order=%s 휴지통=%s",
                link_id, len(siblings) - 1, order_id, trashed)
    return {"order_id": order_id, "released": len(siblings), "trashed": trashed,
            "stage": status}
