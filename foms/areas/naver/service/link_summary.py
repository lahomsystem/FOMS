"""네이버 주문 한 집을 한눈에 보이게 간추린다."""

from __future__ import annotations

import logging

from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.axes import extract_place_status
from foms.areas.naver.service.claim_phase import extract_claim, is_money_back_claim
from foms.areas.naver.service.constants import CHANNEL
from foms.areas.naver.service.detail import NaverMappingError, unwrap_detail
from foms.areas.naver.service.link_state import household_key
from foms.areas.naver.service.order_fields import build_payment_info
from models import ExternalOrderLink

logger = logging.getLogger(__name__)


def summarize_link_household(session: Session, *, link_id: int,
                             relations: Optional[tuple[str, ...]] = None) -> dict[str, Any]:
    """이력에 남길 **집** 요약 — 외부 주문번호·상품주문 건수·금액 합계 (스펙 2026-08-24 R3).

    붙이기·되돌리기 라우트가 주문 변경 이력(``OrderEvent``)에 적을 숫자를 만든다. 집 판정을
    라우트에서 다시 짜면 화면·발주확인과 어긋난 숫자가 이력에 박히므로(집 세기 SSOT 이탈),
    붙이기와 **같은** 묶음 함수(:func:`_group_siblings_for_attach`)를 그대로 쓴다.

    **변경 전에 부른다.** 되돌리기는 ``relation`` 을 ``NEW`` 로 되돌리므로 뒤에 부르면 관계값도
    대상 집합도 이미 사라져 있다.

    Args:
        session: DB 세션(읽기만 한다).
        link_id: 기준 수집 링크 id.
        relations: 셀 관계값(``None`` 이면 집 전체 — 붙이기는 집이 통째로 움직인다).
            되돌리기는 :data:`ATTACHABLE_RELATIONS` 만 걷어내므로 같은 값을 넘긴다.

    Returns:
        ``{"external_order_no", "relation", "product_order_count", "amount_total"}``.
        링크가 없으면 빈 요약(건수 0)을 돌려준다 — 이력 기록이 붙이기를 깨지 않는다.
    """
    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )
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
    """붙이기·되돌리기 대상 묶음 — 같은 **집**의 링크 전부.

    승격용 :func:`_group_siblings` 는 **주문이 없는** 링크만 모은다(부분 생성 방어). 붙이기는
    반대로 이미 같은 주문에 붙은 형제까지 함께 다뤄야 되돌리기가 반쪽이 되지 않는다.

    주문번호로만 묶으면 안 된다 — 분할배송(같은 주문번호·다른 주소)에서 A집을 붙이면
    B집 링크까지 남의 주문으로 넘어가고 큐에서 사라진다. 집 판정은 화면·발주확인과
    같은 규칙(:func:`fulfillment.household_key` = ``mapping.group_key``)을 쓴다.
    """

    order_no = (link.external_order_no or "").strip()
    if not order_no:
        return [link]
    rows = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == CHANNEL,
                ExternalOrderLink.external_order_no == order_no)
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )
    base_key = household_key(link)
    same_house = [row for row in rows if household_key(row) == base_key]
    return same_house or [link]


