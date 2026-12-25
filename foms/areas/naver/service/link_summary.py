"""네이버 주문 한 집을 한눈에 보이게 간추린다."""

from __future__ import annotations

import logging
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.axes import extract_place_status
from foms.areas.naver.queries.household_links import link_by_id, links_with_order_no
from foms.areas.naver.service.claim_phase import extract_claim, is_money_back_claim
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.detail import NaverMappingError, unwrap_detail
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.order_fields import build_payment_info
from models import ExternalOrderLink

logger = logging.getLogger(__name__)


def summarize_link_household(session: Session, *, link_id: int,
                             relations: Optional[tuple[str, ...]] = None) -> dict[str, Any]:
    """주문 변경 이력에 적을 한 집의 주문번호 · 상품주문 수 · 금액 합계.

    되돌리기는 관계를 ``NEW`` 로 바꾸므로 바꾸기 전에 부른다.

    Args:
        relations: 셀 관계. 비우면 집 전체를 센다.

    Returns:
        ``{"external_order_no", "relation", "product_order_count", "amount_total"}``. 연결 줄이 없으면 건수 0.
    """
    link = link_by_id(session, link_id, channel=CHANNEL)
    if link is None:
        return {"external_order_no": "", "relation": "",
                "product_order_count": 0, "amount_total": 0}

    rows = _group_siblings_for_attach(session, link)
    if relations is not None:
        rows = [row for row in rows if row.relation in relations]
    total = 0
    for row in rows:
        amount = summarize_snapshot(row.raw_snapshot).get("amount")
        total += int(amount) if isinstance(amount, int) else 0
    return {
        "external_order_no": (link.external_order_no or "").strip(),
        "relation": (link.relation or "").strip(),
        "product_order_count": len(rows),
        "amount_total": total,
    }


def _group_siblings_for_attach(session: Session,
                               link: ExternalOrderLink) -> list[ExternalOrderLink]:
    """같은 집의 연결 줄 전부. 이미 주문에 붙은 줄도 함께 모아야 되돌리기가 반쪽이 되지 않는다.

    주문번호만 보면 주소가 다른 집까지 묶이므로 :func:`household_key` 로 한 번 더 거른다.
    """
    order_no = (link.external_order_no or "").strip()
    if not order_no:
        return [link]
    rows = links_with_order_no(session, order_no, channel=CHANNEL)
    base_key = household_key(link)
    same_house = [row for row in rows if household_key(row) == base_key]
    return same_house or [link]


#: 원본이 없거나 깨졌을 때의 요약. 발주 여부와 쿠폰은 '없음'이 아니라 '모름'이다.
_UNKNOWN_COUPON = {"coupon_known": False, "coupon_count": 0,
                   "coupon_discount": 0, "coupon_seller_burden": 0}
_EMPTY_SUMMARY = {"customer_name": "", "product": "", "options": "",
                  "quantity": None, "amount": None, "order_date": "",
                  "claim_label": "", "claim_blocking": False, "claim_money_back": False,
                  "place_status": "", "place_label": "", "place_confirmed": False,
                  "shipping_due": "", **_UNKNOWN_COUPON}


def summarize_snapshot(raw_snapshot: Any) -> dict[str, Any]:
    """목록에 보여 줄 고객 · 제품 · 금액 · 취소 · 발주 · 쿠폰 요약을 원본에서 뽑는다.

    원본 한 건이 깨져도 목록 전체가 멈추지 않도록 빈 요약을 돌려준다.
    """
    if not isinstance(raw_snapshot, dict) or not raw_snapshot:
        return dict(_EMPTY_SUMMARY)
    try:
        order, product_order, shipping = unwrap_detail(raw_snapshot)
    except (NaverMappingError, ValueError, TypeError, AttributeError) as exc:
        logger.warning("[NAVER] 목록 요약 실패(빈 값으로 표시): %s", exc)
        return dict(_EMPTY_SUMMARY)

    return {
        **_product_facts(order or {}, product_order or {}, shipping or {}),
        **_claim_and_place_facts(raw_snapshot),
        **_coupon_facts(raw_snapshot),
    }


def _product_facts(order: dict[str, Any], product_order: dict[str, Any],
                   shipping: dict[str, Any]) -> dict[str, Any]:
    """누가 무엇을 얼마에 언제 샀는가."""
    quantity = product_order.get("quantity")
    amount = product_order.get("totalPaymentAmount")
    return {
        "customer_name": str(shipping.get("name") or "").strip(),
        "product": str(product_order.get("productName") or "").strip(),
        "options": str(product_order.get("productOption") or "").strip(),
        "quantity": int(quantity) if isinstance(quantity, int) else None,
        "amount": int(amount) if isinstance(amount, int) else None,
        "order_date": str(order.get("orderDate") or "")[:10],
    }


def _claim_and_place_facts(raw_snapshot: Any) -> dict[str, Any]:
    """취소 · 반품 표시와 발주확인 상태. ``claim_money_back`` 은 끝난 취소에도 참이고 거부에는 거짓이다."""
    claim = extract_claim(raw_snapshot)
    place = extract_place_status(raw_snapshot)
    return {
        "claim_label": claim["label"],
        "claim_blocking": claim["blocking"],
        "claim_money_back": is_money_back_claim(claim),
        "place_status": place["status"],
        "place_label": place["label"],
        "place_confirmed": place["confirmed"],
        "shipping_due": place["shipping_due"][:10],
    }


def _coupon_facts(raw_snapshot: Any) -> dict[str, Any]:
    """이 상품주문에 쓴 쿠폰 요약.

    Returns:
        ``coupon_known``(원본을 읽었는가) · ``coupon_count`` · ``coupon_discount`` · ``coupon_seller_burden``.
        부담 비율을 모르는 쿠폰은 판매자 부담액에 더하지 않는다.
    """
    try:
        _order, product_order, _shipping = unwrap_detail(raw_snapshot)
        # 낯선 원본도 상품주문으로 돌아온다. 번호가 없으면 읽지 못한 것으로 본다.
        if not isinstance(product_order, dict) or not product_order.get("productOrderId"):
            return dict(_UNKNOWN_COUPON)
        coupons = build_payment_info(raw_snapshot)["coupons"]
    except (NaverMappingError, ValueError, TypeError, AttributeError, KeyError) as exc:
        logger.warning("[NAVER] 쿠폰 요약 실패(모름으로 표시): %s", exc)
        return dict(_UNKNOWN_COUPON)
    return {
        "coupon_known": True,
        "coupon_count": len(coupons),
        "coupon_discount": sum(int(row["discount_amount"] or 0) for row in coupons),
        "coupon_seller_burden": sum(int(row["seller_burden_amount"] or 0)
                                    for row in coupons
                                    if row.get("seller_burden_amount") is not None),
    }
