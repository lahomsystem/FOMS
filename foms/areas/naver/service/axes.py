"""발주 확인 · 배송 · 반품 · 부분 취소 상태를 화면에 보일 값으로 읽는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_blocks import REFUND_DONE_STANDBY_STATUSES, _first_text, _return_blocks
from foms.areas.naver.service.claim_phase import CLAIM_PHASE_DONE, CLAIM_PHASE_REJECTED, claim_kind, extract_claim
from foms.areas.naver.service.detail import _bool, _known_int, _text, build_address, unwrap_detail

#: 사람이 읽는 **회수 방법** 라벨. 모르는 값은 원문 그대로(다른 라벨 맵과 같은 규율).
#:
#: 실질적으로 값은 ``RETURN_INDIVIDUAL`` 하나다 — 우리가 내보내는 반품 접수는
#: :data:`fulfillment.RETURN_COLLECT_METHOD` 로 그 값에 고정돼 있고(다른 코드를 보내면
#: 네이버가 값을 무시하고 자동 수거를 보낸다), 운영 반품 25건도 전부 이 값이다.
#: 그런데 라벨 맵이 없어서 **화면에 영문 상수가 그대로 떴다**(R-5 ④, 2026-08-28).
#: ``CLAIM_STATUS_LABELS`` 가 배지에서 고친 것과 같은 결함이다.
COLLECT_METHOD_LABELS = {
    "RETURN_INDIVIDUAL": "자사 회수",
}

#: 클레임 **종류** 의 사람 말. 화면이 "취소"와 "반품"과 "교환"을 뭉치면 담당자가 다른
#: 사실을 같은 낱말로 읽는다.
#:
#: 반품 축 줄 제목에도 이것을 쓴다. :data:`RETURN_BLOCK_KEYS` 가 ``exchange`` 를 싣는 것은
#: 옳지만(수거는 반품·교환 양쪽에서 온다) 줄 제목이 고정 문자열 `반품 진행` 이라 교환 건의
#: 수거 값이 "반품"이라는 이름으로 떴다 — ``cancel`` 을 뺀 이유(취소 50건이 "반품 진행"으로
#: 뜬 사고)와 같은 형태의 누출이 교환 방향으로 남아 있었다(R-6, 2026-08-28).
CLAIM_KIND_LABELS = {
    "CANCEL": "취소",
    "RETURN": "반품",
    "EXCHANGE": "교환",
}

#: 관계 축 낱말 — ``ExternalOrderLink.relation`` 의 세 값. 이력 표(웹 계층)가 들고 있던
#: 목록을 여기로 올린다: 서비스 계층(:mod:`ghost_orders`)도 같은 낱말을 써야 하는데,
#: 서비스가 웹을 import 하는 방향은 없다. 목록이 두 벌이 되면 같은 집이 화면마다 다른
#: 이름으로 불린다.
RELATION_LABELS = {"NEW": "신규 결제", "ADDON": "추가결제", "REPAY": "재결제"}

#: 반품 축 줄 제목의 **단계** 부분. 여기 없는 단계(요청·처리중·모름)는 `진행` 이다 —
#: 모르는 상태를 완료라고 말하지 않는 쪽으로 틀린다.
RETURN_AXIS_PHASE_WORDS = {
    CLAIM_PHASE_DONE: "완료",
    CLAIM_PHASE_REJECTED: "거부",
}


def extract_return_axis(detail: Any) -> dict:
    """반품 **진행** 축(수거·환불·단계)을 뽑는다 — T8-S0.

    클레임 배지는 "반품 요청"까지만 말한다. 그 다음에 사람이 실제로 묻는 것은
    **언제 회수됐나 · 어디로 가야 하나 · 환불이 언제 나가나** 셋이다. 세 답은
    원본 스냅샷에 이미 들어 있는데(인벤토리 §2.5 — 회수지 15/281) 화면이 안 읽었다.
    F-1~F-3 와 같은 성질이라 **네이버로 나가는 호출은 0**이다.

    회수지(``collectAddress``)만 싣고 반품 수취지(``returnReceiveAddress``)는 안 싣는다 —
    앞은 "네이버가 회수 출발지로 준 곳", 뒤는 "받는 곳"이라 축이 다르다. 둘을 한 칸에
    합치면 화면이 틀린 주소를 말한다.

    2026-08-27 정정: 여기 있던 "우리 차가 물건을 가지러 갈 곳"이라는 설명은 **사실이
    아니었다**. 시공 제품이라 시공 전에는 물건이 고객 집에 갈 수 없고, 우리 반품은
    주문(금액)만 움직인다. 이 축은 배차 근거가 아니라 **네이버가 준 값의 반영**이다.

    2026-08-28 (R-5): 이 축이 ``claimStatus`` 를 **한 번도 읽지 않았다.** 그래서 화면은
    사실의 존재 여부로 단계를 암시할 수밖에 없었고, 끝난 반품 25건(운영, 예외 0)이
    ``반품 진행 … 환불 예정 … 환불 대기 환불처리완료`` 라는 **틀린 말 네 개**를 달고 떴다.
    단계(:data:`CLAIM_PHASES`)와 완료 시각(``returnCompletedDate`` — 읽는 코드가
    저장소에 0곳이었다)을 함께 싣는다. 단계는 :func:`extract_claim` 과 **같은 입력·같은
    함수**에서 오므로 배지와 본문이 다른 말을 할 수 없다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 전부 빈 값으로 준다).

    Returns:
        ``{"collect_method", "collect_method_label", "collect_completed_at",
        "return_completed_at", "refund_expected_at", "refund_expected_pending",
        "refund_standby_status", "refund_standby_reason", "refund_done",
        "collect_address", "phase", "kind_label", "progress_title", "known"}``.
        시각은 **원문 문자열 그대로** 준다(사람이 읽는 형식 변환은 화면 몫).
        원문 값은 라벨을 붙여도 **지우지 않는다** — 판정은 원문으로 한다.
        ``known`` 이 False 면 화면은 줄 자체를 내지 않는다 — 빈 칸이나 ``-`` 로 채우면
        "값이 없다"와 "우리가 모른다"가 같은 모양이 된다.
    """
    blocks = _return_blocks(detail)
    raw_address: dict = {}
    for block in blocks:
        candidate = block.get("collectAddress")
        if isinstance(candidate, dict) and candidate:
            raw_address = candidate
            break
    address = {
        "name": _text(raw_address.get("name")),
        "tel": _text(raw_address.get("tel1")) or _text(raw_address.get("tel2")),
        # 배송지와 **같은 규칙**으로 합친다 — 두 주소가 다른 모양이면 눈이 비교를 못 한다.
        "address": build_address(raw_address),
        "zip_code": _text(raw_address.get("zipCode")),
    }
    claim = extract_claim(detail)
    phase = claim["phase"]
    # 종류 판정은 :func:`claim_kind` 한 곳에만 둔다(``claimType`` 우선, 없으면 상태 이름).
    kind = CLAIM_KIND_LABELS.get(claim_kind(claim), "반품")
    collect_method = _first_text(blocks, "collectDeliveryMethod")
    standby_status = _first_text(blocks, "refundStandbyStatus")
    axis = {
        "collect_method": collect_method,
        "collect_method_label": COLLECT_METHOD_LABELS.get(collect_method.upper(), collect_method),
        "collect_completed_at": _first_text(blocks, "collectCompletedDate"),
        # 끝났음을 말할 수 있는 유일한 값. 운영 25건 전부 갖고 있는데 소비처가 0곳이었다.
        "return_completed_at": _first_text(blocks, "returnCompletedDate"),
        "refund_expected_at": _first_text(blocks, "refundExpectedDate"),
        "refund_standby_status": standby_status,
        "refund_standby_reason": _first_text(blocks, "refundStandbyReason"),
        # 환불이 끝났다고 **말해도 되는가**. 모르는 값은 완료로 읽지 않는다.
        "refund_done": standby_status in REFUND_DONE_STANDBY_STATUSES,
        "collect_address": address,
        "phase": phase,
        "kind_label": kind,
        "progress_title": f"{kind} {RETURN_AXIS_PHASE_WORDS.get(phase, '진행')}",
    }
    # 끝난 뒤의 "환불 예정"은 미래형 거짓말이다 — 값은 남기고 **화면이 안 낼 근거**만 준다.
    axis["refund_expected_pending"] = bool(axis["refund_expected_at"]) and phase != CLAIM_PHASE_DONE
    axis["known"] = any(axis[key] for key in (
        "collect_method", "collect_completed_at", "return_completed_at", "refund_expected_at",
        "refund_standby_status", "refund_standby_reason",
    )) or any(address.values())
    return axis


#: 사람이 읽는 발주 상태 라벨. 모르는 값은 원문을 그대로 보여준다(숨기지 않는다).
PLACE_STATUS_LABELS = {
    "NOT_YET": "발주확인 전",
    "OK": "발주확인 완료",
}

#: 발주확인이 끝난 것으로 보는 값. 여기 없으면 "아직"으로 취급한다 —
#: 모르는 값을 완료로 읽으면 처리해야 할 건이 화면에서 사라진다(안전한 쪽으로 틀린다).
CONFIRMED_PLACE_STATUSES = frozenset({"OK"})


def place_status_view(status: str) -> dict:
    """발주 상태 문자열 하나를 표시용 dict 로 편다.

    ``ExternalOrderLink.place_order_status`` 컬럼(수집·스윕·우리 발주확인이 갱신)과
    원본 스냅샷을 **같은 규칙**으로 읽기 위한 공용 변환이다. 컬럼이 표시 SSOT 이고
    스냅샷은 컬럼이 비었을 때의 폴백이다 — 둘이 갈리면 버튼이 사라지지 않는다.

    Args:
        status: 원문 상태값(빈 문자열 허용).

    Returns:
        ``{"status", "label", "confirmed"}``.
    """
    text = _text(status)
    upper = text.upper()
    return {
        "status": text,
        "label": PLACE_STATUS_LABELS.get(upper, text),
        "confirmed": upper in CONFIRMED_PLACE_STATUSES,
    }


def extract_place_status(detail: dict) -> dict:
    """발주(발주확인) 상태를 뽑는다 — NAVER-INGEST-02 T16-A.

    ``placeOrderStatus`` 는 수집 시점 원본에 이미 들어온다(2026-08-19 스테이징 실측:
    ``"NOT_YET"``). 네이버에 아무것도 쓰지 않고 "발주확인이 아직인 건"을 화면에서 가려낼 수
    있다는 뜻이다. 판매자센터나 API 로 발주확인을 하면 이 값이 바뀐다.

    ``shipping_due`` 를 같이 싣는 이유: 발송기한이 곧인데 발주확인 전이면 그게 급한 건이다.

    Args:
        detail: 상품주문 상세 1건(``{"order":…, "productOrder":…}`` 또는 평평한 형태).

    Returns:
        ``{"status", "label", "confirmed", "placed_at", "shipping_due"}``.
        값이 없으면 ``status`` 는 빈 문자열이고 ``confirmed`` 는 False(=아직으로 취급).
    """
    order, product_order, _shipping = unwrap_detail(detail)
    status = (_text(product_order.get("placeOrderStatus"))
              or _text(order.get("placeOrderStatus")))
    upper = status.upper()
    return {
        "status": status,
        "label": PLACE_STATUS_LABELS.get(upper, status),
        "confirmed": upper in CONFIRMED_PLACE_STATUSES,
        "placed_at": _text(product_order.get("placeOrderDate")),
        "shipping_due": _text(product_order.get("shippingDueDate")),
    }


#: 사람이 읽는 **배송 상태** 라벨. 모르는 값은 원문 그대로 보여준다
#: (``PLACE_STATUS_LABELS``·``CLAIM_STATUS_LABELS`` 와 같은 규율 — 모르는 상태를 숨기지 않는다).
#: 스테이징 실데이터 281건에서 실제로 온 값은 ``NOT_TRACKING``(자사 배송이라 추적이 없다)과
#: 배송수단 ``DIRECT_DELIVERY`` 다. 가구는 자사 배송·시공이라 택배 추적이 붙지 않는다.
DELIVERY_STATUS_LABELS = {
    "NOT_TRACKING": "배송추적 없음",
    "DIRECT_DELIVERY": "자사 직접 전달",
    "DELIVERING": "배송중",
    "DELIVERED": "배송완료",
}


def extract_delivery(detail: dict) -> dict:
    """발송(배송) 축을 뽑는다 — 인벤토리 §2.4 (281건 중 108건에 ``delivery`` 블록이 있다).

    **발송처리는 우리가 눌러 놓고 그 결과를 화면이 안 읽었다.** "언제 발송처리가 나갔나"를
    지금은 FOMS 쪽 기록(``fulfillment``)으로만 알아서, 네이버 쪽에 안 찍혔거나 시각이
    어긋난 건을 사람이 판매자센터를 열어야 알 수 있었다. 네이버가 말하는 값을 그대로
    되읽어 우리 기록 옆에 세우면 어긋남이 눈에 보인다.

    Args:
        detail: 상품주문 상세 1건(``delivery`` 는 ``order``·``productOrder`` 와 나란한
            최상위 블록이다. 응답이 평평하게 오는 변형도 받아준다).

    Returns:
        ``{"method", "status", "status_label", "send_date", "wrong_tracking"}``.
        ``delivery`` 블록이 없으면 전부 빈 값/False 다 — **예외를 던지지 않는다**
        (표시용 보조라 여기서 터지면 멀쩡한 화면이 통째로 죽는다).
        ``send_date`` 는 **원문 문자열 그대로** 준다. 사람이 읽는 형식 변환은 화면 몫이다.
    """
    if not isinstance(detail, dict):
        detail = {}
    order, product_order, _shipping = unwrap_detail(detail)
    delivery = detail.get("delivery") if isinstance(detail.get("delivery"), dict) else {}
    if not delivery:
        # 평평한 응답·주문 단위로 접혀 오는 변형 대비(``unwrap_detail`` 과 같은 규율).
        for holder in (product_order, order):
            candidate = holder.get("delivery") if isinstance(holder, dict) else None
            if isinstance(candidate, dict) and candidate:
                delivery = candidate
                break
    status = _text(delivery.get("deliveryStatus"))
    return {
        "method": _text(delivery.get("deliveryMethod")),
        "status": status,
        "status_label": DELIVERY_STATUS_LABELS.get(status.upper(), status),
        "send_date": _text(delivery.get("sendDate")),
        "wrong_tracking": _bool(delivery.get("isWrongTrackingNumber")),
    }


def _axis_partial(initial: Optional[int], remain: Optional[int]) -> bool:
    """한 축(수량 또는 금액)이 **부분**취소인가 — 일부는 사라지고 일부는 남았는가.

    2026-08-26 스테이징 실데이터 100건이 이 판정을 다시 쓰게 했다: ``initial != remain``
    으로 보면 **전부취소(``remain == 0``)까지 부분취소로 잡힌다**. 실제로 그 100건에서
    "부분취소"로 표시된 18건은 전부 ``RETURN_DONE``·``CANCEL_DONE`` 인 **전부**취소였고,
    진짜 부분취소는 **0건**이었다. 전부취소는 클레임 배지가 이미 말하므로 여기서 또
    말하면 화면이 같은 사실을 두 번, 그것도 **틀린 이름으로** 말한다.

    Args:
        initial: 최초 값(안 왔으면 None).
        remain: 잔여 값(안 왔으면 None).

    Returns:
        ``0 < remain < initial`` 일 때만 True. 한쪽이라도 안 온 원본은 "모른다"로 두고
        False — 없는 값을 0 으로 채우면 화면이 "원래 0개였다"고 거짓말한다.
    """
    if initial is None or remain is None:
        return False
    return 0 < remain < initial


def extract_partial_cancel(detail: dict) -> dict:
    """부분취소 잔여(``remain*``)·최초(``initial*``) 값을 뽑는다 — 인벤토리 §2.3.

    **함정 1: 이 필드들은 281/281 전 건에 온다.** 부분취소가 있든 없든 온다는 뜻이라,
    *필드가 있느냐* 로 판정하면 **모든 집이 부분취소로 보인다**.

    **함정 2: ``initial != remain`` 도 부족하다.** 전부취소면 ``remain`` 이 0 이라 그
    조건에 걸린다 — 판정은 :func:`_axis_partial` 이 하고, 부분취소는 **일부가 남았을
    때**(``0 < remain < initial``)만이다.

    Args:
        detail: 상품주문 상세 1건(``initial*``·``remain*`` 는 ``productOrder`` 필드다).

    Returns:
        ``{"is_partial", "quantity_partial", "amount_partial", "initial_quantity",
        "remain_quantity", "initial_amount", "remain_amount"}``.
        축별 플래그를 함께 주는 이유는 화면이 **바뀐 축에만** 잔여를 붙이기 때문이다
        (금액만 깎인 취소에서 안 바뀐 수량에 잔여를 달면 거짓말이다).
        숫자는 정수, 읽을 수 없으면 0.
    """
    _order, product_order, _shipping = unwrap_detail(detail if isinstance(detail, dict) else {})
    initial_quantity = _known_int(product_order, "initialQuantity")
    remain_quantity = _known_int(product_order, "remainQuantity")
    initial_amount = _known_int(product_order, "initialPaymentAmount")
    remain_amount = _known_int(product_order, "remainPaymentAmount")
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
