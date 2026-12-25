"""클레임이 어느 단계인지, 되돌릴 수 없는 일을 막아야 하는지 가린다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_blocks import (
    CLAIM_BLOCK_KEYS,
    CLAIM_STATUS_LABELS,
    MONEY_BACK_CLAIM_KINDS,
    claim_blocks,
    first_text,
)
from foms.areas.naver.service.detail import as_text, unwrap_detail

#: 주문을 만들면 안 되는 클레임 상태(취소 · 반품의 진행과 완료). 거부와 철회는 정상 주문이라 뺀다.
#: 여기 넣는 값은 ``CLAIM_STATUS_LABELS`` 에도 넣어야 화면에서 왜 잠겼는지 읽을 수 있다.
BLOCKING_CLAIM_STATUSES = frozenset({
    "CANCEL_REQUEST", "CANCEL_REQUESTED", "CANCELING", "CANCEL_DONE", "ADMIN_CANCEL_DONE",
    "RETURN_REQUEST", "RETURN_REQUESTED", "RETURN_DONE", "COLLECTING", "COLLECT_DONE",
})

#: 클레임 단계. 네이버가 확정했는지, 아직 요청 상태인지를 가린다.
#: 주문을 휴지통에 넣어도 되는지를 이 값으로 정한다.
CLAIM_PHASE_REQUESTED = "requested"      # 접수됐고 네이버가 아직 확정하지 않았다
CLAIM_PHASE_PROGRESS = "in_progress"     # 처리 중(수거 등) — 아직 확정이 아니다
CLAIM_PHASE_DONE = "done"                # 네이버가 확정했다
CLAIM_PHASE_REJECTED = "rejected"        # 거부·철회 = 주문은 살아 있다
CLAIM_PHASE_OTHER = "other"              # 클레임이지만 위 넷 어디도 아니다

#: 상태마다의 단계. ``CLAIM_STATUS_LABELS`` 와 같은 상태를 모두 담아야 한다.
#: 모르는 상태는 빈 문자열이고 끝난 것으로 읽지 않는다.
CLAIM_PHASES = {
    "CANCEL_REQUEST": CLAIM_PHASE_REQUESTED,
    "CANCEL_REQUESTED": CLAIM_PHASE_REQUESTED,
    "RETURN_REQUEST": CLAIM_PHASE_REQUESTED,
    "RETURN_REQUESTED": CLAIM_PHASE_REQUESTED,
    "EXCHANGE_REQUEST": CLAIM_PHASE_REQUESTED,
    "CANCELING": CLAIM_PHASE_PROGRESS,
    # 수거가 끝나도 환불 전이면 반품이 확정된 것이 아니다.
    "COLLECTING": CLAIM_PHASE_PROGRESS,
    "COLLECT_DONE": CLAIM_PHASE_PROGRESS,
    "CANCEL_DONE": CLAIM_PHASE_DONE,
    # 직권취소는 일부만 취소하거나 되돌리는 길이 없다.
    "ADMIN_CANCEL_DONE": CLAIM_PHASE_DONE,
    "RETURN_DONE": CLAIM_PHASE_DONE,
    "EXCHANGE_DONE": CLAIM_PHASE_DONE,
    "CANCEL_REJECT": CLAIM_PHASE_REJECTED,
    "RETURN_REJECT": CLAIM_PHASE_REJECTED,
    "EXCHANGE_REJECT": CLAIM_PHASE_REJECTED,
    "PURCHASE_DECISION_HOLDBACK": CLAIM_PHASE_OTHER,
}

#: 상태 이름의 앞머리로 클레임 종류를 가리는 표. ``claimType`` 이 없을 때만 쓴다.
#: 수거 단계의 상태는 ``RETURN`` 으로 시작하지 않아서 따로 적는다.
_CLAIM_KIND_PREFIXES = (
    ("ADMIN_CANCEL", "CANCEL"),
    ("CANCEL", "CANCEL"),
    ("RETURN", "RETURN"),
    ("COLLECT", "RETURN"),
    ("EXCHANGE", "EXCHANGE"),
)

#: 네이버의 ``claimType`` 가운데 우리가 다른 종류로 묶어 읽는 것.
CLAIM_KIND_ALIASES = {"ADMIN_CANCEL": "CANCEL"}


def claim_kind(claim: dict) -> str:
    """클레임이 취소인지 반품인지 교환인지 가린다.

    ``claimType`` 을 먼저 보고, 없을 때만 상태 이름으로 짐작한다.

    Args:
        claim: :func:`extract_claim` 결과.

    Returns:
        ``"CANCEL"`` · ``"RETURN"`` · ``"EXCHANGE"``. 모르면 빈 문자열.
    """
    kind = (claim.get("type") or "").strip().upper()
    if kind in ("CANCEL", "RETURN", "EXCHANGE"):
        return kind
    # 구매확정 뒤의 취소는 다른 이름으로 오지만, 돈이 돌아가는 것은 취소와 같다.
    if kind in CLAIM_KIND_ALIASES:
        return CLAIM_KIND_ALIASES[kind]
    status = (claim.get("status") or "").strip().upper()
    for prefix, resolved in _CLAIM_KIND_PREFIXES:
        if status.startswith(prefix):
            return resolved
    return ""


def is_money_back_claim(claim: dict) -> bool:
    """이 클레임으로 돈이 되돌아가거나 이미 되돌아갔는지.

    결제 금액은 환불 뒤에도 처음 값 그대로 오므로 끝난 클레임도 참이다.
    되돌릴 수 없는 일을 막는 :func:`blocks_irreversible` 과 달리 진행 중인 교환은 거짓이다.

    Args:
        claim: :func:`extract_claim` 결과.

    Returns:
        취소 · 반품이 요청 · 처리 중 · 완료 가운데 하나면 True. 거부와 모르는 상태는 False.
    """
    if (claim.get("phase") or "") not in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS,
                                          CLAIM_PHASE_DONE):
        return False
    return claim_kind(claim) in MONEY_BACK_CLAIM_KINDS


def blocks_irreversible(claim: dict) -> bool:
    """되돌릴 수 없는 일(발주확인 · 발송처리 · 취소 · 반품 접수)을 막아야 하는지.

    진행 중인 클레임은 종류와 상관없이 막는다. 끝난 클레임은 돈이 되돌아간 취소 · 반품만 막는다.
    교환은 끝난 뒤에도 대체품을 보낼 수 있어야 하기 때문이다.
    주문을 만들어도 되는지는 :data:`BLOCKING_CLAIM_STATUSES` 로 따로 가린다.

    Args:
        claim: :func:`extract_claim` 결과.

    Returns:
        막아야 하면 True. 모르는 상태는 막지 않는다.
    """
    phase = claim.get("phase") or ""
    if phase in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS):
        return True
    if phase == CLAIM_PHASE_DONE:
        return claim_kind(claim) in MONEY_BACK_CLAIM_KINDS
    return False


def extract_claim(detail: dict) -> dict:
    """원본에서 취소 · 반품 · 교환 상태를 뽑는다.

    ``productOrderStatus`` 가 결제 완료여도 취소 요청이 걸려 있을 수 있어 따로 읽는다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        ``{"status", "type", "reason", "requested_at", "label", "blocking", "phase",
        "detailed_reason"}``. ``reason`` 은 사유 코드, ``detailed_reason`` 은 사람이 쓴 글이다.
        이 글은 고객이 쓴 것일 수도, 판매자가 보낸 안내일 수도 있다.
        클레임이 없으면 글자는 빈 문자열이고 ``blocking`` 은 False 다.
    """
    order, product_order, _shipping = unwrap_detail(detail)
    blocks = claim_blocks(detail)

    status = (as_text(product_order.get("claimStatus"))
              or first_text(blocks, "claimStatus")
              or as_text(order.get("claimStatus")))
    upper = status.upper()
    return {
        "status": status,
        "type": as_text(product_order.get("claimType")) or first_text(blocks, "claimType"),
        "reason": first_text(blocks, "cancelReason", "returnReason"),
        "requested_at": first_text(blocks, "claimRequestDate"),
        "label": CLAIM_STATUS_LABELS.get(upper, status),
        "blocking": upper in BLOCKING_CLAIM_STATUSES,
        "phase": CLAIM_PHASES.get(upper, ""),
        "detailed_reason": first_text(blocks, "cancelDetailedReason", "returnDetailedReason"),
    }


def _as_dict(value: Any) -> dict:
    """dict 면 그대로, 아니면 빈 dict."""
    return value if isinstance(value, dict) else {}


def _named_blocks(detail: Any) -> list[tuple[str, dict]]:
    """클레임 값이 실려 올 수 있는 자리를 먼저 볼 차례대로 이름과 함께 모은다."""
    order, product_order, _shipping = unwrap_detail(detail)
    named: list[tuple[str, dict]] = []
    if isinstance(detail, dict):
        current = _as_dict(detail.get("currentClaim"))
        places = [(key, detail.get(key)) for key in CLAIM_BLOCK_KEYS]
        places += [(f"currentClaim.{key}", current.get(key)) for key in CLAIM_BLOCK_KEYS]
        places.append(("currentClaim", current))
        named = [(name, block) for name, block in places if isinstance(block, dict) and block]
    return [*named, ("productOrder", product_order or {}), ("order", order or {})]


def _first_named(named: list[tuple[str, dict]], field: str) -> tuple[Optional[str], Optional[str]]:
    """처음 만나는 비어 있지 않은 값과 그 값이 있던 자리 이름을 준다."""
    for name, block in named:
        text = as_text(block.get(field))
        if text:
            return text, name
    return None, None


def extract_claim_holdback(detail: Any) -> dict:
    """반품 보류 상태와 반품 배송비를 누가 내는지 뽑는다. 화면에는 내지 않고 기록만 한다.

    어느 자리에 실려 오는지 정해져 있지 않아 취소 · 반품 · 교환 자리를 모두 훑고, 찾은 자리의
    이름을 함께 남긴다. 값이 없어도 예외를 내지 않는다. 예외를 내면 그 주문을 담은 모으기가 통째로 멈춘다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 전부 ``None``).

    Returns:
        ``{"holdback_status", "holdback_block", "fee_pay_method", "fee_block"}``.
        ``*_block`` 은 값이 있던 자리 이름이다. 못 찾으면 둘 다 ``None``.
    """
    named = _named_blocks(detail)
    holdback_status, holdback_block = _first_named(named, "holdbackStatus")
    fee_pay_method, fee_block = _first_named(named, "claimDeliveryFeePayMethod")
    return {
        "holdback_status": holdback_status,
        "holdback_block": holdback_block,
        "fee_pay_method": fee_pay_method,
        "fee_block": fee_block,
    }
