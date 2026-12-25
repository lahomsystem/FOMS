"""다시 결제한 네이버 주문을 정리한다. 있던 주문에 붙이거나, 있던 주문을 휴지통에 보낸다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.naver.service.link_summary import summarize_link_household
from foms.areas.naver.service.order_candidates import find_order_candidates
from foms.areas.naver.service.promotion import PromotionError
from foms.areas.naver.service.repay_reconcile import ReconcileError, deposit_guidance, run_gate, run_reconcile
from foms.areas.naver_act.schemas.events import ATTACH_EVENT_TYPE
from foms.areas.naver_act.service.links import record_link_history
from foms.areas.naver_act.service.saving import Refused, saving
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.core.auth import log_access
from models import Order

__all__ = ["reconcile_repay"]


def _candidate(db: Session, *, link_id: int, order_id: int) -> dict[str, Any]:
    """정리할 주문을 이 집의 후보 가운데서 찾는다. 옛 결제의 취소가 확정되지 않았으면 받지 않는다.

    후보가 아닌 주문까지 받으면 이 주소로 어떤 주문이든 지우거나 이을 수 있게 된다.
    """
    link = _link_by_id(db, link_id)
    if link is None:
        raise Refused(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
    candidate = next((row for row in find_order_candidates(db, link)
                      if int(row["order_id"]) == order_id), None)
    if candidate is None:
        raise Refused("이 건의 기존 주문 후보가 아닙니다. 화면을 새로 고친 뒤 다시 고르세요.")
    can_run, run_block = run_gate(str(candidate.get("naver_claim_code") or ""))
    if not can_run:
        raise Refused(f"{run_block}.")
    return candidate


def _run(db: Session, candidate: dict[str, Any], *, link_id: int, order_id: int, relation: str, fork: str,
         reason: str, user_id: int | None, is_admin: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    """정리하고 (바꾸기 전 집 요약, 정리한 결과)를 돌려준다. 저장은 모두 되거나 모두 안 된다."""
    with saving(db, "[NAVER] 재결제 정리 실패 link=%s order=%s fork=%s: %s", link_id, order_id, fork,
                known=(ReconcileError, PromotionError)):
        # 붙인 뒤에는 집의 범위와 관계가 달라지므로 요약을 먼저 뽑는다.
        history = summarize_link_household(db, link_id=link_id)
        result = run_reconcile(db, link_id=link_id, order_id=order_id, relation=relation, fork=fork,
                               actor_user_id=user_id, claim_code=str(candidate.get("naver_claim_code") or ""),
                               discard_reason=reason, actor_is_admin=is_admin)
        # 이미 붙어 있어 바뀐 것이 없으면 이력에 남기지 않는다.
        if result["fork"] == "SUCCEED" and result["changed"]:
            record_link_history(db, order_id=result["order_id"], link_id=link_id, event_type=ATTACH_EVENT_TYPE,
                                relation=relation, summary=history, user_id=user_id)
    return history, result


def _deposit(db: Session, candidate: dict[str, Any], *, order_id: int, relation: str) -> dict[str, Any] | None:
    """있던 주문의 예약금을 어떻게 고치면 되는지 알려 줄 것. 시스템이 직접 고치지는 않는다."""
    order = db.get(Order, int(order_id))
    if order is None:
        return None
    return deposit_guidance(order, new_amount=candidate.get("new_amount_total") or 0, relation=relation,
                            current_claim_code=candidate.get("current_claim_code") or "")


def _audit_detail(candidate: dict[str, Any], history: dict[str, Any], result: dict[str, Any], *,
                  link_id: int, order_id: int, relation: str) -> dict[str, Any]:
    """보안 기록에 남길 칸.

    관계는 있던 주문의 결제와 새 결제를 함께 보고 정하므로, 나중에 왜 그렇게 골랐는지 알 수 있게
    두 쪽의 클레임 코드를 모두 남긴다.
    """
    return {
        "link_id": link_id, "order_id": int(order_id), "relation": relation,
        "fork": result["fork"], "attached": result["attached"],
        "discarded": result["discarded"],
        "discard_reason": result.get("discard_reason") or "",
        "naver_claim_code": str(candidate.get("naver_claim_code") or ""),
        "current_claim_code": str(candidate.get("current_claim_code") or ""),
        "external_order_no": history.get("external_order_no") or "",
        "amount_total": history.get("amount_total") or 0,
    }


def reconcile_repay(db: Session, *, link_id: int, order_id: int, relation: str, fork: str, reason: str,
                    user_id: int | None, is_admin: bool) -> dict[str, Any]:
    """다시 결제한 주문을 고른 길대로 정리한다. 네이버는 부르지 않는다.

    Args:
        fork: ``SUCCEED`` 는 새 결제를 있던 주문에 붙인다. ``DISCARD`` 는 있던 주문을 휴지통에 보내고
            붙이지 않는다. 휴지통에 든 주문에 붙이면 새 주문을 만들 수 없게 된다.
        reason: 휴지통에 보내는 사유.

    Returns:
        화면에 줄 칸. ``origin_alive`` 는 아직 살아 있는 옛 결제로, 화면이 남은 환불을 알릴 때 쓴다.

    Raises:
        Refused: 정리할 수 없거나 저장하지 못했을 때(400).
    """
    candidate = _candidate(db, link_id=link_id, order_id=order_id)
    history, result = _run(db, candidate, link_id=link_id, order_id=order_id, relation=relation, fork=fork,
                           reason=reason, user_id=user_id, is_admin=is_admin)
    succeeded = result["fork"] == "SUCCEED"
    # 보안 기록을 남기면 commit 되어 주문을 다시 읽게 되므로 안내를 먼저 만든다.
    deposit = _deposit(db, candidate, order_id=order_id, relation=relation) if succeeded else None
    log_access(
        f"네이버 재결제 정리 (link {link_id} → order {order_id}, {relation}/{fork})",
        user_id,
        action="NAVER_INGEST_REPAY_RECONCILE",
        target_type="order", target_id=int(order_id),
        detail=_audit_detail(candidate, history, result, link_id=link_id, order_id=order_id, relation=relation),
    )
    return {"link_id": link_id, "order_id": int(order_id), "relation": relation, "fork": result["fork"],
            "attached": result["attached"], "discarded": result["discarded"], "deposit": deposit,
            "origin_alive": (candidate.get("naver_alive_rows") or []) if succeeded else []}
