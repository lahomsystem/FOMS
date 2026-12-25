"""네이버 원본에서 취소 · 반품 · 교환 덩이를 찾아 읽는다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.detail import _text, unwrap_detail

#: 사람이 읽는 클레임 상태 라벨. 없는 값은 원문 그대로 보여준다(모르는 상태를 숨기지 않는다).
CLAIM_STATUS_LABELS = {
    "CANCEL_REQUEST": "취소 요청",
    "CANCEL_REQUESTED": "취소 요청",
    "CANCELING": "취소 처리중",
    "CANCEL_DONE": "취소 완료",
    # 직권취소(2026-09-22). 구매확정 뒤에는 구매자가 반품을 신청할 수 없어, 판매자센터
    # [판매관리 > 구매확정 내역]의 '구매확정 후 취소처리'가 이 값으로 돌아온다
    # (claimType ``ADMIN_CANCEL`` · claimStatus ``ADMIN_CANCEL_DONE``, 공식 답변 #2028·#2168).
    # 이 값을 모르던 동안 운영 12건이 **살아 있는 결제**로 읽혔다.
    "ADMIN_CANCEL_DONE": "직권취소 완료",
    "CANCEL_REJECT": "취소 거부",
    "RETURN_REQUEST": "반품 요청",
    "RETURN_REQUESTED": "반품 요청",
    # 수거는 반품·교환 **양쪽**에서 온다. `반품 수거중` 이라고 적으면 교환 건에서
    # 화면이 틀린 이름을 말한다 — 어느 쪽인지는 `type`(claimType)이 말한다.
    "COLLECTING": "수거중",
    "COLLECT_DONE": "수거 완료",
    "RETURN_DONE": "반품 완료",
    # 거부 3종은 대칭이어야 한다. 지금까지 `CANCEL_REJECT` 만 있어서 반품·교환 거부는
    # 배지에 영문 상수가 그대로 떴다(T8-S0).
    "RETURN_REJECT": "반품 거부",
    "EXCHANGE_REQUEST": "교환 요청",
    "EXCHANGE_DONE": "교환 완료",
    "EXCHANGE_REJECT": "교환 거부",
    "PURCHASE_DECISION_HOLDBACK": "구매확정 보류",
}

#: 사람이 읽는 클레임 **사유** 라벨. 네이버는 사유를 영문 상수로 준다(``MISTAKE_ORDER`` 등).
#: 알림 본문에 원문 그대로 실으면 받는 사람이 해독해야 한다 — 아는 값만 한국어로 바꾸고
#: 모르는 값은 원문을 그대로 남긴다(상태 라벨과 같은 정책: 모르는 값을 숨기지 않는다).
CLAIM_REASON_LABELS = {
    "MISTAKE_ORDER": "주문 실수",
    "SIMPLE_INTENT_CHANGED": "단순 변심",
    # 2026-08-27 정정: 이 둘은 다른 코드다. `INTENT_CHANGED` 는 **우리가 보내는** 반품
    # 사유이기도 해서(변심·주문취소·재결제 — `fulfillment.RETURN_REASONS`), "단순 변심"
    # 으로 라벨을 붙이면 재결제 대기 건이 5분 뒤 담당자 알림에 **고객 변심**으로 뜬다.
    # 네이버 범례 원문 그대로 "구매 의사 취소" 로 둔다.
    "INTENT_CHANGED": "구매 의사 취소",
    # 2026-08-27 운영 실물로 확인한 코드다(id=422 본문에 원문 노출됐다) — 추측 철자
    # ``COLOR_SIZE_CHANGE`` 만 있어서 라벨이 안 붙었다. 실측 코드를 정본으로 둔다.
    "COLOR_AND_SIZE": "색상·사이즈 변경",
    "COLOR_SIZE_CHANGE": "색상·사이즈 변경",
    "WRONG_PRODUCT": "다른 상품 잘못 주문",
    "SOLD_OUT": "품절",
    "DELAYED_DELIVERY": "배송 지연",
    "PRODUCT_UNSATISFIED": "상품 불만족",
    "PRODUCT_DEFECT": "상품 하자",
    "WRONG_DELIVERY": "오배송",
    "WRONG_DELIVERY_INFO": "배송지 정보 오류",
    # 2026-08-27 보강. 위 목록에 없어서 화면·알림에 영문 상수가 그대로 뜨던 코드들이다.
    # 앞 5개는 네이버 반품 사유 범례 11종(#639) 중 빠져 있던 것, 뒤 6개는 **읽기 전용**
    # 코드다(#1137: 실제 주문 데이터의 사유 코드가 보낼 수 있는 코드보다 많다).
    # `WRONG_DELAYED_DELIVERY` 는 스테이징 실측값인데(392행 전수: 등장 18회 / 링크 9건)
    # 라벨이 없어 화면에 영문 상수가 그대로 떴다.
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
    """클레임 사유 코드를 사람이 읽는 문구로. 모르는 코드는 원문 그대로.

    Args:
        code: 네이버가 준 사유 코드(``cancelReason``·``returnReason``).

    Returns:
        한국어 라벨. 매핑에 없으면 입력 원문(빈 값이면 빈 문자열).
    """
    raw = (code or "").strip()
    return CLAIM_REASON_LABELS.get(raw.upper(), raw)


#: 클레임 상세가 실려 오는 **부모 블록 이름 후보**(우선순위 순).
#:
#: 실물로 관측된 것은 ``cancel`` 뿐이다 — F-1(취소 상세 원문)이 그 경로로 읽고 있고,
#: 스테이징 실데이터에서 확인된 반품은 전부 이미 끝난 것(``RETURN_DONE``)이라 반품 상세가
#: 어느 이름으로 실려 오는지는 **아직 관측되지 않았다**. 나머지 이름은 반품·교환이 별도
#: 블록으로 오는 변형 대비 폴백이다 — 없으면 빈 값이 되고 예외는 나지 않는다
#: (모르는 모양을 추측해서 채우지 않는다).
CLAIM_BLOCK_KEYS = ("cancel", "returnInfo", "return", "exchange")

#: **반품 축 전용** 블록 이름 — ``cancel`` 이 없다 (2026-08-27 CEO A1).
#: 취소 블록에도 ``refundExpectedDate``·``refundStandbyStatus`` 가 실려 온다. 그것을
#: 반품 축으로 읽으면 **취소만 된 건이 "반품 진행" 이라고 말한다** — 스테이징 실데이터
#: 344 링크 중 **50건**이 그랬다(머리의 배지는 `취소 완료` 인데 몸통은 `반품 진행`).
#: 환불 시각은 취소에도 반품에도 있지만 **축이 다르다**: 취소 환불은 취소 줄이 맡는다.
#: ``exchange`` 는 남긴다 — 수거는 반품·교환 **양쪽**에서 온다(N1 라벨 규칙과 같다).
RETURN_BLOCK_KEYS = ("returnInfo", "return", "exchange")


def _claim_holders(detail: Any) -> tuple[dict, ...]:
    """클레임 블록이 실려 올 수 있는 **바깥 그릇**들을 우선순위 순으로 준다.

    ``(detail, currentClaim, beforeClaim)`` 순이다. 앞선 그릇이 이긴다 — 지금 도는
    클레임(``currentClaim``)이 지나간 클레임(``beforeClaim``)보다 먼저다.

    **``beforeClaim`` 은 2026-09-02 에 넣은 안전장치다.** 커머스API 공지
    "구.클레임 필드 지원 종료 예정 안내 (10/28)"(Discussion #3608)는 **2026년 10월 28일**
    부터 우리가 쓰는 바로 그 조회 API(``POST /v1/pay-order/seller/product-orders/query``)
    응답에서 ``data[n].cancel``·``return``·``exchange`` 를 **반환하지 않는다**고 적고,
    대체 노드로 ``currentClaim.*`` 과 **``beforeClaim.exchange``** 를 든다.

    우리는 이미 ``detail`` 과 ``currentClaim`` 을 함께 읽어 취소·반품은 그날을 넘긴다.
    문제는 ``beforeClaim`` 을 **한 번도 읽지 않던 것**이었다 — 거기 실려 오는 클레임을
    "클레임 없음"으로 읽으면 :func:`blocks_irreversible` 이 열리고, 이미 환불된 집에
    발송처리가 나간다(불가역·오발송).

    공지 표가 ``beforeClaim`` 을 **교환에만** 적었다는 점은 그대로 남긴다 — 취소·반품도
    그리로 가는지는 **문서에 없다**. 그래서 추정으로 판정을 바꾸지 않고, **읽는 그릇만**
    늘렸다. 거기 아무것도 안 오면 지금과 똑같이 동작하고, 오면 안 놓친다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        비어 있지 않은 dict 그릇들(우선순위 순).
    """
    if not isinstance(detail, dict):
        return ()
    holders: list[dict] = [detail]
    for key in ("currentClaim", "beforeClaim"):
        block = detail.get(key)
        if isinstance(block, dict) and block:
            holders.append(block)
    return tuple(holders)


def _claim_blocks(detail: Any) -> list[dict]:
    """클레임 상세가 들어 있을 수 있는 블록들을 **우선순위 순**으로 모은다.

    ``cancel`` 이 먼저다 — 지금 값을 실제로 주고 있는 경로라 기존 동작이 그대로 유지된다.
    그 다음이 반품·교환 블록, 마지막이 ``currentClaim`` 자체다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 빈 목록).

    Returns:
        비어 있지 않은 dict 블록 목록(중복 이름은 그대로 둔다 — 앞선 것이 이긴다).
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
    # 그릇 자체가 **평평한 클레임**으로 오는 모양도 있다(실데이터로 확인된
    # ``currentClaim`` 이 그렇다). ``detail`` 은 제외한다 — 그건 상세 전체지
    # 클레임이 아니다. 2026-09-02: ``beforeClaim`` 도 같은 대접을 받는다,
    # 안 그러면 평평하게 실려 온 지나간 클레임을 통째로 놓친다(#3608 안전장치).
    blocks.extend(holders[1:])
    return blocks


