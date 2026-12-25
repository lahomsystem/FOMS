"""네이버 주문을 있던 우리 주문에 붙이고, 붙인 것이나 새로 만든 주문을 되돌린다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.naver.service.attach import attach_link_to_order, detach_link_from_order, undo_created_order
from foms.areas.naver.service.extra_payments import ATTACHABLE_RELATIONS
from foms.areas.naver.service.link_summary import summarize_link_household
from foms.areas.naver.service.promotion import PromotionError
from foms.areas.naver.service.repay_marks import clear_repay_expected
from foms.areas.naver_act.schemas.events import ATTACH_EVENT_TYPE, DETACH_EVENT_TYPE
from foms.areas.naver_act.service.saving import saving
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.core.auth import log_access
from models import Order, OrderEvent

__all__ = ["attach_order", "detach_order", "made_its_order", "record_link_history", "undo_order_creation"]


def record_link_history(db: Session, *, order_id: int, link_id: int, event_type: str, relation: str,
                        summary: dict[str, Any], user_id: int | None) -> None:
    """붙이거나 되돌린 일을 주문 변경 이력에 한 줄 남긴다. 주문의 단계는 바꾸지 않는다.

    commit 은 부른 쪽이 한다. 따로 저장하면 붙었는데 이력이 없는 주문이 생길 수 있다.

    Args:
        link_id: 사람이 누른 연결 줄 번호.
        event_type: ``ATTACH_EVENT_TYPE`` 또는 ``DETACH_EVENT_TYPE``.
        relation: ``ADDON`` 또는 ``REPAY``.
        summary: 바꾸기 전에 :func:`summarize_link_household` 로 뽑은 집 요약.
    """
    db.add(OrderEvent(
        order_id=int(order_id),
        event_type=event_type,
        payload={
            "relation": relation,
            "link_id": int(link_id),
            "external_order_no": summary.get("external_order_no") or "",
            "product_order_count": int(summary.get("product_order_count") or 0),
            "amount_total": int(summary.get("amount_total") or 0),
        },
        created_by_user_id=user_id,
    ))


def attach_order(db: Session, *, link_id: int, order_id: int, relation: str, user_id: int | None) -> dict[str, Any]:
    """네이버 주문을 있던 우리 주문에 붙인다. 어떤 관계인지는 사람이 고른 대로 적는다.

    같은 단추를 두 번 누르면 두 번째는 바뀌는 것이 없어 주문 변경 이력에 남기지 않는다. 보안 기록에는
    누를 때마다 남는다. 붙으면 다시 결제를 기다리던 표시도 끈다.

    Raises:
        Refused: 붙일 수 없거나 저장하지 못했을 때(400).
    """
    with saving(db, "[NAVER] 기존 주문 연결 실패 link=%s order=%s: %s", link_id, order_id, known=(PromotionError,)):
        # 붙인 뒤에는 집의 범위와 관계가 달라지므로 요약을 먼저 뽑는다.
        history = summarize_link_household(db, link_id=link_id)
        attached, target_order_id, changed = attach_link_to_order(
            db, link_id=link_id, order_id=order_id, relation=relation, actor_user_id=user_id)
        if changed:
            record_link_history(db, order_id=target_order_id, link_id=link_id, event_type=ATTACH_EVENT_TYPE,
                                relation=relation, summary=history, user_id=user_id)
        target_order = db.get(Order, int(target_order_id))
        if target_order is not None:
            clear_repay_expected(target_order)
    log_access(
        f"네이버 수집분 기존 주문 연결 (link {link_id} → order {target_order_id}, {relation})",
        user_id,
        action="NAVER_INGEST_ATTACH_ORDER",
        target_type="order", target_id=target_order_id,
        detail={"link_id": link_id, "order_id": target_order_id,
                "relation": relation, "attached": attached},
    )
    return {"link_id": link_id, "order_id": target_order_id, "relation": relation, "attached": attached}


def made_its_order(db: Session, link_id: int) -> bool:
    """붙인 것이 아니라 새 주문을 만든 연결 줄인지 답한다."""
    head = _link_by_id(db, link_id)
    return bool(head is not None and head.order_id and str(head.relation or "NEW") == "NEW")


def detach_order(db: Session, *, link_id: int, user_id: int | None) -> dict[str, Any]:
    """있던 주문에 붙인 것을 되돌린다.

    Raises:
        Refused: 되돌릴 것이 없거나 저장하지 못했을 때(400).
    """
    with saving(db, "[NAVER] 연결 되돌리기 실패 link=%s: %s", link_id, known=(PromotionError,)):
        # 되돌리는 것은 붙인 줄뿐이라 요약도 붙인 줄만 센다.
        history = summarize_link_household(db, link_id=link_id, relations=ATTACHABLE_RELATIONS)
        detached, previous_order_id = detach_link_from_order(db, link_id=link_id, actor_user_id=user_id)
        if previous_order_id:
            record_link_history(db, order_id=previous_order_id, link_id=link_id, event_type=DETACH_EVENT_TYPE,
                                relation=history["relation"], summary=history, user_id=user_id)
    log_access(
        f"네이버 수집분 연결 되돌림 (link {link_id} ← order {previous_order_id})",
        user_id,
        action="NAVER_INGEST_DETACH_ORDER",
        target_type="order", target_id=previous_order_id,
        detail={"link_id": link_id, "order_id": previous_order_id, "detached": detached},
    )
    return {"link_id": link_id, "order_id": previous_order_id, "detached": detached}


def undo_order_creation(db: Session, *, link_id: int, note: str, user_id: int | None, is_admin: bool) -> dict[str, Any]:
    """새로 만든 주문을 휴지통에 보내고 연결 줄을 막 모은 때로 되돌린다.

    Raises:
        Refused: 되돌릴 수 없거나 저장하지 못했을 때(400).
    """
    with saving(db, "[NAVER] 주문 만들기 되돌리기 실패 link=%s: %s", link_id, known=(PromotionError,)):
        result = undo_created_order(db, link_id=link_id, actor_user_id=int(user_id or 0), is_admin=is_admin, note=note)
    log_access(
        f"네이버 주문 만들기 되돌림 (link {link_id} ← order {result['order_id']}, 휴지통)",
        user_id,
        action="NAVER_INGEST_UNDO_CREATE",
        target_type="order", target_id=result["order_id"],
        detail={"link_id": link_id, **result, "note": note},
    )
    return {"link_id": link_id, "order_id": result["order_id"],
            "detached": result["released"], "trashed": result["trashed"]}
