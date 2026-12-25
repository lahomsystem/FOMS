"""네이버 상품주문 한 건에서 기본 값을 꺼낸다."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

KST = timezone(timedelta(hours=9))

#: 주문 생성에 반드시 있어야 하는 값(없으면 쓰레기 주문 대신 PENDING_REVIEW).
REQUIRED_FIELDS = ("external_id", "customer_name", "phone", "address", "product")

#: 신규 수집 대상 상태. 결제완료만 가져온다(스펙 §3.3 — 상품 필터는 없다).
COLLECTIBLE_STATUS = "PAYED"


class NaverMappingError(ValueError):
    """필수 값 누락·형식 불일치 — 주문을 만들지 않고 보류(PENDING_REVIEW) 로 남긴다."""


def _text(value: Any) -> str:
    """None/공백을 빈 문자열로 정규화한 문자열."""
    if value is None:
        return ""
    return str(value).strip()


#: 네이버 안심번호(0502·0503·0504·0505·0506·0507·0508 등 050X). 고객 실제 번호가 아니라
#: 주문 뒤 일정 기간이 지나면 끊기는 중계 번호다(사용자 11-05 핫픽스).
_SAFE_NUMBER_RE = re.compile(r"^050\d")


def _customer_phone(order: dict, shipping: dict) -> str:
    """고객 연락처 — 수취인 번호가 안심번호면 주문자 실제 번호를 쓴다."""
    tel1 = _text(shipping.get("tel1"))
    orderer_tel = _text(order.get("ordererTel"))
    if tel1 and _SAFE_NUMBER_RE.match(re.sub(r"\D", "", tel1)) and orderer_tel:
        return orderer_tel
    return tel1 or orderer_tel


def _int(value: Any) -> int:
    """금액류를 정수로. 콤마·소수점·빈 값을 견딘다(파싱 실패는 0)."""
    raw = _text(value).replace(",", "")
    if not raw:
        return 0
    try:
        return int(float(raw))
    except ValueError:
        return 0


def _bool(value: Any) -> bool:
    """참/거짓 값 정규화. 문자열 ``"false"``·``"0"`` 을 참으로 읽지 않는다.

    원본은 JSONB 를 왕복하면서 불리언이 문자열로 굳는 경우가 있다. ``bool("false")`` 는
    True 라서 그대로 쓰면 **송장 오류가 아닌 건이 오류로 뜬다**.
    """
    if isinstance(value, str):
        return value.strip().lower() not in ("", "false", "0", "no", "n")
    return bool(value)


def _known_int(source: dict, key: str) -> Optional[int]:
    """값이 **실제로 온 경우에만** 정수를 준다(키가 없거나 빈 값이면 None).

    "0 이 왔다"와 "안 왔다"를 가르기 위한 헬퍼다. 둘을 같이 0 으로 뭉개면 값이 없는
    원본이 "초기값 0"으로 읽혀 없는 부분취소가 생긴다.

    Args:
        source: 읽을 dict.
        key: 원본 필드명.

    Returns:
        정수(파싱 실패는 0), 값이 아예 없으면 None.
    """
    if not isinstance(source, dict) or key not in source:
        return None
    if _text(source.get(key)) == "":
        return None
    return _int(source.get(key))


def unwrap_detail(detail: dict) -> tuple[dict, dict, dict]:
    """상세 응답 1건을 ``(order, product_order, shipping_address)`` 로 푼다.

    네이버 응답은 ``{"order": {...}, "productOrder": {...}}`` 중첩이지만, 배치 조회 형태에
    따라 평평하게 오는 경우도 있어 양쪽을 모두 받아준다.

    Args:
        detail: ``product-orders/query`` 응답의 항목 1개.

    Returns:
        ``(order, productOrder, shippingAddress)`` — 없으면 빈 dict.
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
    """멱등 키(``productOrderId``)를 뽑는다. 없으면 빈 문자열."""
    _order, product_order, _shipping = unwrap_detail(detail)
    return _text(product_order.get("productOrderId"))


def parse_order_datetime(value: Any) -> tuple[str, Optional[str]]:
    """네이버 ISO 시각을 KST 기준 ``(YYYY-MM-DD, HH:MM)`` 으로 바꾼다.

    파싱 실패 시 날짜는 빈 문자열, 시각은 None 을 준다(호출자가 오늘 날짜로 대체).

    Args:
        value: ``2026-08-12T14:23:11.000+09:00`` 형태의 문자열.

    Returns:
        ``(날짜문자열, 시각문자열|None)``.
    """
    raw = _text(value)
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
    """``baseAddress`` + ``detailedAddress`` 를 하나의 주소 문자열로 결합한다."""
    base = _text(shipping.get("baseAddress"))
    detail = _text(shipping.get("detailedAddress"))
    return " ".join(part for part in (base, detail) if part).strip()


def extract_shipping_memo(detail: dict) -> str:
    """배송 요청사항(배송메모) 원문을 뽑는다.

    **실위치는 ``productOrder.shippingMemo`` 다** — 2026-08-14 스테이징 실수집 42건 전수
    조사로 확인했다(13건 비어 있지 않음). 초기 구현은 ``shippingAddress.shippingMemo`` 를
    읽었는데 그 키는 응답에 아예 없어서 **항상 빈 값**이었다(조용한 유실). 폴백 2개는
    응답이 평평하게 오는 경로와 주문 단위로 오는 변형 대비로 남긴다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        메모 원문(없으면 빈 문자열).
    """
    order, product_order, shipping = unwrap_detail(detail)
    return (
        _text(product_order.get("shippingMemo"))
        or _text(shipping.get("shippingMemo"))
        or _text(order.get("shippingMemo"))
    )
