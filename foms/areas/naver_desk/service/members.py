"""묶음 안 상품주문 줄과 금액 · 쿠폰 · 발송 수를 만든다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.axes import extract_partial_cancel
from foms.areas.naver.service.claim_phase import (
    CLAIM_PHASE_PROGRESS,
    CLAIM_PHASE_REQUESTED,
    extract_claim,
    is_money_back_claim,
)
from foms.areas.naver.service.claim_state import cancel_sendable, return_sendable
from foms.areas.naver.service.detail import unwrap_detail
from foms.areas.naver.service.household import product_class_known
from foms.areas.naver.service.link_state import naver_dispatched_at
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver.service.order_fields import is_addon_detail
from foms.areas.naver.service.run_view import dispatch_time_text
from foms.areas.naver_desk.queries.member_links import links_by_id
from models import ExternalOrderLink


def link_payment_amount(link: ExternalOrderLink) -> int:
    """상품주문 한 건의 결제 금액(원). 값이 없거나 숫자가 아니면 0 이다.

    결제할 때의 값이라 부분 환불이나 배송비가 있으면 돌려줄 금액과 다르다. 화면도 환불액이 아니라 결제 금액이라고 적는다.
    """

    _, product_order, _ = unwrap_detail(link.raw_snapshot or {})
    amount = (product_order or {}).get("totalPaymentAmount")
    return int(amount) if isinstance(amount, int) else 0


def _member_claim_view(link: ExternalOrderLink) -> dict[str, Any]:
    """상품주문 한 건의 취소 · 반품 칸.

    집 배지는 집 전체를 모은 값이라 네 건 가운데 어느 것이 반품됐는지는 이 칸만 말할 수 있다. 화면이 한글 라벨을 견주지
    않도록 가르는 값은 모두 참 · 거짓으로 준다. 우리가 보낸 기록(``cancel_requested_at`` · ``return_requested_at``)과 네이버가
    말하는 상태(``claim_*``)는 어긋날 수 있어 따로 둔다.

    Args:
        link: 이미 읽어 둔 연결 줄. DB 를 더 읽지 않는다.
    """
    snapshot = link.raw_snapshot or {}
    claim = extract_claim(snapshot)
    returned = (link.triage_state or {}).get("return") or {}
    sent = (link.triage_state or {}).get("fulfillment") or {}

    return {
        "is_addon": is_addon_detail(snapshot),
        "cancel_requested_at": dispatch_time_text(sent.get("canceled_at")),
        # ``partial`` 은 그 줄만, ``household`` 와 빈 글은 집 전체를 취소한 것이다.
        "cancel_scope": str(sent.get("cancel_scope") or ""),
        "cancel_sendable": cancel_sendable(link),
        "return_sendable": return_sendable(link),
        # 거짓이면 본품인지 원본에 적혀 있지 않은 것이라 화면이 본품이라고 잘라 말하지 않는다.
        "product_class_known": product_class_known(link),
        "claim_code": str(claim["status"] or "").upper(),
        "claim_label": claim["label"],
        "claim_blocking": bool(claim["blocking"]),
        # 배지 색을 정한다. 끝난 취소도 빨강이고 거부는 아니다.
        "claim_money_back": is_money_back_claim(claim),
        # 네이버가 아직 확정하지 않았다. 끝난 것과 같은 색이면 환불이 나간 것으로 읽힌다.
        "claim_pending": claim["phase"] in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS),
        "return_requested_at": dispatch_time_text(returned.get("requested_at")),
        # 접수에 실패한 기록이다. 실패 알림은 사람이 닫을 수 있지만 이 값은 닫은 뒤에도 남는다.
        "return_failed_at": dispatch_time_text(returned.get("failed_at")),
        "return_failed_reason": str(returned.get("failed_reason") or ""),
    }


def product_order_rows(db: Any, selected_group: Optional[dict]) -> list[dict[str, Any]]:
    """고른 집의 상품주문을 한 건에 한 줄씩, 대표를 먼저 준다.

    수취인 · 주소 · 결제는 집마다 하나이고 옵션 · 금액은 상품주문마다 다르다. 한 표에 섞으면 네이버의 한 건과 우리 주문의
    합계를 견주게 되어 상품주문 값만 여기에 담는다.

    Args:
        db: DB 세션.
        selected_group: :func:`_group_queue` 가 만든 집. 없으면 빈 목록을 준다.
    """
    house = selected_group or {}
    link_ids = list(house.get("link_ids") or [])
    if not link_ids:
        return []
    links = links_by_id(db, link_ids)
    return [_member_row(links[member["id"]], is_lead=member.get("is_lead", False))
            for member in house.get("members") or [] if member["id"] in links]


def _member_row(link: ExternalOrderLink, *, is_lead: bool) -> dict[str, Any]:
    """상품주문 한 줄. 옵션은 사람이 보고 규격을 채우므로 자르지 않는다."""
    summary = summarize_snapshot(link.raw_snapshot)
    return {
        "link_id": link.id,
        "external_id": link.external_id,
        "product": summary["product"],
        "options": summary["options"],
        "quantity": summary["quantity"],
        "amount": summary["amount"],
        "is_lead": is_lead,
        "place_confirmed": summary["place_confirmed"],
        "coupon_known": summary["coupon_known"],
        "coupon_count": summary["coupon_count"],
        "coupon_discount": summary["coupon_discount"],
        "coupon_seller_burden": summary["coupon_seller_burden"],
        # 취소가 없어도 늘 있는 칸이라 화면은 ``is_partial`` 이 참일 때만 처음 수량을 보여 준다.
        "partial_cancel": extract_partial_cancel(link.raw_snapshot or {}),
        **_member_claim_view(link),
    }


def coupon_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """집 전체의 쿠폰 수와 할인 합계.

    Args:
        rows: :func:`product_order_rows` 의 답.

    Returns:
        ``known`` · ``count`` · ``discount`` · ``seller_burden``. 한 줄이라도 읽지 못했으면 ``known`` 이 거짓이다. 일부만 더한
        값을 전체인 듯 말하지 않게 한다.
    """
    if not rows:
        return {"known": False, "count": 0, "discount": 0, "seller_burden": 0}
    return {
        "known": all(row.get("coupon_known") for row in rows),
        "count": sum(int(row.get("coupon_count") or 0) for row in rows),
        "discount": sum(int(row.get("coupon_discount") or 0) for row in rows),
        "seller_burden": sum(int(row.get("coupon_seller_burden") or 0) for row in rows),
    }


def amount_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """집 전체의 금액과 수량 합계. 표에 보이는 금액 칸을 그대로 더한다.

    Args:
        rows: :func:`product_order_rows` 의 답.

    Returns:
        ``known`` · ``total`` · ``quantity_total`` · ``has_remain`` (일부 취소가 섞였는지) · ``remain_total`` (취소하고 남은 합계).
        금액을 읽지 못한 줄이 있으면 ``known`` 이 거짓이다.
    """
    if not rows:
        return {"known": False, "total": 0, "quantity_total": 0,
                "has_remain": False, "remain_total": 0}
    known = all(row.get("amount") is not None for row in rows)
    total = sum(int(row.get("amount") or 0) for row in rows)
    quantity_total = sum(int(row.get("quantity") or 0) for row in rows)
    has_remain = any((row.get("partial_cancel") or {}).get("amount_partial")
                     for row in rows)
    remain_total = 0
    for row in rows:
        partial = row.get("partial_cancel") or {}
        if partial.get("amount_partial"):
            remain_total += int(partial.get("remain_amount") or 0)
        else:
            remain_total += int(row.get("amount") or 0)
    return {
        "known": known,
        "total": total,
        "quantity_total": quantity_total,
        "has_remain": has_remain,
        "remain_total": remain_total,
    }


def dispatched_count(links: list[ExternalOrderLink]) -> int:
    """우리가 발송처리한 상품주문 수.

    발송은 상품주문마다 되고 안 되고가 갈려 한 집에서 일부만 나갈 수 있다.
    """
    return sum(1 for row in links
               if ((row.triage_state or {}).get("fulfillment") or {}).get("dispatched_at"))


def dispatched_any(links: list[ExternalOrderLink]) -> bool:
    """집에서 하나라도 발송됐는지. 취소할지 반품할지를 가른다.

    우리 기록과 네이버 원본을 함께 본다. 우리 기록만 보면 판매자센터에서 직접 보낸 집에 취소 버튼이 열린다.
    """

    return any(((row.triage_state or {}).get("fulfillment") or {}).get("dispatched_at")
               or naver_dispatched_at(row)
               for row in links)


def canceled_ours(link: ExternalOrderLink) -> bool:
    """우리가 취소를 보낸 상품주문인지. 집 전체를 취소했든 일부만 했든 참이다.

    서버가 이런 줄에는 발주확인과 발송을 보내지 않으므로 화면이 말하는 건수에서도 뺀다.
    """
    return bool(((link.triage_state or {}).get("fulfillment") or {}).get("canceled_at"))
