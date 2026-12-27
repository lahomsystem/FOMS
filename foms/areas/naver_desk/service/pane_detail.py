"""네이버 원본 한 건과 우리 주문의 지금 값을 나란히 볼 수 있게 모은다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_phase import extract_claim, is_money_back_claim
from foms.areas.naver.service.claim_state import is_partial_canceled
from foms.areas.naver.service.constants import SELLER_CENTER_URL
from foms.areas.naver.service.detail import extract_shipping_memo, unwrap_detail
from foms.areas.naver.service.link_summary import summarize_link_household
from foms.areas.naver.service.order_candidates import find_order_candidates
from foms.areas.naver.service.order_fields import build_payment_info
from foms.areas.naver.service.repay_marks import DISCARDABLE_STATUSES
from foms.areas.naver.service.repay_reconcile import attach_reconcile_plans
from foms.areas.naver_desk.service.axis_views import dispatch_result_view, place_view, return_axis_view
from foms.services.datetime_kst import format_datetime_kst
from models import ExternalOrderLink, Order


def pane_detail(db: Any, link: ExternalOrderLink, *, edit_url: str, with_candidates: bool) -> dict[str, Any]:
    """연결 줄 한 건의 네이버 원본 · 처리 상태 · 우리 주문 값.

    규격은 옵션 글에서 뽑지 않는다. 사람이 원문을 읽고 주문 고치기 화면에 넣으므로 원문을 그대로 준다.

    Args:
        db: DB 세션.
        link: 펼칠 연결 줄.
        edit_url: 붙은 주문을 고치는 화면의 주소. 붙은 주문이 없으면 빈 문자열.
        with_candidates: 붙일 만한 기존 주문도 찾을지. 붙이기가 없는 읽기 전용 화면은 거짓으로 불러 조회를 아낀다.
    """
    order = db.get(Order, int(link.order_id)) if link.order_id else None
    candidates = _candidates(db, link) if with_candidates else []
    household = summarize_link_household(db, link_id=int(link.id))
    return {
        "link_id": link.id,
        "external_id": link.external_id,
        "created_at": format_datetime_kst(link.created_at),
        "order_id": link.order_id,
        "sync_status": link.sync_status,
        "naver": _naver_values(link.raw_snapshot or {}),
        **_progress_values(link, order, edit_url),
        "relation": link.relation,
        # 저절로 붙이지 않는다. 근거와 함께 보여 주고 사람이 고른다.
        "candidates": candidates,
        "household": household,
        "seller_center_url": SELLER_CENTER_URL,
        "payment": build_payment_info(link.raw_snapshot or {}),
        "foms": _foms_values(order),
    }


def _candidates(db: Any, link: ExternalOrderLink) -> list[dict[str, Any]]:
    """붙일 만한 기존 주문. 고를 때마다 서버에 묻지 않도록 주문마다 정리할 일을 미리 싣는다."""
    candidates = find_order_candidates(db, link)
    if candidates:
        attach_reconcile_plans(db, candidates)
    return candidates


def _naver_values(raw: dict[str, Any]) -> dict[str, Any]:
    """네이버 원본에서 읽은 상품 · 주문한 사람 · 받는 사람."""
    naver_order, product_order, shipping = unwrap_detail(raw)
    return {
        "product_name": product_order.get("productName"),
        "option": product_order.get("productOption"),
        "quantity": product_order.get("quantity"),
        "amount": product_order.get("totalPaymentAmount"),
        "seller_product_code": product_order.get("sellerProductCode"),
        "shipping_due_date": product_order.get("shippingDueDate"),
        "orderer_name": naver_order.get("ordererName"),
        "orderer_tel": naver_order.get("ordererTel"),
        "recipient_name": shipping.get("name"),
        "recipient_tel": shipping.get("tel1"),
        "address": " ".join(
            part for part in (shipping.get("baseAddress"), shipping.get("detailedAddress")) if part
        ).strip(),
        "shipping_memo": extract_shipping_memo(raw),
        "recipient_tel2": shipping.get("tel2"),
        "product_id": product_order.get("productId"),
        "inflow_path": product_order.get("inflowPath"),
    }


def _progress_values(link: ExternalOrderLink, order: Optional[Order], edit_url: str) -> dict[str, Any]:
    """발주확인 · 발송 · 취소 · 반품이 어디까지 됐는지."""
    claim = extract_claim(link.raw_snapshot or {})
    return {
        # 여기에 시각이 적힌 일은 네이버에 다시 보내지 않는다.
        "fulfillment": (link.triage_state or {}).get("fulfillment") or {},
        # 우리가 일부만 취소한 줄이면 이 줄의 취소를 집 전체의 취소로 읽지 않는다. 같은 집의 어느 줄로 열어도 단추가 같아야 한다.
        "partial_canceled": is_partial_canceled(link),
        # 화면 안내에만 쓴다. 되돌릴 때 사유가 꼭 있어야 하는지는 되돌리는 쪽이 같은 상수로 다시 본다.
        "undo_needs_reason": bool(order is not None
                                  and str(order.status or "") not in DISCARDABLE_STATUSES),
        "edit_url": edit_url,
        # ``money_back`` 은 배지를 빨갛게 할지다. 끝난 취소는 빨갛고 거부된 취소는 아니다.
        "claim": {**claim, "money_back": is_money_back_claim(claim)},
        "dispatch": dispatch_result_view(link),
        "return_axis": return_axis_view(link),
        "place": place_view(link),
    }


def _foms_values(order: Optional[Order]) -> dict[str, Any]:
    """우리 주문의 지금 값. 붙은 주문이 없으면 모두 None 이다."""
    names = ("customer_name", "phone", "address", "product", "options", "payment_amount")
    return {
        **{name: getattr(order, name, None) for name in names},
        # 담당자는 네이버에 없는 값이다. 정하지 않았으면 화면에 내지 않는다.
        "manager_name": (getattr(order, "manager_name", None) or "").strip() or None,
    }