def summarize_snapshot(raw_snapshot: Any) -> dict[str, Any]:
    """목록 표시용 요약(고객·제품·수량·금액·옵션 원문)을 원본에서 뽑는다.

    주문이 아직 없어도 사람이 무엇을 받았는지 보고 판단할 수 있어야 한다. 매핑이 실패하는
    원본도 있으므로 **실패해도 빈 값으로 돌려준다**(목록이 통째로 죽으면 안 된다).

    Args:
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.

    Returns:
        dict: ``customer_name``·``product``·``options``·``quantity``·``amount``·``order_date``
        + 클레임 표시(``claim_*``) + 발주 상태(``place_*`` — T16-A).
    """
    empty = {"customer_name": "", "product": "", "options": "",
             "quantity": None, "amount": None, "order_date": "",
             "claim_label": "", "claim_blocking": False, "claim_money_back": False,
             # 원본이 없거나 깨졌으면 "발주확인 여부를 모른다" — 완료로 읽지 않는다.
             "place_status": "", "place_label": "", "place_confirmed": False,
             "shipping_due": "",
             # 쿠폰 축(2026-08-25). 원본이 깨졌으면 "쿠폰 없음"이 아니라 **모름**이다 —
             # 0 장으로 단정하면 화면이 "쿠폰 없음"이라고 거짓말한다.
             "coupon_known": False, "coupon_count": 0,
             "coupon_discount": 0, "coupon_seller_burden": 0}
    if not isinstance(raw_snapshot, dict) or not raw_snapshot:
        return empty
    try:
        from foms.services.integrations.naver_commerce.mapping import unwrap_detail

        _order, product_order, shipping = unwrap_detail(raw_snapshot)
    except (NaverMappingError, ValueError, TypeError, AttributeError) as exc:
        logger.warning("[NAVER] 목록 요약 실패(빈 값으로 표시): %s", exc)
        return empty

    product_order = product_order or {}
    shipping = shipping or {}
    quantity = product_order.get("quantity")
    amount = product_order.get("totalPaymentAmount")
    claim = extract_claim(raw_snapshot)
    place = extract_place_status(raw_snapshot)
    return {
        "customer_name": str(shipping.get("name") or "").strip(),
        "product": str(product_order.get("productName") or "").strip(),
        "options": str(product_order.get("productOption") or "").strip(),
        "quantity": int(quantity) if isinstance(quantity, int) else None,
        "amount": int(amount) if isinstance(amount, int) else None,
        "order_date": str((_order or {}).get("orderDate") or "")[:10],
        # 목록에서도 취소 건을 알아볼 수 있어야 한다(빈 문자열이면 정상 주문).
        "claim_label": claim["label"],
        "claim_blocking": claim["blocking"],
        # 배지를 빨강으로 칠할 축(2026-09-03). "진행 중인가"(blocking)가 아니라 **돈이
        # 되돌아가는가**로 칠한다 — 끝난 취소도 빨강이고(회색으로 식히면 목록에서 평범한
        # 집과 안 갈린다), 거부는 빨강이 아니다(주문·결제가 살아 있다 — R-8).
        "claim_money_back": is_money_back_claim(claim),
        # 발주확인 여부는 수집 시점 원본에 이미 들어온다 — 네이버 호출 0회로 표시한다(T16-A).
        "place_status": place["status"],
        "place_label": place["label"],
        "place_confirmed": place["confirmed"],
        "shipping_due": place["shipping_due"][:10],
        # 쿠폰 — 담당자가 금액을 볼 때 같이 봐야 하는 사실이다. 장수·할인액만이 아니라
        # **판매자 부담분**을 따로 낸다: 네이버 100% 부담 쿠폰은 우리 정산액을 깎지 않는다.
        **_coupon_facts(raw_snapshot),
    }


def _coupon_facts(raw_snapshot: Any) -> dict[str, Any]:
    """이 상품주문에 적용된 쿠폰 요약 (2026-08-25).

    Args:
        raw_snapshot: ``ExternalOrderLink.raw_snapshot``.

    Returns:
        ``coupon_known``(원본을 읽었는가) · ``coupon_count`` · ``coupon_discount``
        · ``coupon_seller_burden``. 부담 비율이 없는 쿠폰은 부담액에 더하지 않는다
        (모르는 값을 0 으로 세면 "우리 부담 없음"으로 읽힌다).
    """

    unknown = {"coupon_known": False, "coupon_count": 0,
               "coupon_discount": 0, "coupon_seller_burden": 0}
    try:
        _order, product_order, _shipping = unwrap_detail(raw_snapshot)
        # 상품주문으로 보이지 않으면 **읽은 게 아니다.** 여기서 0 장을 돌려주면 화면이
        # "쿠폰 사용 안 함" 이라고 단정하는데, 사실 원본은 그 말을 한 적이 없다.
        # 판정은 `productOrderId` 로 한다 — 실데이터 250건 전부가 갖고 있고,
        # `unwrap_detail` 은 낯선 dict 를 그대로 상품주문 취급해 돌려주기 때문이다.
        if not isinstance(product_order, dict) or not product_order.get("productOrderId"):
            return unknown
        coupons = build_payment_info(raw_snapshot)["coupons"]
    except (NaverMappingError, ValueError, TypeError, AttributeError, KeyError) as exc:
        logger.warning("[NAVER] 쿠폰 요약 실패(모름으로 표시): %s", exc)
        return unknown
    return {
        "coupon_known": True,
        "coupon_count": len(coupons),
        "coupon_discount": sum(int(row["discount_amount"] or 0) for row in coupons),
        "coupon_seller_burden": sum(int(row["seller_burden_amount"] or 0)
                                    for row in coupons
                                    if row.get("seller_burden_amount") is not None),
    }
