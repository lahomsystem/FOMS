"""취소 · 반품 사유와 처리 범위의 이름."""

from __future__ import annotations

from datetime import timedelta, timezone

#: ``triage_state`` 안에서 발주확인 · 발송처리 · 취소 상태를 적는 칸.
STATE_KEY = "fulfillment"

#: 우리가 직접 배송할 때(택배사 · 송장 없음)의 배송방법 코드.
DIRECT_DELIVERY = "DIRECT_DELIVERY"

#: 발주확인 없이 바로 발송처리해도 되는 관계. 추가결제(ADDON)는 차액만 받은 것이라 따로 나갈 물건이 없다.
#: 재결제(REPAY)는 물건이 나중에 한 번 나가므로 넣지 않는다. 출고 전에 보내면 구매자에게 "배송 시작"이 먼저 뜨고
#: 구매확정과 정산 날짜가 돌아가며, 되돌릴 수 없다.
CLOSE_NOW_RELATIONS = ("ADDON",)

#: 네이버 취소 요청 문서의 ``cancelReason`` 에 적힌 코드. :data:`CANCEL_REASONS` 는 이 안에서만 고른다.
#:
#: 네이버가 보내오는 코드는 우리가 보낼 수 있는 코드보다 많다. 원본에서 봤다고 여기에 넣으면 400 이 온다.
#: ``ETC`` 는 취소 · 반품을 요청할 때 쓸 수 없다. ``WRONG_DELAYED_DELIVERY`` 는 네이버 공개 글끼리 말이 다르지만
#: (#949 는 된다, #705 는 안 된다) 실제로 보내면 400 이 와서 뺐다.
OFFICIAL_CANCEL_REASONS = (
    "INTENT_CHANGED", "COLOR_AND_SIZE", "WRONG_ORDER", "PRODUCT_UNSATISFIED",
    "DELAYED_DELIVERY", "SOLD_OUT", "INCORRECT_INFO",
)

#: 사유마다 누가 배송비를 내는지 적은 네이버 표(공개 토론 #1170)의 코드 전부. 읽을 때만 쓴다.
#: 보낼 수 없는 코드가 섞여 있어 보낼 값을 고르는 데 쓰면 안 된다. 주문 정보에는 이 밖의 코드도 올 수 있다(#1137).
READABLE_CLAIM_REASONS = (
    # 구매자 귀책
    "INTENT_CHANGED", "COLOR_AND_SIZE", "WRONG_ORDER", "SIMPLE_INTENT_CHANGED",
    "MISTAKE_ORDER", "DELAYED_DELIVERY_BY_PURCHASER", "PRODUCT_UNSATISFIED_BY_PURCHASER",
    # 판매자 귀책
    "PRODUCT_UNSATISFIED", "DELAYED_DELIVERY", "SOLD_OUT", "DROPPED_DELIVERY", "BROKEN",
    "INCORRECT_INFO", "WRONG_DELIVERY", "WRONG_OPTION", "WRONG_DELAYED_DELIVERY",
    "BROKEN_AND_BAD", "UNDER_QUANTITY",
)

#: 판매자가 직접 취소할 때 고를 수 있는 사유 코드와 화면에 보일 이름. 주소 함수와 서비스가 모두 이 목록으로 검사한다.
#:
#: ``SOLD_OUT`` 은 넣지 않는다(:data:`BANNED_CLAIM_REASONS`). 구매자와 이야기해 재결제하려고 취소할 때는
#: ``INTENT_CHANGED`` 를 쓴다. 구매자의 취소 뜻을 판매자가 대신 처리하는 경우로 네이버가 인정한다(#2823).
CANCEL_REASONS = {
    "INTENT_CHANGED": "구매 의사 취소",
    "COLOR_AND_SIZE": "색상 및 사이즈 변경",
    "WRONG_ORDER": "다른 상품 잘못 주문",
    "PRODUCT_UNSATISFIED": "서비스 불만족",
    "DELAYED_DELIVERY": "배송 지연",
    "INCORRECT_INFO": "상품 정보 상이",
}

#: 네이버는 받지만 우리가 보내면 안 되는 사유 코드. :data:`CANCEL_REASONS` 와 :data:`RETURN_REASONS` 에 넣지 않는다.
#: ``SOLD_OUT`` 으로 취소하면 네이버가 그 상품이나 옵션을 품절로 바꾸고 판매자에게 벌점을 줄 수 있다(#2823).
#: 네이버가 이 값을 보내오면 읽기는 해야 하므로 ``OFFICIAL_`` 목록에는 있다.
BANNED_CLAIM_REASONS = ("SOLD_OUT",)

#: 네이버가 ``returnReason`` 으로 받는다고 밝힌 코드 전부(공개 토론 #639). :data:`RETURN_REASONS` 는 이 안에서만 고른다.
#: 네이버가 보내오는 코드는 이보다 많다(#1137). 원본에서 봤다고 보낼 수 있는 것은 아니다.
OFFICIAL_RETURN_REASONS = (
    "INTENT_CHANGED", "COLOR_AND_SIZE", "WRONG_ORDER", "PRODUCT_UNSATISFIED",
    "DELAYED_DELIVERY", "SOLD_OUT", "DROPPED_DELIVERY", "BROKEN",
    "INCORRECT_INFO", "WRONG_DELIVERY", "WRONG_OPTION",
)

#: 판매자가 반품을 접수할 때 고를 수 있는 사유 코드와 화면에 보일 이름. 취소 사유와 다른 목록이다.
#:
#: 시공 제품이라 반품은 곧 발송처리한 주문을 취소하는 일이고, 물건이 오가지 않는다. 그래서 파손 · 오배송 같은
#: 사유는 두지 않는다. 금액이 달라져 재결제하려는 반품에 맞는 코드는 따로 없어 둘 가운데 사실에 맞는 쪽을 고른다.
#:
#: 구매자가 취소에 동의한 주문에만 보내야 한다. 구매자의 뜻 없이 취소하거나 사유를 다르게 적으면 네이버가
#: 판매자에게 불이익을 줄 수 있다(#2823). 이 조건은 코드도 화면도 막아 주지 않으며 담당자가 지킨다.
#:
#: 두 코드 모두 구매자 책임이라 상품에 정해 둔 반품배송비가 구매자에게 청구될 수 있다(#1170). 실제로 청구되는지는
#: 상세 답의 ``claimDeliveryFeeDemandAmount`` 로만 안다.
RETURN_REASONS = {
    "INTENT_CHANGED": "구매 의사 취소",
    "COLOR_AND_SIZE": "색상 및 사이즈 변경",
}

#: 반품할 때 보내는 회수 방법. 이 값만 쓴다.
#: ``RETURN_DESIGNATED`` 나 ``RETURN_DELIVERY`` 를 보내면 상품에 정해 둔 택배사가 고객 집으로 물건을 가지러 가고
#: 되돌릴 수 없다. 누가 고르지 못하게 다른 값은 상수로도 두지 않는다.
RETURN_COLLECT_METHOD = "RETURN_INDIVIDUAL"

#: 취소 기록의 범위(``triage_state.fulfillment.cancel_scope``). ``partial`` 은 상품주문 일부만 취소한 것이라 그 줄만
#: 발주확인 · 발송처리에서 빠진다. ``household`` 와 이 칸이 없는 옛 기록은 집 전체를 막는다.
CANCEL_SCOPE_PARTIAL = "partial"
CANCEL_SCOPE_HOUSEHOLD = "household"

#: 한국 시간대. 네이버는 발송일에 시간대가 붙은 ISO8601 을 받는다.
KST = timezone(timedelta(hours=9))
