"""발주 확인 · 배송 · 반품 · 부분 취소 상태를 화면에 보일 값으로 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_blocks import REFUND_DONE_STANDBY_STATUSES, first_text, return_blocks
from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE, CLAIM_PHASE_REJECTED, claim_kind, extract_claim
from foms.areas.naver.service.detail import as_bool, known_int, as_text, build_address, unwrap_detail

#: 회수 방법의 화면 이름. 모르는 값은 원문을 그대로 보여 준다.
#: 우리가 접수하는 반품은 늘 이 값으로 나간다.
COLLECT_METHOD_LABELS = {
    "RETURN_INDIVIDUAL": "자사 회수",
}

#: 클레임 종류의 화면 이름. 반품 진행 줄의 제목에도 쓴다. 수거는 교환에서도 오기 때문에
#: 제목을 '반품'으로 고정하면 교환 건을 반품이라고 말하게 된다.
CLAIM_KIND_LABELS = {
    "CANCEL": "취소",
    "RETURN": "반품",
    "EXCHANGE": "교환",
}

#: 연결 줄의 관계(``ExternalOrderLink.relation``)를 부르는 화면 이름.
RELATION_LABELS = {"NEW": "신규 결제", "ADDON": "추가결제", "REPAY": "재결제"}

#: 반품 진행 줄 제목의 단계 낱말. 여기 없는 단계(요청 · 처리 중 · 모름)는 '진행'이다.
RETURN_AXIS_PHASE_WORDS = {
    CLAIM_PHASE_DONE: "완료",
    CLAIM_PHASE_REJECTED: "거부",
}


def _collect_address(blocks: list[dict]) -> dict:
    """회수지 주소를 뽑는다. 처음 만나는 비어 있지 않은 ``collectAddress`` 를 쓴다.

    물건을 받는 곳(``returnReceiveAddress``)은 뜻이 달라 넣지 않는다.
    """
    raw: dict = {}
    for block in blocks:
        candidate = block.get("collectAddress")
        if isinstance(candidate, dict) and candidate:
            raw = candidate
            break
    return {
        "name": as_text(raw.get("name")),
        "tel": as_text(raw.get("tel1")) or as_text(raw.get("tel2")),
        # 배송지와 같은 규칙으로 합쳐야 두 주소를 눈으로 견줄 수 있다.
        "address": build_address(raw),
        "zip_code": as_text(raw.get("zipCode")),
    }


def extract_return_axis(detail: Any) -> dict:
    """반품이 어디까지 갔는지(회수 · 환불 · 단계)를 뽑는다.

    단계는 클레임 배지와 같은 함수(:func:`extract_claim`)에서 오므로 배지와 본문이 어긋나지 않는다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 전부 빈 값).

    Returns:
        화면에 낼 값. 시각은 네이버가 준 글자 그대로다. ``known`` 이 False 면 화면은 줄을 내지 않는다.
        ``refund_expected_pending`` 은 환불 예정일을 보여도 되는지다(끝난 반품에는 보이지 않는다).
    """
    blocks = return_blocks(detail)
    address = _collect_address(blocks)
    claim = extract_claim(detail)
    phase = claim["phase"]
    kind = CLAIM_KIND_LABELS.get(claim_kind(claim), "반품")
    collect_method = first_text(blocks, "collectDeliveryMethod")
    standby_status = first_text(blocks, "refundStandbyStatus")
    axis = {
        "collect_method": collect_method,
        "collect_method_label": COLLECT_METHOD_LABELS.get(collect_method.upper(), collect_method),
        "collect_completed_at": first_text(blocks, "collectCompletedDate"),
        "return_completed_at": first_text(blocks, "returnCompletedDate"),
        "refund_expected_at": first_text(blocks, "refundExpectedDate"),
        "refund_standby_status": standby_status,
        "refund_standby_reason": first_text(blocks, "refundStandbyReason"),
        # 모르는 값은 환불이 끝났다고 읽지 않는다.
        "refund_done": standby_status in REFUND_DONE_STANDBY_STATUSES,
        "collect_address": address,
        "phase": phase,
        "kind_label": kind,
        "progress_title": f"{kind} {RETURN_AXIS_PHASE_WORDS.get(phase, '진행')}",
    }
    axis["refund_expected_pending"] = bool(axis["refund_expected_at"]) and phase != CLAIM_PHASE_DONE
    axis["known"] = any(axis[key] for key in (
        "collect_method", "collect_completed_at", "return_completed_at", "refund_expected_at",
        "refund_standby_status", "refund_standby_reason",
    )) or any(address.values())
    return axis


#: 발주 상태의 화면 이름. 모르는 값은 원문을 그대로 보여 준다.
PLACE_STATUS_LABELS = {
    "NOT_YET": "발주확인 전",
    "OK": "발주확인 완료",
}

#: 발주확인이 끝난 것으로 보는 값. 모르는 값을 끝났다고 읽으면 할 일이 화면에서 사라지므로
#: 여기 없는 값은 아직으로 본다.
CONFIRMED_PLACE_STATUSES = frozenset({"OK"})


def place_status_view(status: str) -> dict:
    """발주 상태 글자 하나를 화면에 낼 값으로 편다.

    연결 줄의 ``place_order_status`` 칸과 원본을 같은 규칙으로 읽을 때 쓴다. 칸이 먼저고,
    비었을 때만 원본을 본다.

    Args:
        status: 네이버가 준 상태값(빈 문자열도 된다).

    Returns:
        ``{"status", "label", "confirmed"}``.
    """
    text = as_text(status)
    upper = text.upper()
    return {
        "status": text,
        "label": PLACE_STATUS_LABELS.get(upper, text),
        "confirmed": upper in CONFIRMED_PLACE_STATUSES,
    }


def extract_place_status(detail: dict) -> dict:
    """원본에서 발주확인 상태와 발송기한을 뽑는다.

    Args:
        detail: 상품주문 상세 1건(``{"order":…, "productOrder":…}`` 또는 평평한 꼴).

    Returns:
        ``{"status", "label", "confirmed", "placed_at", "shipping_due"}``.
        값이 없으면 ``status`` 는 빈 문자열이고 ``confirmed`` 는 False 다.
    """
    order, product_order, _shipping = unwrap_detail(detail)
    status = (as_text(product_order.get("placeOrderStatus"))
              or as_text(order.get("placeOrderStatus")))
    upper = status.upper()
    return {
        "status": status,
        "label": PLACE_STATUS_LABELS.get(upper, status),
        "confirmed": upper in CONFIRMED_PLACE_STATUSES,
        "placed_at": as_text(product_order.get("placeOrderDate")),
        "shipping_due": as_text(product_order.get("shippingDueDate")),
    }


#: 배송 상태의 화면 이름. 모르는 값은 원문을 그대로 보여 준다.
#: 가구는 직접 배송해서 택배 추적이 붙지 않는다.
DELIVERY_STATUS_LABELS = {
    "NOT_TRACKING": "배송추적 없음",
    "DIRECT_DELIVERY": "자사 직접 전달",
    "DELIVERING": "배송중",
    "DELIVERED": "배송완료",
}


def extract_delivery(detail: dict) -> dict:
    """네이버에 찍힌 발송 상태를 뽑는다. 우리 발송 기록과 나란히 두고 견주는 값이다.

    Args:
        detail: 상품주문 상세 1건. ``delivery`` 는 맨 위에 있고, 상품주문이나 주문 안에 접혀 와도 읽는다.

    Returns:
        ``{"method", "status", "status_label", "send_date", "wrong_tracking"}``.
        ``delivery`` 가 없으면 빈 값이고 예외를 내지 않는다. ``send_date`` 는 네이버가 준 글자 그대로다.
    """
    if not isinstance(detail, dict):
        detail = {}
    order, product_order, _shipping = unwrap_detail(detail)
    delivery = detail.get("delivery") if isinstance(detail.get("delivery"), dict) else {}
    if not delivery:
        for holder in (product_order, order):
            candidate = holder.get("delivery") if isinstance(holder, dict) else None
            if isinstance(candidate, dict) and candidate:
                delivery = candidate
                break
    status = as_text(delivery.get("deliveryStatus"))
    return {
        "method": as_text(delivery.get("deliveryMethod")),
        "status": status,
        "status_label": DELIVERY_STATUS_LABELS.get(status.upper(), status),
        "send_date": as_text(delivery.get("sendDate")),
        "wrong_tracking": as_bool(delivery.get("isWrongTrackingNumber")),
    }


def _axis_partial(initial: Optional[int], remain: Optional[int]) -> bool:
    """수량이나 금액이 일부만 취소됐는지.

    Args:
        initial: 처음 값(안 왔으면 None).
        remain: 남은 값(안 왔으면 None).

    Returns:
        ``0 < remain < initial`` 일 때만 True. 전부 취소(남은 값 0)와 값이 안 온 것은 False 다.
    """
    if initial is None or remain is None:
        return False
    return 0 < remain < initial


def extract_partial_cancel(detail: dict) -> dict:
    """일부 취소의 처음 값과 남은 값을 뽑는다.

    이 칸들은 취소가 없는 주문에도 늘 오므로, 칸이 있는지가 아니라 값으로 가린다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        ``{"is_partial", "quantity_partial", "amount_partial", "initial_quantity",
        "remain_quantity", "initial_amount", "remain_amount"}``.
        화면은 바뀐 쪽에만 남은 값을 붙인다. 읽지 못한 숫자는 0 이다.
    """
    _order, product_order, _shipping = unwrap_detail(detail if isinstance(detail, dict) else {})
    initial_quantity = known_int(product_order, "initialQuantity")
    remain_quantity = known_int(product_order, "remainQuantity")
    initial_amount = known_int(product_order, "initialPaymentAmount")
    remain_amount = known_int(product_order, "remainPaymentAmount")
    quantity_partial = _axis_partial(initial_quantity, remain_quantity)
    amount_partial = _axis_partial(initial_amount, remain_amount)
    return {
        "is_partial": quantity_partial or amount_partial,
        "quantity_partial": quantity_partial,
        "amount_partial": amount_partial,
        "initial_quantity": initial_quantity if initial_quantity is not None else 0,
        "remain_quantity": remain_quantity if remain_quantity is not None else 0,
        "initial_amount": initial_amount if initial_amount is not None else 0,
        "remain_amount": remain_amount if remain_amount is not None else 0,
    }