#: 취소 축 전용 블록. 반품 축(:data:`RETURN_BLOCK_KEYS`)과 **겹치지 않게** 갈라 둔다 —
#: 한 목록으로 합치면 취소 블록의 환불 필드가 반품 진행으로 새어 취소만 된 건에
#: "반품 진행" 줄이 뜬다(2026-08-27 CEO A1 이 고친 그 결함).
CANCEL_BLOCK_KEYS = ("cancel",)


def _cancel_blocks(detail: Any) -> list[dict]:
    """**취소 축**이 읽을 블록만 모은다 — 반품 블록은 넣지 않는다.

    ``currentClaim`` 은 실데이터에서 ``{"cancel": …}`` 래퍼라 그 안의 ``cancel`` 까지 본다
    (2026-08-27 스테이징 83건 관측). 래퍼 자체는 넣지 않는다 — 평평한 클레임이 아니다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 빈 목록).

    Returns:
        비어 있지 않은 dict 블록 목록. 앞선 것이 이긴다.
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
    """취소 **확정** 축 — 언제 끝났나 · 환불이 끝났나 (2026-08-30).

    반품 축(:func:`extract_return_axis`)이 취소 블록을 일부러 빼기 때문에, 순수 취소 건은
    확정 시각도 환불 상태도 화면에 **영영 빈 값**이었다. 목업 확정본이 요구하는
    ``취소 완료 08-27`` · ``취소 완료 08-26 · 환불 완료`` 가 그래서 안 나왔다.

    반품 축에 ``cancel`` 을 도로 넣어 고치지 않는다 — 그건 2026-08-27 에 고친 누출을
    되살리는 짓이다(취소 블록의 환불 필드가 반품 진행으로 샌다). **축을 따로 둔다.**
    읽는 쪽은 클레임 종류가 취소일 때만 이 축을 본다.

    ``cancelCompletedDate`` 는 실데이터에 있는 값이다(운영 ``CANCEL_DONE`` 15건 ·
    ``docs/specs/2026-08-28-naver-claim-phase-labeling_SPEC.md`` §1.1) — 읽는 코드가 0곳이었다.
    승인 전 요청 건은 그 값이 없어서 빈 문자열이 되고, 화면은 날짜 조각을 통째로 안 낸다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 전부 빈 값으로 준다).

    Returns:
        ``{"cancel_completed_at", "cancel_approved_at", "refund_standby_status",
        "refund_done", "known"}``. 시각은 **원문 문자열 그대로**(형식 변환은 화면 몫).
        ``known`` 이 False 면 화면은 그 조각을 안 낸다.
    """
    blocks = _cancel_blocks(detail)
    standby_status = _first_text(blocks, "refundStandbyStatus")
    completed_at = _first_text(blocks, "cancelCompletedDate")
    approved_at = _first_text(blocks, "cancelApprovalDate")
    return {
        "cancel_completed_at": completed_at,
        "cancel_approved_at": approved_at,
        "refund_standby_status": standby_status,
        # 환불이 끝났다고 **말해도 되는가**. 모르는 값은 완료로 읽지 않는다(반품 축과 같은 규율).
        "refund_done": standby_status in REFUND_DONE_STANDBY_STATUSES,
        "known": bool(completed_at or approved_at or standby_status),
    }


def extract_claim_settlement_facts(detail: Any) -> dict:
    """확정된 클레임의 **언제·얼마** — 도장 한 줄이 읽는 두 값 (2026-09-09 P-4).

    재결제로 갈아탄 옛 주문 pane 은 지금 `옛 주문 반품 완료 — 고객이 이미 처리해 할 일
    없습니다` 까지만 말한다. 담당자가 실제로 확인해야 하는 것은 **언제 확정됐고 얼마가
    돌아갔나**인데, 그 두 값은 판매자센터를 따로 열어야 보였다.

    두 값 다 이미 수집해 둔 원본에 있다(2026-09-09 운영 읽기 전용 확인):

    * 확정 시각 — 취소는 ``cancelCompletedDate``(운영 358건 전부), 반품은
      ``returnCompletedDate``(166건 전부). 종류에 따라 **한쪽만** 실려 오므로 둘을 잇는다.
      블록 탐색은 이미 갈라 둔 축(:func:`_cancel_blocks`·:func:`_return_blocks`)을 쓴다 —
      한 축으로 합치면 2026-08-27 에 고친 누출(취소 블록 값이 반품 진행으로 샌다)이 산다.
    * 환불액 — ``initialPaymentAmount - remainPaymentAmount``. ``totalPaymentAmount`` 를
      그대로 쓰면 **부분 환불**에서 틀린다(운영 2건). 클레임이 없는 1,766건은 두 값이
      정확히 같아 이 뺄셈이 0 이다 — 음성 대조군이 데이터 안에 이미 있다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 전부 빈 값).

    Returns:
        ``{"completed_at", "refunded_amount", "known"}``. 시각은 **원문 문자열 그대로**
        (형식 변환은 화면 몫), 금액은 원 단위 int (못 읽으면 ``None``).
        ``known`` 이 False 면 화면은 그 조각을 **안 낸다** — 0원이라고 적으면
        "환불이 없었다"와 "우리가 모른다"가 같은 모양이 된다.
    """
    completed_at = (_first_text(_cancel_blocks(detail), "cancelCompletedDate")
                    or _first_text(_return_blocks(detail), "returnCompletedDate"))
    _order, product_order, _shipping = unwrap_detail(detail)
    product_order = product_order or {}
    initial = product_order.get("initialPaymentAmount")
    remain = product_order.get("remainPaymentAmount")
    refunded = None
    if isinstance(initial, int) and isinstance(remain, int):
        # 음수는 우리가 모르는 모양이다 — 화면에 -3,000원 을 찍느니 말하지 않는다.
        refunded = initial - remain
        if refunded < 0:
            refunded = None
    return {
        "completed_at": completed_at,
        "refunded_amount": refunded,
        "known": bool(completed_at) or refunded is not None,
    }


def _return_blocks(detail: Any) -> list[dict]:
    """**반품 축**이 읽을 블록만 우선순위 순으로 모은다 (2026-08-27 CEO A1).

    :func:`_claim_blocks` 와 갈라 둔 이유: 그쪽은 ``cancel`` 이 첫 번째다(사유 원문을
    실제로 주는 경로라 옳다). 반품 축이 같은 목록을 쓰면 **취소 블록의 환불 필드가
    반품 진행으로 새어** 취소만 된 건에 "반품 진행" 줄이 뜬다.

    ``currentClaim`` 자체는 넣지 않는다 — 실데이터에서 그것은 평평한 클레임이 아니라
    ``{"return": …}``/``{"cancel": …}`` **래퍼**였다(2026-08-27 스테이징 83건 관측).
    넣으면 래퍼 안의 ``cancel`` 이 다시 새는 길이 된다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 빈 목록).

    Returns:
        비어 있지 않은 dict 블록 목록. 앞선 것이 이긴다.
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


