"""한 집에서 취소 · 발송 · 반품 · 승인을 보낼 수 있는 상품주문과 이미 보낸 기록을 센다.

화면은 여기서 센 수로 "몇 건을 보냅니다"라고 말하고 버튼을 연다. 되돌릴 수 없는 일이라 서버가 보낼 줄을 고를 때와
같은 함수로 센다. 받는 ``members`` 는 모두 한 집의 연결 줄이다.
"""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.claim_approve import is_cancel_approvable, is_return_approvable
from foms.areas.naver.service.claim_state import (
    addon_return_gap,
    cancel_lock,
    cancel_sendable,
    claim_blocked_rows,
    is_partial_canceled,
    is_purchase_decided,
    is_return_pending,
    return_sendable,
)
from foms.areas.naver.service.household import household_exchange_in_flight, is_dispatch_pending
from foms.areas.naver.service.return_reject import is_return_rejectable
from foms.areas.naver_desk.service.members import (
    _canceled_ours,
    _dispatched_any,
    _dispatched_count,
    _link_payment_amount,
)
from models import ExternalOrderLink


def cancel_view(members: list[ExternalOrderLink]) -> dict[str, Any]:
    """취소로 집을 잠글지, 취소를 보낼 수 있는 줄과 우리가 일부만 취소한 줄의 수.

    ``canceled`` 는 집 전체를 취소했거나 모든 줄을 취소했을 때만 참이다. ``cancel_scope_gap`` 은 본품을 취소할 때 함께
    가지 않는 추가구성상품이다. 하나라도 있으면 서버가 한 건도 보내지 않는다.
    """
    sendable = [row for row in members if cancel_sendable(row)]
    return {
        "canceled": cancel_lock(members),
        "cancel_sendable_count": len(sendable),
        "cancel_scope_gap": [row.external_id for row in addon_return_gap(members, sendable)],
        "canceled_partial_count": sum(1 for row in members if is_partial_canceled(row)),
    }


def dispatch_view(members: list[ExternalOrderLink]) -> dict[str, Any]:
    """발송처리한 수와 앞으로 보낼 수.

    발송은 상품주문마다 되고 안 되고가 갈려 한 집에서 일부만 나갈 수 있다. ``dispatched_count`` 와 ``dispatched`` 는 우리가
    보낸 것만 보고, ``dispatched_any`` 는 판매자센터에서 직접 보낸 것도 본다. 우리가 취소한 줄과 손님이 클레임을 낸 줄은
    보낼 수에서 뺀다. 손님 클레임으로 뺀 수는 화면이 따로 말해야 해서 나눠 센다.
    """
    dispatched = _dispatched_count(members)
    waiting = sum(1 for row in members if is_dispatch_pending(row) and not _canceled_ours(row))
    blocked = claim_blocked_rows(members)
    excluded = sum(1 for row in blocked if is_dispatch_pending(row) and not _canceled_ours(row))
    pending = waiting - excluded
    return {
        "dispatched_count": dispatched,
        "dispatched": dispatched == len(members) and bool(members),
        "dispatched_any": _dispatched_any(members),
        "dispatch_pending_count": pending,
        "dispatch_claim_excluded_count": excluded,
        # 발송만 막는 값이다. 클레임이 걸린 줄이 있어도 보낼 줄이 남았으면 열어 둔다.
        "dispatch_claim_locked": bool(blocked) and pending == 0,
    }


def return_view(members: list[ExternalOrderLink]) -> dict[str, Any]:
    """반품 접수와 거부를 보낼 수 있는 수, 접수를 막는 까닭.

    ``return_pending_count`` 는 나갔는데 아직 접수하지 않은 줄이고, ``return_sendable_count`` 는 그 가운데 클레임에 걸리지
    않아 정말 보낼 줄이다. 버튼은 뒤의 값으로 연다. ``purchase_decided_count`` 는 네이버가 반품을 받지 않는 구매확정
    줄이라 버튼이 닫힌 까닭을 말할 때 쓴다. ``return_scope_gap`` 은 본품보다 먼저 처리해야 하는데 빠진 추가구성상품이다.
    """
    sendable = [row for row in members if return_sendable(row)]
    return {
        "return_pending_count": sum(1 for row in members if is_return_pending(row)),
        "return_sendable_count": len(sendable),
        "purchase_decided_count": sum(1 for row in members if is_purchase_decided(row)),
        # ``claim_blocking`` 은 교환을 담지 않으므로 이 값으로 따로 막는다.
        "exchange_in_flight": household_exchange_in_flight(members),
        "return_scope_gap": [row.external_id for row in addon_return_gap(members, sendable)],
        "return_rejectable_count": sum(1 for row in members if is_return_rejectable(row)),
    }


def approval_view(members: list[ExternalOrderLink]) -> dict[str, Any]:
    """취소 승인과 반품 승인을 보낼 줄의 수와 목록. 손님이 먼저 낸 반품도 들어간다.

    건수만 말하면 살려 둘 상품이 섞여도 사람이 알아채지 못해 상품주문번호와 결제 금액을 함께 준다.
    """
    cancels = [row for row in members if is_cancel_approvable(row)]
    returns = [row for row in members if is_return_approvable(row)]
    return {
        "cancel_approvable_count": len(cancels),
        "return_approvable_count": len(returns),
        "cancel_approve_targets": _approve_targets(cancels),
        "return_approve_targets": _approve_targets(returns),
    }


def _approve_targets(rows: list[ExternalOrderLink]) -> list[dict[str, Any]]:
    """승인 창에 적을 상품주문번호와 결제 금액."""
    return [{"external_id": row.external_id, "amount": _link_payment_amount(row)} for row in rows]


def return_record_view(members: list[ExternalOrderLink]) -> dict[str, Any]:
    """우리가 접수하고 승인한 반품의 수와, 접수했는데 승인하지 못한 줄.

    승인하지 못한 채 잊히면 환불이 나가지 않으므로 그 줄과 까닭을 함께 준다.
    """
    records = [(row, _record(row, "return")) for row in members]
    return {
        "return_requested_count": sum(1 for _, record in records if record.get("requested_at")),
        "return_approved_count": sum(1 for _, record in records if record.get("approved_at")),
        "return_awaiting_approval": [
            {"external_id": row.external_id, "reason": str(record.get("approve_skipped_reason") or "")}
            for row, record in records
            if (record.get("requested_at") and not record.get("approved_at")
                and record.get("approve_skipped_reason"))
        ],
    }


def superseded_cancels(members: list[ExternalOrderLink]) -> list[dict[str, Any]]:
    """손님이 먼저 클레임을 내서 우리 취소가 들어가지 않은 줄. 승인해야 환불이 나가므로 승인할 때까지 보여 준다."""
    records = [(row, _record(row, "cancel")) for row in members]
    return [
        {"external_id": row.external_id,
         "status": str(record.get("superseded_status") or ""),
         "note": str(record.get("superseded_note") or "")}
        for row, record in records
        if record.get("superseded_at") and not record.get("approved_at")
    ]


def _record(row: ExternalOrderLink, name: str) -> dict[str, Any]:
    """연결 줄에 남긴 처리 기록 한 덩이. 없으면 빈 dict."""
    return (row.triage_state or {}).get(name) or {}
