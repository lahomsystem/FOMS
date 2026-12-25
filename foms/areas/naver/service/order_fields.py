"""네이버 상품주문을 우리 주문의 칸으로 옮긴다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.attribution import attribute_addons
from foms.areas.naver.service.claim_phase import extract_claim
from foms.areas.naver.service.constants import ADDON_PRODUCT_CLASS, SOURCE_MARKER, default_orderer_name
from foms.areas.naver.service.detail import (
    NaverMappingError,
    REQUIRED_FIELDS,
    customer_phone,
    as_int,
    as_text,
    build_address,
    extract_external_id,
    extract_shipping_memo,
    parse_order_datetime,
    unwrap_detail,
)


def _coupon_row(coupon: dict) -> dict:
    """쿠폰 한 장. 네이버와 우리가 나눠 내는 비율을 모르면 우리 부담액도 비워 둔다."""
    discount = as_int(coupon.get("couponDiscountAmount"))
    # 네이버가 내는 비율(%). 100 이면 정산액이 그대로고 0 이면 우리 정산액이 깎인다.
    raw_ratio = coupon.get("naverBurdenRatio")
    ratio = as_int(raw_ratio) if raw_ratio is not None else None
    seller_burden = None
    if ratio is not None:
        seller_burden = int(round(discount * (100 - ratio) / 100))
    return {
        "class_code": as_text(coupon.get("couponClassCode")),
        "discount_amount": discount,
        # 같은 쿠폰이 상품주문마다 되풀이될 때 한 장인지 여러 장인지 가리는 값이다.
        "publish_number": as_text(coupon.get("couponPublishNumber")),
        "naver_burden_ratio": ratio,
        "seller_burden_amount": seller_burden,
    }


def _card_promotion(promotion: Any) -> dict | None:
    """카드사가 부담하는 할인. 상품 금액은 깎이지 않는다."""
    if not isinstance(promotion, dict):
        return None
    return {
        "name": as_text(promotion.get("promotionName")),
        "card_company": as_text(promotion.get("cardCompanyName")),
        "apply_amount": as_int(promotion.get("promotionApplyAmount")),
    }


def build_payment_info(detail: dict) -> dict:
    """결제와 금액의 자세한 값을 뽑는다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        결제 시각 · 수단 · 단가 · 할인 · 쿠폰 · 정산 예정액(없으면 빈 값이나 0).
    """
    order, product_order, _shipping = unwrap_detail(detail)
    coupons = product_order.get("appliedCoupons")
    if not isinstance(coupons, list):
        coupons = []
    return {
        "paid_at": as_text(order.get("paymentDate")),
        "means": as_text(order.get("paymentMeans")),
        "location_type": as_text(order.get("payLocationType")),
        "card_promotion": _card_promotion(product_order.get("appliedCardPromotion")),
        "unit_price": as_int(product_order.get("unitPrice")),
        "option_price": as_int(product_order.get("optionPrice")),
        "product_discount_amount": as_int(product_order.get("productDiscountAmount")),
        "expected_settlement_amount": as_int(product_order.get("expectedSettlementAmount")),
        "coupons": [_coupon_row(coupon) for coupon in coupons if isinstance(coupon, dict)],
    }


def _parties(order: dict, shipping: dict) -> dict:
    """받는 사람 · 발주사 · 주문한 사람. 대신 주문하면 받는 사람과 주문한 사람이 다르다."""
    return {
        "customer": {
            "name": as_text(shipping.get("name")) or as_text(order.get("ordererName")),
            "phone": customer_phone(order, shipping),
            # 첫 번호로 연락이 안 될 때 쓰는 번호.
            "phone2": as_text(shipping.get("tel2")),
        },
        "orderer": {"name": default_orderer_name()},
        "buyer": {
            "name": as_text(order.get("ordererName")),
            "phone": as_text(order.get("ordererTel")),
        },
    }


def _site(shipping: dict) -> dict:
    """시공 주소. 상세 주소까지 합친 글을 두 칸에 똑같이 넣고 상세 칸은 비운다.

    주문 화면이 전체 주소 뒤에 상세 칸을 이어 붙이므로, 상세 칸을 채우면 동 · 호수가 두 번 나온다.
    """
    address = build_address(shipping)
    return {
        "address_full": address,
        "address_main": address,
        "address_detail": "",
        "zip_code": as_text(shipping.get("zipCode")),
    }


def _single_item(product_order: dict) -> dict:
    """상품주문 1건을 품목 한 줄로 만든다. 규격과 색상은 사람이 옵션 글을 보고 채운다."""
    return {
        "product_name": as_text(product_order.get("productName")),
        "name": as_text(product_order.get("productName")),
        "options": as_text(product_order.get("productOption")),
        "quantity": as_int(product_order.get("quantity")) or 1,
        "price": as_int(product_order.get("totalPaymentAmount")),
    }


def _naver_values(detail: dict) -> dict:
    """네이버에만 있는 값. 다른 채널과 섞이지 않게 한 칸에 모은다."""
    order, product_order, shipping = unwrap_detail(detail)
    return {
        "product_order_id": as_text(product_order.get("productOrderId")),
        "order_no": as_text(order.get("orderId")),
        "product_order_status": as_text(product_order.get("productOrderStatus")),
        "shipping_due_date": as_text(product_order.get("shippingDueDate")),
        "seller_product_code": as_text(product_order.get("sellerProductCode")),
        "shipping_memo": extract_shipping_memo(detail),
        "product_id": as_text(product_order.get("productId")),
        "original_product_id": as_text(product_order.get("originalProductId")),
        "item_no": as_text(product_order.get("itemNo")),
        "inflow_path": as_text(product_order.get("inflowPath")),
        "claim": extract_claim(detail),
        "payment": build_payment_info(detail),
        # 참고로만 남긴다. 주문의 좌표는 주소를 찾아서 따로 채운다.
        "longitude": shipping.get("longitude"),
        "latitude": shipping.get("latitude"),
    }


def build_structured_data(detail: dict) -> dict:
    """상품주문 1건으로 주문 문서(``structured_data``)를 만든다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        주문 화면과 검색이 읽는 자리에 맞춘 문서.
    """
    order, product_order, shipping = unwrap_detail(detail)
    return {
        "source": SOURCE_MARKER,
        "parties": _parties(order, shipping),
        "site": _site(shipping),
        "items": [_single_item(product_order)],
        "naver": _naver_values(detail),
    }


def build_order_fields(detail: dict, *, today: str) -> dict[str, Any]:
    """주문 표의 칸에 넣을 값을 만든다. 좌표는 넣지 않는다(주소로 찾아서 따로 채운다).

    Args:
        detail: 상품주문 상세 1건.
        today: 주문 시각을 읽지 못했을 때 쓸 접수일(``YYYY-MM-DD``).

    Returns:
        ``Order`` 의 칸 이름과 값.
    """
    order, product_order, shipping = unwrap_detail(detail)
    received_date, received_time = parse_order_datetime(order.get("orderDate"))
    return {
        "received_date": received_date or today,
        "received_time": received_time,
        "customer_name": as_text(shipping.get("name")) or as_text(order.get("ordererName")),
        "phone": customer_phone(order, shipping),
        "address": build_address(shipping),
        "product": as_text(product_order.get("productName")),
        "options": as_text(product_order.get("productOption")) or None,
        "payment_amount": as_int(product_order.get("totalPaymentAmount")),
        "status": "RECEIVED",
        "is_regional": False,
    }


def map_detail(detail: dict, *, today: str) -> tuple[str, dict[str, Any], dict]:
    """상품주문 1건을 주문으로 만들 값 세 가지로 옮긴다.

    Args:
        detail: 상품주문 상세 1건.
        today: 주문 시각을 읽지 못했을 때 쓸 접수일(``YYYY-MM-DD``).

    Returns:
        ``(external_id, order_fields, structured_data)``.

    Raises:
        NaverMappingError: 꼭 있어야 하는 값이 없을 때. 부른 쪽은 주문을 만들지 않고
            확인 대기(``PENDING_REVIEW``)로 남긴다.
    """
    external_id = extract_external_id(detail)
    order_fields = build_order_fields(detail, today=today)
    candidates = {"external_id": external_id, **order_fields}
    missing = [name for name in REQUIRED_FIELDS if not as_text(candidates.get(name))]
    if missing:
        raise NaverMappingError(f"필수 값 누락: {', '.join(missing)}")
    return (external_id, order_fields, build_structured_data(detail))


def group_key(detail: dict) -> tuple[str, str, str]:
    """같은 집인지 가리는 열쇠. ``(네이버 주문번호, 받는 사람 전화, 주소)`` 다.

    주문번호가 같아도 나눠 보내면 받는 곳이 다를 수 있다. 주문번호만으로 묶으면 남의 주소로 시공을 나간다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        같으면 한 주문으로 묶어도 되는 값.
    """
    order, _product_order, shipping = unwrap_detail(detail)
    return (
        as_text(order.get("orderId")),
        as_text(shipping.get("tel1")),
        build_address(shipping),
    )


#: 열쇠의 세 값을 잇는 글자. 주소나 이름에 나올 수 없는 제어 문자여야 다른 집이 섞이지 않는다.
GROUP_KEY_SEP = "\x1f"

#: 열쇠를 담는 칸의 길이. 넘치면 뒤쪽 주소를 자른다. 같은 집은 잘라도 같은 글이 된다.
GROUP_KEY_MAX_LEN = 200


def group_key_text(detail: dict) -> str:
    """:func:`group_key` 를 DB 칸에 넣을 글로 만든다. SQL 로 집을 셀 때 쓴다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        같은 집이면 같은 글. 세 값이 모두 비면 빈 문자열이다.
    """
    order_no, tel, address = group_key(detail)
    if not (order_no or tel or address):
        return ""
    raw = GROUP_KEY_SEP.join((order_no, tel, address))
    return raw[:GROUP_KEY_MAX_LEN]


def _join_options(main_option: str, addon_options: list[str]) -> str:
    """본품 옵션과 추가옵션을 줄바꿈으로 이어 한 칸에 담는다."""
    parts = [line for line in ([main_option] + list(addon_options)) if line]
    return "\n".join(parts)


def is_addon_detail(detail: dict) -> bool:
    """이 상품주문이 추가옵션인지.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        추가옵션이면 True. 구분 값이 없는 옛 원본은 본품으로 본다.
    """
    _order, product_order, _shipping = unwrap_detail(detail)
    return as_text(product_order.get("productClass")) == ADDON_PRODUCT_CLASS


def split_main_groups(details: list[dict], *,
                      fallback_index: int = 0) -> list[tuple[dict, list[dict]]]:
    """상세 목록을 본품과 그 본품의 추가옵션으로 묶는다.

    어느 본품의 옵션인지는 화면과 같은 함수(:func:`attribution.attribute_addons`)로 정한다.

    Args:
        details: 같은 집의 상세 목록(가져온 차례 그대로).
        fallback_index: 어느 본품 것인지 모르는 옵션을 붙일 본품의 차례. 금액이 빠지지 않게
            어딘가에는 붙인다.

    Returns:
        ``[(본품, [추가옵션, ...]), ...]``. 본품이 나온 차례 그대로다.
        본품이 하나도 없으면 첫 건을 본품으로 삼는다.
    """
    rows = []
    for detail in details:
        _order, product_order, _shipping = unwrap_detail(detail)
        rows.append({
            "is_main": not is_addon_detail(detail),
            "product_name": as_text(product_order.get("productName")),
            "option_text": as_text(product_order.get("productOption")),
        })
    main_indexes = [i for i, row in enumerate(rows) if row["is_main"]]
    if not main_indexes:
        return [(details[0], list(details[1:]))] if details else []

    owners = attribute_addons(rows)
    buckets: dict[int, list[dict]] = {index: [] for index in main_indexes}
    default_main = main_indexes[min(fallback_index, len(main_indexes) - 1)]
    for index, detail in enumerate(details):
        if rows[index]["is_main"]:
            continue
        owner, _reason = owners[index]
        buckets[owner if owner in buckets else default_main].append(detail)
    return [(details[index], buckets[index]) for index in main_indexes]


def _price(detail: dict) -> int:
    """상품주문 1건의 결제 금액."""
    return as_int(unwrap_detail(detail)[1].get("totalPaymentAmount"))


def _addon_row(addon: dict) -> dict:
    """본품 줄에 딸려 두는 추가옵션 한 건."""
    _order, product_order, _shipping = unwrap_detail(addon)
    return {
        "product_name": as_text(product_order.get("productName")),
        "options": as_text(product_order.get("productOption")),
        "quantity": as_int(product_order.get("quantity")) or 1,
        "price": as_int(product_order.get("totalPaymentAmount")),
        "naver_product_order_id": as_text(product_order.get("productOrderId")),
    }


def _main_item(main: dict, addons: list[dict]) -> dict:
    """본품 하나를 품목 한 줄로 만든다. 금액은 딸린 추가옵션까지 더한 값이다."""
    _order, product_order, _shipping = unwrap_detail(main)
    name = as_text(product_order.get("productName"))
    addon_rows = [_addon_row(addon) for addon in addons]
    return {
        "product_name": name,
        "name": name,
        "options": _join_options(as_text(product_order.get("productOption")), _addon_options(addon_rows)),
        "quantity": as_int(product_order.get("quantity")) or 1,
        "price": _price(main) + sum(row["price"] for row in addon_rows),
        "naver_product_order_id": as_text(product_order.get("productOrderId")),
        "naver_role": "main",
        "naver_addons": addon_rows,
    }


def _addon_options(addon_rows: list[dict]) -> list[str]:
    """추가옵션마다 ``이름: 옵션`` 한 줄. 옵션 글이 없는 것은 뺀다."""
    return [f"{row['product_name']}: {row['options']}" for row in addon_rows if row["options"]]


def _option_lines(main: dict, item: dict, *, with_name: bool) -> list[str]:
    """주문의 옵션 칸에 넣을 줄. 본품 옵션이 먼저고 추가옵션이 뒤따른다."""
    option = as_text(unwrap_detail(main)[1].get("productOption"))
    lines = []
    if option:
        lines.append(f"{item['name']}: {option}" if with_name else option)
    return lines + _addon_options(item["naver_addons"])


def _joined_memos(details: list[dict]) -> str:
    """서로 다른 배송 요청사항을 빠짐없이 줄바꿈으로 잇는다."""
    memos: list[str] = []
    for detail in details:
        memo = extract_shipping_memo(detail)
        if memo and memo not in memos:
            memos.append(memo)
    return "\n".join(memos)


def map_group(details: list[dict], *, today: str) -> tuple[dict[str, Any], dict]:
    """같은 집의 상품주문 여러 건을 주문 1건으로 옮긴다.

    고객 · 주소 · 접수 시각은 금액이 가장 큰 상품주문에서 가져온다. 금액이 같으면 먼저 온 것이다.
    품목은 본품만 만들고 추가옵션은 그 본품 줄에 딸려 둔다. 그래서 품목 금액의 합이 묶음 합계와 같다.

    Args:
        details: :func:`group_key` 가 같은 상세 목록(1건 이상).
        today: 주문 시각을 읽지 못했을 때 쓸 접수일(``YYYY-MM-DD``).

    Returns:
        ``(order_fields, structured_data)``.

    Raises:
        NaverMappingError: 목록이 비었거나 대표 건에 꼭 있어야 하는 값이 없을 때.
    """
    if not details:
        raise NaverMappingError("묶을 상세가 없다")
    lead_index = min(range(len(details)), key=lambda index: (-_price(details[index]), index))
    lead = details[lead_index]
    _external_id, order_fields, structured = map_detail(lead, today=today)

    total = sum(_price(detail) for detail in details)
    order_fields["payment_amount"] = total
    several = len(details) > 1
    if several:
        order_fields["product"] = f"{order_fields['product']} 외 {len(details) - 1}건"

    lead_first = sorted(split_main_groups(details), key=lambda pair: pair[0] is not lead)
    items = []
    option_lines: list[str] = []
    for main, addons in lead_first:
        item = _main_item(main, addons)
        items.append(item)
        option_lines.extend(_option_lines(main, item, with_name=several))
    structured["items"] = items
    structured["totals"] = {"items_total": total}
    order_fields["options"] = "\n".join(option_lines) or None

    naver = structured["naver"]
    naver["product_order_ids"] = [
        as_text(unwrap_detail(detail)[1].get("productOrderId")) for detail in details
    ]
    naver["grouped_count"] = len(details)
    naver["shipping_memo"] = _joined_memos([lead, *details[:lead_index], *details[lead_index + 1:]])
    return (order_fields, structured)
