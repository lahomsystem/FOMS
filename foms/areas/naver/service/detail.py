"""네이버 상품주문 한 건에서 기본 값을 꺼낸다."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

KST = timezone(timedelta(hours=9))

#: 주문을 만들 때 꼭 있어야 하는 값. 하나라도 없으면 만들지 않고 확인 대기로 남긴다.
REQUIRED_FIELDS = ("external_id", "customer_name", "phone", "address", "product")

#: 새로 가져올 상품주문의 상태(결제 완료).
COLLECTIBLE_STATUS = "PAYED"


class NaverMappingError(ValueError):
    """꼭 있어야 할 값이 없거나 형식이 틀렸다. 주문을 만들지 않고 보류(``PENDING_REVIEW``)로 남긴다."""


def as_text(value: Any) -> str:
    """앞뒤 공백을 뗀 문자열을 준다. ``None`` 은 빈 문자열이 된다."""
    if value is None:
        return ""
    return str(value).strip()


#: 네이버 안심번호(050 으로 시작). 주문 뒤 얼마 지나면 끊기는 중계 번호다.
_SAFE_NUMBER_RE = re.compile(r"^050\d")


def customer_phone(order: dict, shipping: dict) -> str:
    """고객 연락처를 고른다. 받는 사람 번호가 안심번호면 주문자 번호를 쓴다."""
    tel1 = as_text(shipping.get("tel1"))
    orderer_tel = as_text(order.get("ordererTel"))
    if tel1 and _SAFE_NUMBER_RE.match(re.sub(r"\D", "", tel1)) and orderer_tel:
        return orderer_tel
    return tel1 or orderer_tel


def as_int(value: Any) -> int:
    """금액을 정수로 바꾼다. 쉼표와 소수점이 있어도 되고, 비었거나 숫자가 아니면 0 이다."""
    raw = as_text(value).replace(",", "")
    if not raw:
        return 0
    try:
        return int(float(raw))
    except ValueError:
        return 0


def as_bool(value: Any) -> bool:
    """참인지 거짓인지 읽는다. 문자열 ``"false"`` 와 ``"0"`` 은 거짓이다.

    원본의 참/거짓이 문자열로 들어 있을 때가 있다. ``bool("false")`` 는 True 라서, 그대로 쓰면
    송장 오류가 아닌 건이 오류로 뜬다.
    """
    if isinstance(value, str):
        return value.strip().lower() not in ("", "false", "0", "no", "n")
    return bool(value)


def known_int(source: dict, key: str) -> Optional[int]:
    """값이 실제로 왔을 때만 정수를 준다.

    0 이 온 것과 값이 오지 않은 것을 가른다. 둘 다 0 으로 보면 처음 값이 0 이었던 것으로 읽혀,
    있지도 않은 부분취소가 생긴다.

    Args:
        source: 읽을 dict.
        key: 원본의 칸 이름.

    Returns:
        정수. 숫자가 아니면 0, 칸이 없거나 비었으면 ``None``.
    """
    if not isinstance(source, dict) or key not in source:
        return None
    if as_text(source.get(key)) == "":
        return None
    return as_int(source.get(key))


def unwrap_detail(detail: dict) -> tuple[dict, dict, dict]:
    """상세 1건을 주문 · 상품주문 · 배송지로 나눈다.

    네이버 응답은 보통 ``{"order": {...}, "productOrder": {...}}`` 모양이지만, 상품주문의 값이
    바깥에 바로 놓여 올 때도 있어 둘 다 받는다.

    Args:
        detail: ``product-orders/query`` 응답의 항목 1개.

    Returns:
        ``(order, productOrder, shippingAddress)``. 없는 것은 빈 dict.
    """
    if not isinstance(detail, dict):
        return ({}, {}, {})
    order = detail.get("order") if isinstance(detail.get("order"), dict) else {}
    product_order = (
        detail.get("productOrder") if isinstance(detail.get("productOrder"), dict) else detail
    )
    shipping = product_order.get("shippingAddress")
    if not isinstance(shipping, dict):
        shipping = detail.get("shippingAddress") if isinstance(detail.get("shippingAddress"), dict) else {}
    return (order, product_order, shipping)


def extract_external_id(detail: dict) -> str:
    """상품주문번호(``productOrderId``)를 꺼낸다. 없으면 빈 문자열."""
    _order, product_order, _shipping = unwrap_detail(detail)
    return as_text(product_order.get("productOrderId"))


def parse_order_datetime(value: Any) -> tuple[str, Optional[str]]:
    """네이버가 준 시각을 KST 의 ``(YYYY-MM-DD, HH:MM)`` 으로 바꾼다.

    읽을 수 없으면 날짜는 빈 문자열, 시각은 ``None`` 이다. 부르는 쪽이 오늘 날짜를 대신 쓴다.

    Args:
        value: ``2026-08-12T14:23:11.000+09:00`` 형태의 문자열.

    Returns:
        ``(날짜, 시각)``. 시각이 없으면 ``None``.
    """
    raw = as_text(value)
    if not raw:
        return ("", None)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        # 날짜만 온 경우(YYYY-MM-DD)는 그대로 쓴다.
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            return (raw, None)
        return ("", None)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=KST)
    kst = parsed.astimezone(KST)
    return (kst.strftime("%Y-%m-%d"), kst.strftime("%H:%M"))


def build_address(shipping: dict) -> str:
    """기본 주소와 상세 주소를 한 줄로 잇는다."""
    base = as_text(shipping.get("baseAddress"))
    detail = as_text(shipping.get("detailedAddress"))
    return " ".join(part for part in (base, detail) if part).strip()


def extract_shipping_memo(detail: dict) -> str:
    """배송 요청사항을 꺼낸다.

    보통 ``productOrder`` 에 실려 온다. 배송지나 주문에 실려 오는 꼴도 받아 준다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        네이버가 준 글 그대로(없으면 빈 문자열).
    """
    order, product_order, shipping = unwrap_detail(detail)
    return (
        as_text(product_order.get("shippingMemo"))
        or as_text(shipping.get("shippingMemo"))
        or as_text(order.get("shippingMemo"))
    )
