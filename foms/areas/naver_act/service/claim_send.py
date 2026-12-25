"""취소 · 반품 접수 · 반품 거부 · 승인을 대기열에 넣고 누가 했는지 남긴다. 네이버는 워커만 부른다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_reasons import CANCEL_REASONS, RETURN_REASONS
from foms.areas.naver.service.link_summary import summarize_link_household
from foms.areas.naver_act.schemas.events import (
    CANCEL_APPROVE_EVENT_TYPE,
    RETURN_APPROVE_EVENT_TYPE,
    RETURN_REJECT_EVENT_TYPE,
)
from foms.areas.naver_act.service.saving import Refused
from foms.areas.naver_desk.service.claim_scope import naver_link
from foms.areas.naver_desk.service.state import household_fulfillment
from foms.core.auth import log_access
from foms.core.jobs import (
    enqueue_naver_cancel,
    enqueue_naver_cancel_approve,
    enqueue_naver_return,
    enqueue_naver_return_approve,
    enqueue_naver_return_reject,
)
from models import ExternalOrderLink, OrderEvent

__all__ = ["SEND_FAILED", "send_approval", "send_cancel", "send_reject", "send_return"]

#: 대기열에 못 넣었을 때 화면에 보이는 글.
SEND_FAILED = "작업 큐를 쓸 수 없습니다(REDIS_URL 미설정 또는 큐 장애). 지금은 판매자센터에서 처리하세요."


def _state_before(db: Session, link: ExternalOrderLink | None) -> dict[str, str]:
    """화면이 처리가 끝났는지 물을 때 견줄 지금 모습. 연결 줄이 없으면 모두 빈 글자다.

    대기열에 넣기 전에 불러야 한다. 넣은 뒤에 읽으면 워커가 그새 끝냈을 때 화면이 바뀐 것을 알아채지 못한다.
    """
    state = household_fulfillment(db, link) if link is not None else {}
    return {"rev": state.get("rev", ""), "err_at": state.get("last_error_at", ""), "sync_at": state.get("sync_at", "")}


def _need_queued(queued: bool) -> None:
    if not queued:
        raise Refused(SEND_FAILED, 503)


# ------------------------------------------------------------------ 상품을 골라서 보내는 일

def _only_chosen(ids: list[str] | None) -> dict[str, list[str]]:
    """대기열에 더 넘길 값. 고른 상품이 없으면 아무것도 넘기지 않고, 그러면 워커가 집 전체를 처리한다."""
    return {} if ids is None else {"product_order_ids": ids}


def _scope(ids: list[str] | None) -> dict[str, Any]:
    """답과 기록에 남길, 고른 상품과 처리한 범위."""
    return {"product_order_ids": ids, "scope": "household" if ids is None else "partial"}


def _chosen_note(ids: list[str] | None) -> str:
    return "" if ids is None else f" · 상품주문 {len(ids)}건 선택"


def send_cancel(db: Session, link: ExternalOrderLink | None, *, link_id: int, reason: str, detail: str,
                ids: list[str] | None, user_id: int | None) -> dict[str, Any]:
    """판매자가 하는 취소를 넣는다. 우리 주문은 건드리지 않는다.

    Args:
        ids: 직원이 고른 상품주문 번호. None 이면 집 전체다. 함께 취소할 추가 상품은 워커가 붙인다.

    Raises:
        Refused: 대기열에 넣지 못했을 때(503).
    """
    before = _state_before(db, link)
    _need_queued(enqueue_naver_cancel(link_id, reason, detail or None, user_id, **_only_chosen(ids)))
    log_access(
        f"네이버 취소 요청 (link {link_id}, {CANCEL_REASONS[reason]}){_chosen_note(ids)}",
        user_id,
        action="NAVER_INGEST_CANCEL_ENQUEUE",
        detail={"link_id": link_id, "reason": reason, "cancel_detail": detail, **_scope(ids)},
    )
    return {"link_id": link_id, "reason": reason, "queued": True, **before, **_scope(ids)}


def send_return(db: Session, link: ExternalOrderLink | None, *, link_id: int, reason: str, detail: str,
                approve: bool, ids: list[str] | None, user_id: int | None) -> dict[str, Any]:
    """판매자가 하는 반품 접수를 넣는다. ``approve`` 면 승인까지 해서 환불이 확정된다.

    승인은 돈이 나가는 일이라 접수와 다른 이름으로 남긴다. 그래야 누가 환불을 냈는지 찾을 수 있다.

    Raises:
        Refused: 대기열에 넣지 못했을 때(503).
    """
    before = _state_before(db, link)
    _need_queued(enqueue_naver_return(link_id, reason, detail or None, user_id, approve=approve, **_only_chosen(ids)))
    asked = "접수+승인" if approve else "접수"
    log_access(
        f"네이버 반품 {asked} 요청 (link {link_id}, {RETURN_REASONS[reason]}){_chosen_note(ids)}",
        user_id,
        action="NAVER_INGEST_RETURN_APPROVE_ENQUEUE" if approve else "NAVER_INGEST_RETURN_ENQUEUE",
        detail={"link_id": link_id, "reason": reason, "return_detail": detail, "approve": approve, **_scope(ids)},
    )
    return {"link_id": link_id, "reason": reason, "queued": True, "approve": approve, **before, **_scope(ids)}


# ------------------------------------------------------------------ 고객이 낸 요청에 답하는 일

def _house_before(db: Session, link_id: int) -> tuple[ExternalOrderLink, dict[str, str], dict[str, Any]]:
    """대기열에 넣기 전의 연결 줄 · 지금 모습 · 집 요약. 연결 줄이 없으면 받지 않는다."""
    link = naver_link(db, link_id)
    if link is None:
        raise Refused(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    return link, _state_before(db, link), summarize_link_household(db, link_id=link_id)


def _note_on_order(db: Session, link: ExternalOrderLink, event_type: str, house: dict[str, Any],
                   user_id: int | None, **more: str) -> None:
    """한 일을 붙어 있는 주문의 이력에 남기고 저장한다. 붙은 주문이 없으면 아무것도 하지 않는다.

    작업대를 열지 않는 담당자는 주문 이력에서만 이 일을 볼 수 있다.
    """
    if not link.order_id:
        return
    db.add(OrderEvent(
        order_id=int(link.order_id),
        event_type=event_type,
        payload={
            "link_id": int(link.id),
            **more,
            "external_order_no": house.get("external_order_no") or "",
            "product_order_count": int(house.get("product_order_count") or 0),
        },
        created_by_user_id=user_id,
    ))
    db.commit()


def _order_target(link: ExternalOrderLink) -> dict[str, Any]:
    """보안 기록이 가리킬 주문. 붙은 주문이 없으면 비운다."""
    order_id = int(link.order_id) if link.order_id else None
    return {"target_type": "order" if order_id else None, "target_id": order_id}


def send_reject(db: Session, *, link_id: int, reason: str, user_id: int | None) -> dict[str, Any]:
    """고객이 낸 반품 요청을 거부하는 일을 넣는다. ``reason`` 은 구매자에게 그대로 가는 문장이다.

    Raises:
        Refused: 연결 줄이 없거나(400) 대기열에 넣지 못했을 때(503).
    """
    link, before, house = _house_before(db, link_id)
    _need_queued(enqueue_naver_return_reject(link_id, reason, user_id))
    _note_on_order(db, link, RETURN_REJECT_EVENT_TYPE, house, user_id, reason=reason)
    log_access(
        f"네이버 반품 거부 요청 (link {link_id})",
        user_id,
        action="NAVER_INGEST_RETURN_REJECT_ENQUEUE",
        **_order_target(link),
        # 분쟁이 나면 원문이 필요하므로 보낸 문장을 그대로 남긴다.
        detail={"link_id": link_id, "reject_reason": reason},
    )
    return {"link_id": link_id, "queued": True, **before, "reason": reason}


def send_approval(db: Session, *, link_id: int, is_cancel: bool, user_id: int | None) -> dict[str, Any]:
    """고객이 낸 취소(``is_cancel``)나 반품 요청을 승인하는 일을 넣는다. 집 전체가 환불되고 되돌릴 수 없다.

    접수하면서 승인까지 한 반품과는 다른 이름으로 남겨, 나중에 둘을 가려 볼 수 있게 한다.

    Raises:
        Refused: 연결 줄이 없거나(400) 대기열에 넣지 못했을 때(503).
    """
    link, before, house = _house_before(db, link_id)
    enqueue = enqueue_naver_cancel_approve if is_cancel else enqueue_naver_return_approve
    _need_queued(enqueue(link_id, user_id))
    _note_on_order(db, link, CANCEL_APPROVE_EVENT_TYPE if is_cancel else RETURN_APPROVE_EVENT_TYPE, house, user_id)
    log_access(
        f"네이버 {'취소' if is_cancel else '반품'} 승인 요청 (link {link_id})",
        user_id,
        action="NAVER_INGEST_CANCEL_APPROVE_ENQUEUE" if is_cancel else "NAVER_INGEST_RETURN_APPROVE_ONLY_ENQUEUE",
        **_order_target(link),
        detail={"link_id": link_id, "external_order_no": house.get("external_order_no") or ""},
    )
    return {"link_id": link_id, "queued": True, **before}