def _first_text(blocks: list[dict], *keys: str) -> str:
    """블록 목록에서 주어진 키 중 **처음 만나는 비어 있지 않은 값**을 문자열로 준다.

    Args:
        blocks: :func:`_claim_blocks` 결과.
        keys: 같은 뜻으로 쓰이는 키 이름들(취소·반품 이름이 다른 자리).

    Returns:
        찾은 값(없으면 빈 문자열).
    """
    for block in blocks:
        for key in keys:
            value = _text(block.get(key))
            if value:
                return value
    return ""


#: **돈이 되돌아가는** 클레임 종류. 교환은 아니다 — 고객이 대체품을 받고 우리 주문은
#: 살아서 생산·배송을 기다린다.
#:
#: 이 구분이 없어서 ``EXCHANGE_DONE`` 이 `done` 단계라는 이유만으로 유령(폐기 대상) 목록에
#: 들어갔고, 살아 있는 주문에 **폐기 버튼이 열렸다**(R-2, 2026-08-28). ``CANCEL_REJECT`` 를
#: 뺀 것과 같은 판단이다 — 주문이 살아 있으면 유령이 아니다.
MONEY_BACK_CLAIM_KINDS = frozenset({"CANCEL", "RETURN"})

#: ``refundStandbyStatus`` 중 **환불이 끝났다**고 읽어도 되는 값.
#:
#: 운영 반품 25건이 전부 `환불처리완료` 단일값인데 화면이 `환불 대기 환불처리완료` 라고
#: 적어 왔다 — 라벨은 "대기", 값은 "완료"인 자기모순이다(R-5 ②). 단계로 분기해 고치되
#: **아는 값일 때만** 완료라 말한다(``CONFIRMED_PLACE_STATUSES`` 와 같은 규율).
REFUND_DONE_STANDBY_STATUSES = frozenset({"환불처리완료"})
