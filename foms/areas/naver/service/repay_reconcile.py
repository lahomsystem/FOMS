"""다시 결제한 네이버 주문을 원래 주문에 맞춰 붙인다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.attach import attach_link_to_order
from foms.areas.naver.service.extra_payments import ATTACHABLE_RELATIONS
from foms.areas.naver.service.repay_marks import DISCARDABLE_STATUSES, clear_repay_expected, stage_label
from foms.core.order_doc import lock_order_row
from foms.services.erp_display import erp_deposit_amount_from_structured
from foms.services.orders.soft_delete import soft_delete_order
from models import Order

logger = logging.getLogger("foms.services.integrations.naver_commerce.repay_reconcile")

#: 정리하는 두 길. 주문을 그대로 두고 새 결제를 붙이거나(``SUCCEED``), 주문을 휴지통에 보낸다.
RECONCILE_FORKS = ("SUCCEED", "DISCARD")


class ReconcileError(ValueError):
    """정리할 수 없는 상태. 적힌 까닭을 화면에 그대로 보여 준다."""


def deposit_guidance(order: Order, *, new_amount: int, relation: str,
                    current_claim_code: str) -> dict[str, Any]:
    """예약금(선금)을 얼마로 고칠지 알려 준다. 고치는 것은 사람이 한다.

    재결제 · 추가결제 · 일부 환불이 섞이면 셈이 틀릴 수 있고, 틀린 예약금은 그대로 고객 청구액이 된다.
    지금 집이 모두 환불된 옛 결제면 그 금액으로 바꾸라고 하지 않는다. 살아 있는 돈은 이미 후보
    주문에 붙어 있다.

    Args:
        order: 붙일 주문.
        new_amount: 새 집의 전체 금액(원).
        relation: ``REPAY``(재결제) 또는 ``ADDON``(추가결제).
        current_claim_code: 지금 집의 클레임 집계 코드. 모르면 빈 글자를 넘긴다. 빠뜨리면 틀린
            금액을 권하므로 기본값을 두지 않는다.

    Returns:
        ``{"current", "target", "verb", "sentence", "new_amount"}``.
    """
    current = erp_deposit_amount_from_structured(order.structured_data or {}) or 0
    amount = int(new_amount or 0)
    if relation == "REPAY" and str(current_claim_code or "") == REFUNDED_HOUSEHOLD_CODE:
        target, verb = int(current), "그대로"
        sentence = (f"전부 취소·환불된 옛 결제입니다 —"
                    f" 예약금(선금) {current:,}원은 그대로 둡니다"
                    " (살아 있는 돈은 이미 이 주문에 붙어 있습니다).")
    elif relation == "REPAY":
        # 옛 결제는 환불됐다. 더하면 같은 돈을 두 번 센다.
        target, verb = amount, "바꾸기"
        sentence = (f"지금 값 {current:,}원 대신 {target:,}원으로 바꾸세요"
                    " (재결제라 옛 돈은 환불됐습니다).")
    else:
        target, verb = current + amount, "더하기"
        sentence = (f"지금 값 {current:,}원에 {amount:,}원을 더해"
                    f" {target:,}원으로 고치세요.")
    return {"current": int(current), "target": int(target), "verb": verb,
            "sentence": sentence, "new_amount": amount}


#: 지금 집이 모두 환불된 옛 결제라는 집계 코드.
REFUNDED_HOUSEHOLD_CODE = "all_done"

#: 주문을 휴지통에 보내도 되는 옛 결제 상태. 네이버 집이 없거나 취소가 확정됐을 때다. 확정 전에
#: 접으면 취소가 거부됐을 때 살아 있어야 할 주문이 휴지통에 있다.
DISCARDABLE_CLAIM_CODES = ("", "all_done")

#: 네이버가 아직 확정하지 않아 어떤 정리도 막는 옛 결제 상태.
UNSETTLED_CLAIM_CODES = ("all_pending", "all_mixed")


def run_gate(claim_code: str) -> tuple[bool, str]:
    """지금 정리해도 되는지. 어느 길로 정리하든 먼저 본다.

    확정 전에 새 결제를 붙이면, 취소가 거부됐을 때 옛 결제와 새 결제가 한 주문에 함께 살아 남는다.

    Args:
        claim_code: 옛 결제의 집 단위 클레임 코드.

    Returns:
        ``(정리해도 되는가, 안 되는 까닭)``. 마침표는 부른 쪽이 붙인다.
    """
    if str(claim_code or "") in UNSETTLED_CLAIM_CODES:
        return False, "네이버가 아직 취소를 확정하지 않았습니다"
    return True, ""


def discard_policy(status: str, *, claim_code: str = "") -> dict[str, Any]:
    """주문을 휴지통에 보내는 길을 열지 가린다. 취소된 주문 목록과 같은 규칙이다.

    Args:
        status: 주문의 진행 단계.
        claim_code: 옛 결제의 집 단위 클레임 코드.

    Returns:
        ``{"can_discard", "needs_reason", "block"}``. ``needs_reason`` 은 관리자가 왜 접는지 적어야
        하는 주문이다. 열리면 ``block`` 은 빈 글자다.
    """
    code = str(claim_code or "")
    text = str(status or "")
    needs_reason = text not in DISCARDABLE_STATUSES
    if code in DISCARDABLE_CLAIM_CODES:
        return {"can_discard": True, "needs_reason": needs_reason, "block": ""}
    if code in UNSETTLED_CLAIM_CODES:
        block = "네이버가 아직 취소를 확정하지 않았습니다"
    elif code == "partial":
        block = "옛 결제가 일부만 취소됐습니다"
    else:
        block = "옛 결제가 아직 살아 있습니다"
    return {"can_discard": False, "needs_reason": needs_reason, "block": block}


def _alive_rows(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    """붙일 주문에 이미 붙어 있는 살아 있는 네이버 집."""
    rows = candidate.get("naver_alive_rows")
    return rows if isinstance(rows, list) else []


def _approve_groups(candidate: dict[str, Any], key: str) -> list[dict[str, Any]]:
    """붙일 주문의 옛 네이버 집 가운데 승인할 것이 있는 집.

    무엇을 승인할 수 있는지는 후보를 만든 쪽이 이미 가렸다. 여기서 다시 고르면 화면이 말한 건수와
    실제로 보내는 건수가 달라진다.

    Args:
        candidate: 붙일 주문 한 줄.
        key: ``naver_cancel_approve_groups`` 또는 ``naver_return_approve_groups``.
    """
    groups = candidate.get(key)
    return groups if isinstance(groups, list) else []


def build_reconcile_plan(order: Order, candidate: dict[str, Any], *,
                         relation: str) -> dict[str, Any]:
    """붙일 주문 하나를 한 관계로 정리할 때 화면이 보여 줄 것을 모은다.

    Args:
        order: 붙일 주문.
        candidate: 후보 목록의 한 줄.
        relation: ``REPAY`` 또는 ``ADDON``.
    """
    claim_code = candidate.get("naver_claim_code") or ""
    policy = discard_policy(candidate.get("status") or "", claim_code=claim_code)
    can_run, run_block = run_gate(claim_code)
    return {
        "relation": relation,
        "deposit": deposit_guidance(order, new_amount=candidate.get("new_amount_total") or 0,
                                    relation=relation,
                                    current_claim_code=candidate.get("current_claim_code") or ""),
        "can_discard": policy["can_discard"],
        "discard_needs_reason": policy["needs_reason"],
        "discard_block": policy["block"],
        "can_run": can_run,
        "run_block": run_block,
        "naver_alive_rows": _alive_rows(candidate),
        "naver_claim_code": candidate.get("naver_claim_code") or "",
        "naver_claim_label": candidate.get("naver_claim_label") or "",
        # 승인을 눌러도 네이버가 확정할 때까지 정리(``can_run``)는 열리지 않는다.
        "naver_cancel_approve_groups": _approve_groups(
            candidate, "naver_cancel_approve_groups"),
        "naver_return_approve_groups": _approve_groups(
            candidate, "naver_return_approve_groups"),
    }


def attach_reconcile_plans(session, candidates: list[dict[str, Any]]) -> None:
    """붙일 주문 목록의 줄마다 두 관계의 정리 계획을 붙인다. 받은 목록을 그 자리에서 고친다.

    둘을 미리 계산해 두면 화면이 관계를 고를 때마다 서버에 다시 묻지 않는다.
    """
    if not candidates:
        return
    order_ids = [int(row["order_id"]) for row in candidates if row.get("order_id")]
    if not order_ids:
        return
    orders = {int(order.id): order
              for order in session.query(Order)
              .filter(Order.id.in_(order_ids)).all()}  # perf-ok: 후보 몇 건을 한 번에
    for row in candidates:
        order = orders.get(int(row.get("order_id") or 0))
        if order is None:
            continue
        if row.get("trashed"):
            # 휴지통 주문에는 서버가 붙이기를 거절하므로 계획을 보여 주지 않는다.
            continue
        row["reconcile"] = {
            relation: build_reconcile_plan(order, row, relation=relation)
            for relation in ("REPAY", "ADDON")
        }


def _discard_note(order: Order, *, claim_code: str, reason: str, actor_is_admin: bool) -> str:
    """주문을 휴지통에 보내도 되는지 보고, 적을 사유를 다듬어 돌려준다.

    Raises:
        ReconcileError: 옛 결제가 살아 있거나, 관리자 권한이나 사유가 없을 때.
    """
    policy = discard_policy(order.status or "", claim_code=claim_code)
    if not policy["can_discard"]:
        raise ReconcileError(f"{policy['block']} — 승계로 정리하세요.")
    note = str(reason or "").strip()[:500]
    if policy["needs_reason"]:
        if not actor_is_admin:
            raise ReconcileError(
                f"{stage_label(order.status)} 단계라 실측·도면 이력이 붙어 있습니다 — "
                "관리자만 사유를 적고 접을 수 있습니다.")
        if not note:
            raise ReconcileError(
                "왜 접는지 한 줄 적어 주세요 — 접수 이후 단계라 실측·도면 기록이 "
                "함께 화면에서 사라집니다.")
    return note


def _order_to_reconcile(session: Session, *, order_id: int, relation: str, fork: str, claim_code: str) -> Order:
    """정리할 주문을 잠그고 읽는다. 어느 길로 정리하든 걸리는 것을 여기서 막는다.

    다른 사람이 저장하는 중이면 끝나기를 기다린다. 먼저 읽으면 그 사람이 적은 것을 옛 문서로 덮어쓴다.
    """
    if fork not in RECONCILE_FORKS:
        raise ReconcileError(f"알 수 없는 갈래입니다 ({fork}).")
    if relation not in ATTACHABLE_RELATIONS:
        raise ReconcileError(f"붙일 수 없는 관계입니다 ({relation}).")
    order = lock_order_row(session, int(order_id))
    if order is None or order.deleted_at is not None:
        raise ReconcileError(f"정리할 주문을 찾을 수 없습니다 (order {order_id}).")
    can_run, run_block = run_gate(claim_code)
    if not can_run:
        raise ReconcileError(f"{run_block}.")
    return order


def _discard_order(session: Session, order: Order, *, actor_user_id: Optional[int], note: str) -> None:
    """주문을 휴지통에 보낸다."""
    reason_text = "재결제 정리 — 기존 주문 취소 처리"
    if note:
        reason_text = f"{reason_text} ({note})"
    # 남겨 두면 되살린 주문의 휴지통 버튼이 까닭 없이 잠긴다.
    clear_repay_expected(order)
    soft_delete_order(session, order_id=int(order.id),
                      actor_user_id=int(actor_user_id or 0),
                      reason=reason_text)


def run_reconcile(session, *, link_id: int, order_id: int, relation: str, fork: str,
                  actor_user_id: Optional[int] = None, claim_code: str = "",
                  discard_reason: str = "", actor_is_admin: bool = False) -> dict[str, Any]:
    """새 결제를 주문에 붙이거나(``SUCCEED``) 주문을 휴지통에 보낸다(``DISCARD``).

    네이버는 부르지 않고, commit 은 부른 쪽이 한다.

    Args:
        session: DB 세션.
        link_id: 새 집의 연결 줄 번호.
        order_id: 정리할 주문 번호.
        relation: ``REPAY`` 또는 ``ADDON``.
        fork: 정리하는 길.
        actor_user_id: 누른 사람.
        claim_code: 옛 결제의 집 단위 클레임 코드.
        discard_reason: 휴지통에 보내는 사유.
        actor_is_admin: 누른 사람이 관리자인가.

    Raises:
        ReconcileError: 지금 정리할 수 없을 때.
        PromotionError: 새 결제를 붙일 수 없을 때.
    """
    order = _order_to_reconcile(session, order_id=order_id, relation=relation, fork=fork, claim_code=claim_code)
    if fork == "DISCARD":
        note = _discard_note(order, claim_code=claim_code, reason=discard_reason, actor_is_admin=actor_is_admin)
        _discard_order(session, order, actor_user_id=actor_user_id, note=note)
        logger.info("[NAVER] 재결제 정리 취소 처리 order=%s link=%s reason=%s",
                    order_id, link_id, note or "-")
        return {"fork": fork, "relation": relation, "order_id": int(order_id),
                "attached": 0, "changed": False, "discarded": True,
                "discard_reason": note}

    attached, target_order_id, changed = attach_link_to_order(
        session, link_id=int(link_id), order_id=int(order_id), relation=relation,
        actor_user_id=actor_user_id)
    clear_repay_expected(order)
    logger.info("[NAVER] 재결제 정리 승계 order=%s link=%s relation=%s (+%d)",
                target_order_id, link_id, relation, attached)
    return {"fork": fork, "relation": relation, "order_id": int(target_order_id),
            "attached": int(attached), "changed": bool(changed), "discarded": False,
            "discard_reason": ""}
