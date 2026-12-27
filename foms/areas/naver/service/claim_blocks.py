"""네이버 원본에서 취소 · 반품 · 교환 덩이를 찾아 읽는다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.detail import as_text, unwrap_detail

#: 클레임 상태의 화면 이름. 모르는 값은 원문을 그대로 보여 준다.
CLAIM_STATUS_LABELS = {
    "CANCEL_REQUEST": "취소 요청",
    "CANCEL_REQUESTED": "취소 요청",
    "CANCELING": "취소 처리중",
    "CANCEL_DONE": "취소 완료",
    # 구매확정 뒤에 판매자센터에서 취소하면 이 값으로 온다.
    "ADMIN_CANCEL_DONE": "직권취소 완료",
    "CANCEL_REJECT": "취소 거부",
    "RETURN_REQUEST": "반품 요청",
    "RETURN_REQUESTED": "반품 요청",
    # 수거는 반품과 교환 양쪽에서 오므로 '반품'이라고 적지 않는다.
    "COLLECTING": "수거중",
    "COLLECT_DONE": "수거 완료",
    "RETURN_DONE": "반품 완료",
    "RETURN_REJECT": "반품 거부",
    "EXCHANGE_REQUEST": "교환 요청",
    "EXCHANGE_DONE": "교환 완료",
    "EXCHANGE_REJECT": "교환 거부",
    "PURCHASE_DECISION_HOLDBACK": "구매확정 보류",
}

#: 클레임 사유 코드의 화면 이름. 모르는 값은 원문을 그대로 보여 준다.
#: 네이버가 보내오는 코드는 우리가 보낼 수 있는 코드보다 많다.
CLAIM_REASON_LABELS = {
    "MISTAKE_ORDER": "주문 실수",
    "SIMPLE_INTENT_CHANGED": "단순 변심",
    # 재결제하려고 우리가 접수하는 반품도 이 코드로 나간다. '단순 변심'이라고 적으면
    # 고객이 마음을 바꾼 것으로 읽힌다.
    "INTENT_CHANGED": "구매 의사 취소",
    "COLOR_AND_SIZE": "색상·사이즈 변경",
    "COLOR_SIZE_CHANGE": "색상·사이즈 변경",
    "WRONG_PRODUCT": "다른 상품 잘못 주문",
    "SOLD_OUT": "품절",
    "DELAYED_DELIVERY": "배송 지연",
    "PRODUCT_UNSATISFIED": "상품 불만족",
    "PRODUCT_DEFECT": "상품 하자",
    "WRONG_DELIVERY": "오배송",
    "WRONG_DELIVERY_INFO": "배송지 정보 오류",
    "WRONG_ORDER": "다른 상품 잘못 주문",
    "DROPPED_DELIVERY": "배송 누락",
    "BROKEN": "상품 파손",
    "INCORRECT_INFO": "상품 정보 상이",
    "WRONG_OPTION": "다른 상품 잘못 배송",
    "WRONG_DELAYED_DELIVERY": "배송 오류·지연",
    "DELAYED_DELIVERY_BY_PURCHASER": "배송 지연(구매자 사유)",
    "PRODUCT_UNSATISFIED_BY_PURCHASER": "상품 불만족(구매자 사유)",
    "BROKEN_AND_BAD": "파손·불량",
    "UNDER_QUANTITY": "수량 부족",
    "ETC": "기타",
}


def claim_reason_text(code: str) -> str:
    """클레임 사유 코드를 사람이 읽는 말로 바꾼다. 모르는 코드는 받은 그대로 준다.

    Args:
        code: 네이버가 준 사유 코드(``cancelReason`` · ``returnReason``).

    Returns:
        화면에 보일 한글 사유. 코드가 비어 있으면 빈 문자열.
    """
    raw = (code or "").strip()
    return CLAIM_REASON_LABELS.get(raw.upper(), raw)


#: 클레임 상세가 실려 오는 칸 이름. 앞에 있는 것부터 본다.
CLAIM_BLOCK_KEYS = ("cancel", "returnInfo", "return", "exchange")

#: 반품 진행을 읽을 때 보는 칸 이름. 취소 칸에도 환불 값이 실려 오므로 ``cancel`` 을 넣으면
#: 취소만 된 주문을 반품 진행이라고 말하게 된다. 수거는 교환에서도 와서 ``exchange`` 는 둔다.
RETURN_BLOCK_KEYS = ("returnInfo", "return", "exchange")


def _claim_holders(detail: Any) -> tuple[dict, ...]:
    """클레임 칸이 실려 올 수 있는 바깥 그릇을 먼저 볼 차례대로 준다.

    ``detail`` · ``currentClaim`` · ``beforeClaim`` 차례다. 네이버는 맨 위의 취소 · 반품 · 교환 칸을
    ``currentClaim`` 과 ``beforeClaim`` 으로 옮기고 있어 셋을 다 본다. 하나라도 빠뜨리면 이미 환불된
    주문에 발송처리가 나갈 수 있다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        비어 있지 않은 dict 그릇들.
    """
    if not isinstance(detail, dict):
        return ()
    holders: list[dict] = [detail]
    for key in ("currentClaim", "beforeClaim"):
        block = detail.get(key)
        if isinstance(block, dict) and block:
            holders.append(block)
    return tuple(holders)


def claim_blocks(detail: Any) -> list[dict]:
    """클레임 상세가 들어 있을 수 있는 칸을 먼저 볼 차례대로 모은다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 빈 목록).

    Returns:
        비어 있지 않은 dict 목록. 앞선 것이 이긴다.
    """
    if not isinstance(detail, dict):
        return []
    holders = _claim_holders(detail)
    blocks: list[dict] = []
    for holder in holders:
        for key in CLAIM_BLOCK_KEYS:
            block = holder.get(key)
            if isinstance(block, dict) and block:
                blocks.append(block)
    # 그릇에 클레임 값이 바로 담겨 오기도 한다. 맨 앞의 ``detail`` 은 주문 전체라 뺀다.
    blocks.extend(holders[1:])
    return blocks


#: 취소를 읽을 때 보는 칸 이름. 반품 쪽(:data:`RETURN_BLOCK_KEYS`)과 겹치지 않게 갈라 둔다.
CANCEL_BLOCK_KEYS = ("cancel",)


def _cancel_blocks(detail: Any) -> list[dict]:
    """취소를 읽을 칸만 모은다. 반품 칸은 넣지 않는다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 빈 목록).

    Returns:
        비어 있지 않은 dict 목록. 앞선 것이 이긴다.
    """
    if not isinstance(detail, dict):
        return []
    blocks: list[dict] = []
    for holder in _claim_holders(detail):
        for key in CANCEL_BLOCK_KEYS:
            block = holder.get(key)
            if isinstance(block, dict) and block:
                blocks.append(block)
    return blocks


def extract_cancel_axis(detail: Any) -> dict:
    """취소가 언제 끝났고 환불이 끝났는지 뽑는다. 클레임 종류가 취소일 때만 쓴다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 전부 빈 값).

    Returns:
        ``{"cancel_completed_at", "cancel_approved_at", "refund_standby_status",
        "refund_done", "known"}``. 시각은 네이버가 준 글자 그대로다.
        ``known`` 이 False 면 화면은 이 줄을 내지 않는다.
    """
    blocks = _cancel_blocks(detail)
    standby_status = first_text(blocks, "refundStandbyStatus")
    completed_at = first_text(blocks, "cancelCompletedDate")
    approved_at = first_text(blocks, "cancelApprovalDate")
    return {
        "cancel_completed_at": completed_at,
        "cancel_approved_at": approved_at,
        "refund_standby_status": standby_status,
        # 모르는 값은 환불이 끝났다고 읽지 않는다.
        "refund_done": standby_status in REFUND_DONE_STANDBY_STATUSES,
        "known": bool(completed_at or approved_at or standby_status),
    }


def extract_claim_settlement_facts(detail: Any) -> dict:
    """끝난 클레임이 언제 확정됐고 얼마가 돌아갔는지 뽑는다.

    환불액은 처음 결제 금액에서 남은 금액을 뺀 값이다. 결제 금액을 그대로 쓰면 일부 환불에서 틀린다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 전부 빈 값).

    Returns:
        ``{"completed_at", "refunded_amount", "known"}``. 시각은 네이버가 준 글자 그대로,
        금액은 원 단위 정수다. 금액을 모르면 0 이 아니라 ``None`` 이다.
        ``known`` 이 False 면 화면은 이 줄을 내지 않는다.
    """
    completed_at = (first_text(_cancel_blocks(detail), "cancelCompletedDate")
                    or first_text(return_blocks(detail), "returnCompletedDate"))
    _order, product_order, _shipping = unwrap_detail(detail)
    product_order = product_order or {}
    initial = product_order.get("initialPaymentAmount")
    remain = product_order.get("remainPaymentAmount")
    refunded = None
    if isinstance(initial, int) and isinstance(remain, int):
        refunded = initial - remain
        # 음수는 뜻을 알 수 없는 값이라 모른다고 둔다.
        if refunded < 0:
            refunded = None
    return {
        "completed_at": completed_at,
        "refunded_amount": refunded,
        "known": bool(completed_at) or refunded is not None,
    }


def return_blocks(detail: Any) -> list[dict]:
    """반품 진행을 읽을 칸만 모은다. 취소 칸은 넣지 않는다.

    ``currentClaim`` 자체도 넣지 않는다. 그 안의 취소 값이 섞여 들어오기 때문이다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 빈 목록).

    Returns:
        비어 있지 않은 dict 목록. 앞선 것이 이긴다.
    """
    if not isinstance(detail, dict):
        return []
    blocks: list[dict] = []
    for holder in _claim_holders(detail):
        for key in RETURN_BLOCK_KEYS:
            block = holder.get(key)
            if isinstance(block, dict) and block:
                blocks.append(block)
    return blocks


def first_text(blocks: list[dict], *keys: str) -> str:
    """여러 덩이에서 주어진 키의 값을 차례로 찾아, 처음 나온 비어 있지 않은 값을 문자열로 준다.

    Args:
        blocks: :func:`claim_blocks` 결과.
        keys: 같은 뜻으로 쓰이는 키 이름들. 취소와 반품은 같은 값을 다른 이름으로 싣는다.

    Returns:
        찾은 값(없으면 빈 문자열).
    """
    for block in blocks:
        for key in keys:
            value = as_text(block.get(key))
            if value:
                return value
    return ""


#: 돈이 되돌아가는 클레임 종류. 교환은 대체품을 받으므로 주문이 살아 있다.
MONEY_BACK_CLAIM_KINDS = frozenset({"CANCEL", "RETURN"})

#: ``refundStandbyStatus`` 가운데 환불이 끝났다고 읽는 값.
REFUND_DONE_STANDBY_STATUSES = frozenset({"환불처리완료"})
