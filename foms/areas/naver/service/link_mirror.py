"""네이버 원본에서 자주 찾는 값을 연결 줄의 칸에 베껴 둔다."""

from __future__ import annotations

import logging

from typing import Any, Optional

from foms.areas.naver.service.claim_phase import extract_claim

logger = logging.getLogger("foms.services.integrations.naver_commerce.link_mirror")

#: 베껴 두는 글자 칸과 그 길이. 네이버가 더 긴 코드를 보내도 수집이 멈추지 않도록 이 길이로 자른다.
#: DB 칸의 길이와 같아야 한다.
MIRROR_MAX_LENGTHS = {
    "product_order_status": 30,
    "claim_status": 40,
    "claim_type": 20,
}

#: 베껴 두는 칸 전부. 정수 칸인 결제 금액도 들어 있다.
MIRROR_COLUMNS = ("product_order_status", "claim_status", "claim_type", "payment_amount")


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _product_order(detail: Any) -> dict[str, Any]:
    """상품주문 부분을 준다. ``productOrder`` 가 따로 없으면 상세 전체가 상품주문이다."""
    if not isinstance(detail, dict):
        return {}
    nested = detail.get("productOrder")
    return nested if isinstance(nested, dict) else detail


def claim_mirror_values(detail: Any) -> dict[str, Optional[Any]]:
    """원본 1건에서 베껴 둘 네 칸의 값을 만든다.

    * 원본에 값이 없으면 ``''``, 금액은 ``0`` 이다. 클레임이 없다는 뜻이다.
    * 원본을 읽지 못했으면 ``None`` 이다. 모른다는 뜻이라, 읽는 쪽이 원본을 직접 본다.

    Args:
        detail: 상품주문 상세 1건. ``raw_snapshot`` 에 넣는 것과 같다.

    Returns:
        ``{"product_order_status", "claim_status", "claim_type", "payment_amount"}``.
    """
    unknown: dict[str, Optional[Any]] = {name: None for name in MIRROR_COLUMNS}
    if not isinstance(detail, dict):
        return unknown

    product = _product_order(detail)
    values: dict[str, Optional[Any]] = {}

    status = _text(product.get("productOrderStatus")) or _text(detail.get("productOrderStatus"))
    values["product_order_status"] = status[:MIRROR_MAX_LENGTHS["product_order_status"]]

    # 금액은 `productOrder` 안에서만 찾는다. 원본을 읽는 `ghost_orders.fold_link` 도 그렇게 한다.
    # 여기서만 바깥 값까지 보면, 베낀 값으로 낸 합계가 원본으로 낸 합계보다 커진다.
    nested = detail.get("productOrder")
    amount = nested.get("totalPaymentAmount") if isinstance(nested, dict) else None
    # 파이썬은 True 도 정수로 본다. 1원으로 적히지 않게 막는다.
    values["payment_amount"] = (
        amount if isinstance(amount, int) and not isinstance(amount, bool) else 0)

    try:
        claim = extract_claim(detail)
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        # 베껴 두는 값이라 수집을 막지 않는다. 클레임 두 칸만 모름으로 두고 나머지 둘은 그대로 준다.
        logger.warning("[NAVER] 클레임 사본 추출 실패(무시): %s", exc)
        values["claim_status"] = None
        values["claim_type"] = None
        return values

    values["claim_status"] = _text(claim.get("status"))[:MIRROR_MAX_LENGTHS["claim_status"]]
    values["claim_type"] = _text(claim.get("type"))[:MIRROR_MAX_LENGTHS["claim_type"]]
    return values


def apply_claim_mirror(link: Any, detail: Any) -> dict[str, Optional[Any]]:
    """새 원본에서 꺼낸 값을 연결 줄의 칸에 옮겨 적는다. 원본을 새로 받아 바꿀 때 부른다.

    발주확인은 ``placeOrderStatus`` 만 바꾸므로 이 함수를 부르지 않아도 된다.
    꺼내지 못한 값은 옛 값을 그대로 둔다. 비워 두는 것보다 옛 값이 정확하다.

    Args:
        link: ``ExternalOrderLink`` 줄.
        detail: 상품주문 상세 1건.

    Returns:
        실제로 옮겨 적은 값.
    """
    values = claim_mirror_values(detail)
    applied: dict[str, Optional[Any]] = {}
    for name in MIRROR_COLUMNS:
        value = values.get(name)
        # ``None`` 은 모른다는 뜻이라 덮어쓰지 않는다. ``''`` 와 ``0`` 은 값이 없다고 확인한 것이라 적는다.
        if value is None:
            continue
        setattr(link, name, value)
        applied[name] = value
    return applied


def snapshot_from_mirror(*, claim_status: Any, claim_type: Any,
                         payment_amount: Any) -> dict[str, Any]:
    """베껴 둔 값을 원본과 같은 모양으로 되돌린다.

    베낀 값을 볼 때와 원본을 볼 때 판정 코드를 따로 쓰면 둘이 어긋날 수 있다. 모양을 맞춰 주면
    :func:`extract_claim` 과 ``ghost_orders.fold_link`` 를 그대로 쓸 수 있다. 클레임 두 칸은
    :func:`extract_claim` 이 낸 값이라, 되돌려 넣어도 같은 값이 나온다.

    Args:
        claim_status: 연결 줄의 ``claim_status``.
        claim_type: 연결 줄의 ``claim_type``.
        payment_amount: 연결 줄의 ``payment_amount``.

    Returns:
        ``{"productOrder": {...}}`` 모양의 dict.
    """
    return {
        "productOrder": {
            "claimStatus": claim_status or "",
            "claimType": claim_type or "",
            "totalPaymentAmount": (payment_amount if isinstance(payment_amount, int)
                                   and not isinstance(payment_amount, bool) else None),
        },
    }
