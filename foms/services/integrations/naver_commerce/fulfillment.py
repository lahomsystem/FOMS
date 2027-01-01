"""발주확인·발송처리 실행 (NAVER-INGEST-02 T16-G) — **WORKER 전용**.

네이버 HTTP 는 WORKER 에서만 나간다(커머스API 호출 IP 3슬롯 = Railway static IP 3개, 여유 0).
web 은 :func:`foms.services.jobs.queue.enqueue_naver_fulfillment` 로 enqueue 만 한다.

되돌릴 수 없는 조작이다
-----------------------
발송처리는 구매자에게 "물건이 출발했다"로 보이고 정산·구매확정 시계를 돌린다. 그래서:

* **멱등** — 링크의 ``triage_state['fulfillment']`` 에 처리 시각을 남기고, 값이 있으면
  네이버를 다시 부르지 않는다. 네이버의 400(이미 처리됨)을 정상 흐름으로 삼지 않는다.
  발송처리는 신호가 **한 벌 더** 있다(2026-08-26 T5): 원본 스냅샷의
  ``delivery.sendDate``. 판매자센터에서 사람이 직접 보낸 발송은 우리 표식에 없어서,
  그 신호를 안 보면 이미 나간 집에 두 번째 호출이 그대로 나간다
  (:func:`_naver_dispatched_at`).
* **실패는 조용히 넘기지 않는다** — 사유 문장을 상태에 남겨 화면이 그대로 보여준다.
* 배송방법은 자사 배송이라 ``DIRECT_DELIVERY``(직접 전달). 택배사·송장이 없다.
"""

from __future__ import annotations

import logging
from collections.abc import Container
from datetime import datetime, timedelta, timezone
from typing import Any, NoReturn, Optional

from sqlalchemy.orm.attributes import flag_modified
from sqlalchemy.orm import Session

from foms.services.datetime_kst import now_utc_naive
from foms.services.integrations.naver_commerce.constants import CHANNEL
from foms.services.integrations.naver_commerce.link_marks import marks_to_change
from foms.services.integrations.naver_commerce.mapping import CONFIRMED_PLACE_STATUSES
from models import ExternalOrderLink

logger = logging.getLogger(__name__)

__all__ = [
    "FulfillmentError",
    "household_key",
    "links_of_group",
    "claim_call_order",
    "dispatch_call_order",
    "return_sendable",
    "is_purchase_decided",
    "PURCHASE_DECIDED_STATUS",
    "product_class_known",
    "household_exchange_in_flight",
    "STATE_KEY",
    "DIRECT_DELIVERY",
    "clear_failure",
    "failure_action",
    "return_failure",
    "confirm_place_order",
    "dispatch_order",
    "cancel_order",
    "record_task_failure",
    "BANNED_CLAIM_REASONS",
    "CANCEL_REASONS",
    "OFFICIAL_CANCEL_REASONS",
    "READABLE_CLAIM_REASONS",
    "OFFICIAL_RETURN_REASONS",
    "RETURN_REASONS",
    "RETURN_COLLECT_METHOD",
    "CANCEL_SCOPE_PARTIAL",
    "CANCEL_SCOPE_HOUSEHOLD",
    "cancel_sendable",
    "is_partial_canceled",
    "claim_blocked_rows",
    "cancel_locks_household_state",
    "cancel_lock",
    "resolve_claim_scope",
    "plan_claim_scope",
    "addon_return_covered",
    "addon_return_gap",
    "request_return",
    "is_return_pending",
    "reject_return",
    "is_return_rejectable",
    "RETURN_REJECT_REASON_MAX",
    "RETURN_REJECTABLE_STATUSES",
    "RETURN_REJECT_FILLS",
    "RETURN_APPROVABLE_STATUSES",
    "RETURN_APPROVABLE_STATUSES_DOCUMENTED",
    "RETURN_APPROVABLE_STATUSES_OBSERVED",
    "BUYER_CLAIM_SUPERSEDES",
    "CANCEL_APPROVABLE_STATUSES",
    "CLAIM_SETTLED_CLEARS",
    "approve_cancel",
    "approve_return",
    "is_cancel_approvable",
    "is_return_approvable",
    "HEALTHY_SYNC_STATUSES",
    "CLOSE_NOW_RELATIONS",
]

#: ``triage_state`` 안에서 이 기능이 쓰는 키. 도크 체크·클레임 동기화와 다른 축이다.
STATE_KEY = "fulfillment"

#: 자사 배송(택배사·송장 없음)의 배송방법 코드.
DIRECT_DELIVERY = "DIRECT_DELIVERY"

#: 발주확인 없이도 바로 발송처리로 닫는 관계(2026-08-22 결정 D1 → **D1 개정 2026-08-24**).
#:
#: 추가결제(ADDON)만 여기 남는다 — 차액만 더 받은 것이라 **물건이 따로 나가지 않는다**.
#: "배송 시작"이 사실을 왜곡하지 않으므로 발주확인 전에 바로 닫아도 된다.
#:
#: 재결제(REPAY)는 **뺐다**(D1 개정 2026-08-24). 재결제는 원 주문을 취소하고 그 물건값을
#: 다시 낸 것이다 — **원 주문의 물건이 나중에 한 번 나간다**. "물건이 따로 나가지 않는다"
#: 는 ADDON 논리이고 REPAY 에는 거짓이다. 출고 전에 닫으면 구매자에게 "배송 시작"이 먼저
#: 뜨고 구매확정·정산 시계가 돌며, ``dispatched_any`` 가 되어 취소 버튼까지 사라진다
#: (되돌릴 수 없다). 2026-08-19 스펙 §3 원안(REPAY = 신규와 같게)으로 되돌린 것이다.
#:
#: 재결제·신규(NEW·빈값)는 발주확인이 먼저다. 발주확인 버튼은 그대로 열려 있고
#: (``can_confirm``) 확인 뒤 발송처리가 열리므로 **막다른 길은 없다** — 비용은 클릭 1회다.
CLOSE_NOW_RELATIONS = ("ADDON",)

#: 판매자가 **보낼 수 있는** 취소 사유 코드 전체 (2026-08-28 확인).
#: 출처: commerce-api 공개 토론 #1170 "반품/교환 배송비의 부담 주체는 어떻게 확인하나요?"
#: (마지막 변경 2026-08-03) 의 **클레임 사유 코드별 귀책 주체** 표. 취소·반품·교환의 사유
#: 코드 집합은 동일하다(#3335).
#:
#: **반품에는 있던 잠금이 취소에는 없었다.** :data:`OFFICIAL_RETURN_REASONS` 와 그 부분집합
#: 계약 테스트가 반품 쪽에만 있어서, 취소는 "우리 목록 안인가"만 자기 자신과 대조하고 있었다
#: (:func:`cancel_order` 의 화이트리스트 검사). 같은 축의 같은 구멍이다 —
#: `WRONG_DELAYED_DELIVERY` 를 읽기 값만 보고 반품 목록에 넣었다가 뺀 사고(2026-08-27)가
#: 취소에서 반복될 자리였다. **읽기로 오는 코드가 쓰기로 받는 코드보다 넓다**(공식 #1137).
#:
#: `ETC` 는 표에 있지만 **여기 넣지 않는다** — 취소 요청·반품 요청 API 호출 시 사유로
#: 설정할 수 없다(#3335). 읽기로는 올 수 있어 매핑 쪽에서는 계속 다룬다.
#:
#: **2026-09-02 개정 — 게이트가 제 일을 안 하고 있었다.** 위 #1170 표는 "누가 배송비를
#: 무는가"를 말하는 **읽기 축**이라 18종이고, 그중 `WRONG_DELAYED_DELIVERY` 는 반품에서
#: 400 을 맞고 뺀 바로 그 코드다. 즉 이 목록을 부분집합 계약의 상위집합으로 쓰면,
#: 그 코드를 취소 목록에 다시 넣어도 **테스트는 초록이고 운영에서 400 이다** —
#: 막으라고 만든 사고를 그대로 통과시킨다.
#:
#: 그래서 상위집합을 **취소 요청 endpoint 문서의 ``cancelReason`` 범례 7종**으로 좁힌다
#: (우리가 실제로 그 필드에 실어 보내는 값의 정본이다).
#: 지금 :data:`CANCEL_REASONS` 6종은 전부 이 안에 있어 **동작은 안 바뀐다** — 바뀌는
#: 것은 앞으로 무엇을 추가할 수 있는가다.
#:
#: **알려진 출처 충돌(정직하게 남긴다)**: 공식 답변 #949 는 판매자가 지정 가능한
#: **반품** 사유로 15종을 든다(`WRONG_DELAYED_DELIVERY` 포함). 그런데 릴리즈 노트
#: #705 는 그 코드가 "실제 사용이 불가능"하다고 적었고 우리 실측도 400 이었다.
#: 두 공식 출처가 갈릴 때는 **불가역 경로라 좁은 쪽**을 택한다 — 잘못 좁히면 코드
#: 리뷰에서 막히고, 잘못 넓히면 운영에서 터진다.
OFFICIAL_CANCEL_REASONS = (
    "INTENT_CHANGED", "COLOR_AND_SIZE", "WRONG_ORDER", "PRODUCT_UNSATISFIED",
    "DELAYED_DELIVERY", "SOLD_OUT", "INCORRECT_INFO",
)

#: #1170 의 귀책 표 전체 — **읽기 축 전용**이다. 보내는 값의 상위집합으로 쓰지 말 것
#: (그렇게 쓰던 것이 위 개정의 이유다). 주문 정보로 들어오는 사유 코드는 이보다도
#: 넓을 수 있다(공식 #1137: 읽기 코드가 쓰기 코드보다 많다).
READABLE_CLAIM_REASONS = (
    # 구매자 귀책
    "INTENT_CHANGED", "COLOR_AND_SIZE", "WRONG_ORDER", "SIMPLE_INTENT_CHANGED",
    "MISTAKE_ORDER", "DELAYED_DELIVERY_BY_PURCHASER", "PRODUCT_UNSATISFIED_BY_PURCHASER",
    # 판매자 귀책
    "PRODUCT_UNSATISFIED", "DELAYED_DELIVERY", "SOLD_OUT", "DROPPED_DELIVERY", "BROKEN",
    "INCORRECT_INFO", "WRONG_DELIVERY", "WRONG_OPTION", "WRONG_DELAYED_DELIVERY",
    "BROKEN_AND_BAD", "UNDER_QUANTITY",
)

#: 판매자 직접취소 사유 코드 → 사람이 읽는 라벨 (커머스API 2.86.0 "취소 요청").
#: 네이버가 아는 값만 보낸다 — 목록 밖 코드는 400 이고, 되돌릴 수 없는 경로라 미리 막는다.
#: :data:`OFFICIAL_CANCEL_REASONS` 의 부분집합임을 계약 테스트가 잠근다.
#:
#: **`SOLD_OUT` 은 여기 없다 — 절대 보내지 않는다**(사용자 지시 2026-09-01).
#: 공식 #2823: "'상품 품절' 사유로 인한 판매 취소 시 대상 상품 또는 조합형/표준형 옵션
#: 조합의 **재고는 품절 처리**됩니다. 조건에 따라 판매자 불이익이 발생할 수 있습니다
#: (판매관리 프로그램 패널티)."
#:
#: 2026-08-28 에는 "진짜 품절 취소는 정당한 용례"라며 **삭제를 기각**하고 라벨에 결과만
#: 적어 뒀었다. 그 판단이 뒤집혔다 — 우리 스토어는 시공 제품이라 품절 취소가 실제 업무에
#: 없고, 목록에 남겨 두는 것만으로 **누가 한 번 고르면 팔던 상품이 네이버에서 내려가고
#: 패널티가 붙는다**. 되돌릴 수 없는 경로에서 "고르기 전에 보이게" 는 충분한 방어가 아니다.
#:
#: **화면에서만 빼지 않고 이 화이트리스트에서 지운다.** 라우트와 서비스가 둘 다 이 dict 로
#: 검사하므로, 지우면 열린 탭·북마크·직접 호출로도 나가지 못한다
#: (:data:`BANNED_CLAIM_REASONS` 와 계약 테스트가 되살아나는 것을 막는다).
#:
#: 재결제 목적(구매자와 협의한 대리 취소)의 올바른 코드는 `INTENT_CHANGED` 다 —
#: 구매자 귀책이고, 공식이 인정한 사용 사유 "구매자와의 협의하에 구매자의 주문 취소 의사를
#: 대리하여 판매자가 클레임 처리를 진행하는 경우"(#2823)에 해당한다.
CANCEL_REASONS = {
    "INTENT_CHANGED": "구매 의사 취소",
    "COLOR_AND_SIZE": "색상 및 사이즈 변경",
    "WRONG_ORDER": "다른 상품 잘못 주문",
    "PRODUCT_UNSATISFIED": "서비스 불만족",
    "DELAYED_DELIVERY": "배송 지연",
    "INCORRECT_INFO": "상품 정보 상이",
}

#: **보내면 안 되는 사유 코드** — 네이버가 아는 값이지만 우리가 고르면 제재로 돌아온다.
#:
#: `SOLD_OUT` 은 대상 상품·옵션 조합을 **품절 처리**하고 판매관리 패널티 대상이다
#: (공식 #2823). 우리 업무에 품절 취소가 없으므로 얻는 것은 없고 잃는 것만 있다.
#:
#: 이 튜플은 목록에서 사라진 것을 **다시 못 넣게 하는 계약**이다 — 코드를 지우기만 하면
#: 다음 사람이 "범례에 있으니 넣자"로 되돌린다. 읽기 쪽(:data:`OFFICIAL_CANCEL_REASONS`·
#: :data:`OFFICIAL_RETURN_REASONS`)에는 그대로 둔다: 네이버가 그 값을 보내오면 우리는
#: **읽어야** 하고, 읽는 것과 보내는 것은 다른 축이다.
BANNED_CLAIM_REASONS = ("SOLD_OUT",)

#: 판매자가 **보낼 수 있는** 반품 사유 코드 전체(2026-08-27 확인). 네이버 직원 답변이
#: `returnReason` 범례로 직접 제시한 11종이며, 설계서 §6 Q3(미결이던 "코드 표 전체")의 답이다.
#: 출처: commerce-api 공개 토론 #639.
#:
#: **읽기 값은 이보다 많다** — 네이버 공식 답변 #1137: "실제 주문 데이터로 제공되는 클레임
#: 사유 코드는 판매자가 커머스API로 클레임 요청을 할 때 선택할 수 있는 코드보다 더 많다."
#: `MISTAKE_ORDER`·`SIMPLE_INTENT_CHANGED`·`WRONG_DELAYED_DELIVERY` 등이 그런 읽기 전용
#: 코드다. **스냅샷에서 봤다는 것은 보낼 수 있다는 뜻이 아니다.**
OFFICIAL_RETURN_REASONS = (
    "INTENT_CHANGED", "COLOR_AND_SIZE", "WRONG_ORDER", "PRODUCT_UNSATISFIED",
    "DELAYED_DELIVERY", "SOLD_OUT", "DROPPED_DELIVERY", "BROKEN",
    "INCORRECT_INFO", "WRONG_DELIVERY", "WRONG_OPTION",
)

#: 판매자 반품 접수 사유 코드 → 사람이 읽는 라벨 (T8-S1).
#: **취소 코드와 다른 목록이다** — `CANCEL_REASONS` 를 재사용하지 않는다.
#:
#: 우리 업무에서 **실제로 발생하는 사유만** 둔다(사용자 확인 2026-08-27). 우리 스토어의
#: 반품은 **실물이 없다** — 시공 제품이라 시공 전에는 물건이 고객 집에 갈 수 없고,
#: 반품은 곧 **발송 처리된 주문건의 주문 취소**다(발송 전은 취소, 발송 후는 반품).
#: 그래서 실제 사유는 셋뿐이다: ① 고객 변심·주문 취소 ② 색상·사이즈 변경
#: ③ 실측 후 최종 견적이 주문 금액과 달라 **재결제하려고** 하는 반품.
#: 범례에 "금액 정정·재결제" 코드는 **없다**(11종 전수 확인). ① 은 `INTENT_CHANGED`,
#: ② 는 `COLOR_AND_SIZE`, ③ 은 담당자가 둘 중 실제에 맞는 쪽을 고른다(아래 참조).
#:
#: **`WRONG_DELAYED_DELIVERY` 를 뺐다 — 보낼 수 없는 코드였다.** 위 범례 11종 밖이다.
#: 스테이징 관측(392행 전수: 등장 18회 / 링크 9건)은 네이버가 **준** 값(읽기)이지
#: 우리가 **보낼 수 있다는** 증명이 아니다.
#: 릴리즈 노트 #705: "반품 요청 또는 취소 요청 시 대상 주문건의 클레임 요청 사유 중
#: **실제 사용이 불가능한 코드가 포함되어 제공된 것을 확인**하였습니다." 반품 접수는
#: 실호출 0회라 이 400 을 아무도 만난 적이 없었다.
#:
#: **나머지 9종을 안 넣는다.** 배송 지연·품절·파손·오배송은 실물이 오가지 않는 우리
#: 업무에서 발생할 수 없다. 목록에 있으면 언젠가 누가 고른다.
#:
#: **제재 경고 전문(#2823)** — 앞절만 인용하면 우리 매핑을 겨누는 뒷절이 사라진다:
#: "실제 취소 사유(클레임 요청 사유)와 다른 사유로 취소 클레임을 처리하거나 **구매자의
#: 주문 취소(청약 철회) 의사가 없음에도 임의로 주문을 취소하는 경우** 고의적 부당행위로
#: 간주하여 판매자 불이익이 발생할 수 있습니다."
#: 뒷절이 사례 ③(재결제 목적)을 정확히 겨눈다. 그래서 이 목록으로 보내는 것은
#: **고객이 그 주문의 취소에 동의한 건에 한한다** — 판매자가 금액을 고치려고 임의로
#: 넣는 것이 아니다. 이 조건을 화면 경고로 띄웠다가 **뺐다**(사용자 결정 2026-08-27):
#: 담당자가 이미 아는 내용이라 화면만 복잡해진다. **업무 규칙으로 지킨다** — 코드나
#: 화면이 강제하지 않는다는 뜻이니, 나중에 이 자리를 손대는 사람은 조건이 사라진 것으로
#: 읽지 마라.
#:
#: 사례 ③(재결제)은 `INTENT_CHANGED` 와 `COLOR_AND_SIZE` 중 **담당자가 실제에 맞는 쪽을
#: 고른다**(사용자 결정 2026-08-27). 규격이 실제로 바뀌어 금액이 달라진 건이면 색상·사이즈
#: 변경이 사실이고, 그냥 그 주문을 접는 것이면 구매 의사 취소가 사실이다.
#:
#: **돈**: 여기 둘 다 **구매자 귀책**이다(#1170: "스마트스토어는 클레임 사유에 따라 대상
#: 클레임의 귀책 주체를 판별하며 귀책 주체에 따라 클레임 배송비의 부담자가 결정됩니다").
#: 실물 회수가 없는데도 상품에 설정된 반품배송비가 구매자에게 청구될 수 있다 — 실제 청구
#: 여부는 상세 응답의 `claimDeliveryFeeDemandAmount` 로만 판정한다(실물 1건 때 확인).
#:
#: **읽기 쪽은 좁히지 않는다** — `mapping` 이 스냅샷의 `returnReason` 을 그대로 보여주는
#: 것은 우리가 보낸 값이 아니라 네이버가 준 값이고, 목록에 없다고 화면에서 지우면
#: 사실이 사라진다. 좁히는 것은 **우리가 보내는 값**뿐이다.
RETURN_REASONS = {
    "INTENT_CHANGED": "구매 의사 취소",
    "COLOR_AND_SIZE": "색상 및 사이즈 변경",
}

#: 회수 방법 — **이 값 하나만 쓴다** (T8-S1).
#:
#: 실물 회수가 있어서가 아니다 — 시공 전 발송이라 고객 집에 간 물건 자체가 없고,
#: 반품은 주문(금액)만 움직인다. 이 값을 고정하는 이유는 **오발송을 막는 것**이다.
#:
#: 다른 코드(`RETURN_DESIGNATED`·`RETURN_DELIVERY`)를 보내면 **API 값이 무시되고
#: 상품정보에 설정된 택배사가 고객 집으로 자동 수거를 간다** — 우리가 부르지 않은
#: 택배차가 고객 집 앞에 서고, 되돌릴 수 없다. 그래서 다른 값은 **상수로도 두지 않는다**
#: (목록에 있으면 언젠가 누가 고른다).
#: 스테이징 실물 33건이 전부 이 값이고 송장번호는 한 건도 없다 — 네이버가 받는다는 관측이다.
RETURN_COLLECT_METHOD = "RETURN_INDIVIDUAL"

#: 취소 표식의 **범위**(``triage_state.fulfillment.cancel_scope``) — NVCLAIM-PARTIAL-01
#: (2026-09-11, 결정 5). ``partial`` 은 상품주문 일부만 골라 낸 취소라 **그 행만** 발주확인·
#: 발송 대상에서 빠지고 집은 잠기지 않는다. ``household`` — 그리고 키가 없는 **옛 표식** —
#: 은 집 전체 취소라 오늘처럼 집 전체를 막는다(:func:`cancel_locks_household_state`).
CANCEL_SCOPE_PARTIAL = "partial"
CANCEL_SCOPE_HOUSEHOLD = "household"

#: KST — 네이버는 발송일에 타임존이 붙은 ISO8601 을 요구한다.
KST = timezone(timedelta(hours=9))


class FulfillmentError(RuntimeError):
    """발주확인·발송처리 실패. 사유 문장을 그대로 사람에게 보여준다."""


def household_key(link: ExternalOrderLink) -> tuple[str, str, str]:
    """이 링크가 속한 '집' 키 — 화면이 집을 가르는 것과 **같은 규칙**.

    화면 큐(:func:`foms.web.admin.naver_ingest._group_queue`)는
    :func:`mapping.group_key` ``(주문번호, 수취인 전화, 주소)`` 로 집을 가른다.
    여기서 주문번호만 보면 **분할배송**(같은 주문번호·다른 주소)에서 화면이 두 줄로
    보여준 것을 워커가 한 번에 처리한다 — A집만 골랐는데 B집까지 네이버로 나가고,
    그 호출은 되돌릴 수 없다.

    Args:
        link: ``ExternalOrderLink`` 행.

    Returns:
        같은 값이면 같은 집. 원본이 깨져 키를 못 만들면 그 링크 혼자인 집으로 본다
        (화면과 같은 폴백 — 큐에서 조용히 사라지는 것보다 낫다).
    """
    from foms.services.integrations.naver_commerce.mapping import group_key

    try:
        key = group_key(link.raw_snapshot or {})
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        logger.warning("[NAVER] 집 키 계산 실패(link %s): %s", link.id, exc)
        return ("__ungrouped__", str(link.id), "")
    if not any(part for part in key):
        # 원본이 비어 키가 통째로 빈 경우(예외는 안 난다) — 서로 다른 주문이 같은 키로
        # 붙어 한 집처럼 읽힌다. 그럴 땐 링크 단독으로 센다.
        return ("__ungrouped__", str(link.id), "")
    return key


def is_place_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **발주확인이 아직 남았는가** — 화면 재진술과 서버 처리의 공통 술어.

    :func:`confirm_place_order` 가 실제로 보낼 대상(``todo``)을 고르는 조건 그대로다.
    화면이 이 술어를 안 쓰고 집 전체 수로 재진술하면 "3건 보냅니다"라고 읽히는데 2건만
    나간다 — 계약 §0-2(모달 재진술 == 서버가 처리할 건수) 위반이다(2026-08-23 CEO 검수).

    판매자센터에서 손으로 확인한 건은 우리 상태 표식(``place_confirmed_at``)이 없고
    컬럼만 ``OK`` 라, 둘을 함께 본다.

    Args:
        link: 수집 링크.

    Returns:
        아직 발주확인이 안 된 건이면 True.
    """
    return not (_state(link).get("place_confirmed_at")
                or (link.place_order_status or "").strip().upper()
                in CONFIRMED_PLACE_STATUSES)


def is_dispatch_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **발송처리가 아직 남았는가** — 화면 재진술과 서버 처리의 공통 술어.

    :func:`dispatch_order` 가 실제로 보낼 대상(``todo``)을 고르는 조건 그대로다.
    신호는 **두 벌**이다 — ①우리 표식(``dispatched_at``) ②네이버 원본
    ``delivery.sendDate``(:func:`_naver_dispatched_at` — 판매자센터에서 사람이 직접 보낸
    발송). ②를 빼고 화면이 우리 표식만 세면 "3건을 발송처리로 보냅니다"라고 읽히는데
    서버는 1건만 보낸다 — 계약 §0-2(모달 재진술 == 서버가 처리할 건수) 위반이고,
    되돌릴 수 없는 경로의 과대 진술은 그 자체가 사고다
    (설계서 ``2026-08-29-naver-origin-cleanup-strip_SPEC.md`` §7-E 에 남아 있던 결함,
    2026-09-02 수정).

    :func:`bulk_dispatch.dispatch_pending_clause` 는 같은 축의 **SQL** 술어다(부분 인덱스
    조건식과 글자까지 같아야 해서 별도로 있다). 파이썬 판정은 이 함수 하나뿐이다.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        아직 발송처리가 나가지 않은 건이면 True.
    """
    return not (_state(link).get("dispatched_at") or _naver_dispatched_at(link))


def _links_of_group(session: Session, link_id: int) -> list[ExternalOrderLink]:
    """같은 **집**의 링크 전부(한 집은 통째로 처리한다).

    1차로 같은 네이버 주문번호를 모으고(인덱스 있는 축), 그중 :func:`household_key` 가
    같은 것만 남긴다. 분할배송에서 화면이 가른 집과 서버가 처리하는 대상이 어긋나지 않게
    하는 자리다.
    """
    link = (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.id == link_id, ExternalOrderLink.channel == CHANNEL)
        .first()
    )
    if link is None:
        raise FulfillmentError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")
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


def links_of_group(session: Session, link_id: int) -> list[ExternalOrderLink]:
    """같은 **집**의 링크 전부 — 모듈 밖에서 쓰는 공개 이름.

    발주확인·발송처리·취소가 쓰는 집 판정(:func:`_links_of_group`)을 그대로 내보낸다.
    "다시 읽기"(T4)가 같은 집을 대상으로 삼아야 화면이 가른 집과 어긋나지 않는다 —
    집 판정을 부르는 쪽에서 다시 짜면 분할배송에서 남의 집이 섞인다.

    Args:
        session: DB 세션(읽기만 한다).
        link_id: 기준 수집 링크 id.

    Returns:
        같은 집의 링크 목록(수집 순서). 링크가 없으면 :class:`FulfillmentError`.
    """
    return _links_of_group(session, link_id)


def _is_addon_link(link: ExternalOrderLink) -> bool:
    """이 링크가 **추가구성상품**인가 (NVCLAIM-ORDER-01, 2026-09-02).

    판정은 읽기 쪽과 **한 벌**이다(:func:`mapping.is_addon_detail`) — ``productClass`` 가
    ``추가구성상품`` 인가만 본다. ``productClass`` 의 **전체 범례는 미공개**라(커머스API
    Discussion #2588) 본품 값 화이트리스트를 만들지 않는다. 부정 판정만 안전하다.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        추가구성상품이면 True. 값이 없는 옛 원본은 **본품**으로 본다(모르면 뒤로 보낸다 =
        클레임에서는 나중에, 발송에서는 먼저 — 둘 다 현행 순서와 같은 안전측).
    """
    from foms.services.integrations.naver_commerce.mapping import is_addon_detail

    return is_addon_detail(link.raw_snapshot or {})


def product_class_known(link: ExternalOrderLink) -> bool:
    """이 상품주문의 **본품/추가구성상품 판정에 근거가 있는가** (감사 F12).

    :func:`_is_addon_link` 은 ``productClass`` 가 없으면 **본품으로 본다** — 모르면 뒤로
    보낸다는 안전측 기본값이다(클레임에서는 나중, 발송에서는 먼저). 문제는 그 기본값이
    화면에서 `본품` 이라는 **단정**으로 읽힌다는 것이다. 옛 수집분에는 이 필드가 없고,
    그 집에서는 호출 순서가 사실상 ``id.asc`` 로 돌아가며 반품 범위 검사
    (:func:`addon_return_gap`)도 추가구성상품을 세지 못해 **덜 막는** 쪽으로 샌다.

    판정을 바꾸지는 않는다(모르는 값을 추가구성상품으로 단정하면 반대 방향으로 틀린다).
    대신 **모른다는 사실을 값으로 만든다** — 화면이 `구성 미상` 이라고 말할 수 있게.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        ``productClass`` 원문이 있으면 True.
    """
    from foms.services.integrations.naver_commerce.mapping import unwrap_detail

    _order, product_order, _shipping = unwrap_detail(link.raw_snapshot or {})
    return bool(str(product_order.get("productClass") or "").strip())


def claim_call_order(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """클레임 **요청·승인** 호출 순서 — 추가구성상품 먼저, 본품 나중 (NVCLAIM-ORDER-01).

    근거(네이버 공식 FAQ, GitHub Discussion #1321, author ``commerce-api-naver``,
    https://github.com/commerce-api-naver/commerce-api/discussions/1321 — 원문):

        발송 처리(취소 철회)는 "본상품 → 추가구성상품" 순서로, 클레임 요청/승인은
        "추가구성상품 → 본상품" 순서로 호출해야 합니다.

        **클레임 요청/승인** — 조건: 모두 취소 요청, 취소 요청 승인, 반품 요청, 반품 승인,
        교환 재배송 처리를 진행하려는 경우. 처리 순서: 1. 추가상품 상품주문번호
        2. 본상품 상품주문번호

    2026-09-01 사고: 황민철 집(ERP 5026)에서 본품이 먼저 나가 네이버가
    ``추가상품 반품진행 후, 본 상품 반품진행을 할 수 있습니다.`` 로 거절했고, 추가상품 3건만
    환불 확정된 채 본품이 남았다. 순서는 **호출자 책임**이다 — 커머스API 는 1회 호출에
    상품주문 1건만 받는다(Discussion #1410).

    **왜 집 전체를 한 줄로 세워도 되는가(초집합 증명).** 규격이 요구하는 것은 "각 본품보다
    그 본품의 추가상품이 먼저"라는 **본품별** 선행조건이다. ``[추가상품 전부…, 본품 전부…]``
    라는 평평한 순서는 어떤 본품을 골라도 그 본품의 추가상품이 **전부 앞부분(prefix)** 에
    들어가므로, 본품별 선행조건을 하나도 빠짐없이 만족한다. 즉 본품별 끼워넣기(interleaving)
    없이도 규격의 초집합이다.

    **본품별 끼워넣기로 "개선"하지 말 것.** 어느 추가상품이 어느 본품의 것인지는
    :mod:`...attribution` 의 **추정**이다 — 갈리면
    :data:`attribution.REASON_UNRESOLVED` ("본품 사양이 갈린다 — 선택 필요")를 돌려주고,
    :func:`mapping.split_main_groups` 는 그 미정 옵션을 ``fallback_index`` 의 **아무 본품에나**
    붙인다. 끼워넣기를 도입하면 **되돌릴 수 없는 호출 순서**가 그 추정에 묶인다. 추정이 틀린
    집에서는 본품이 자기 추가상품보다 먼저 나가고, 그건 바로 위 사고의 재현이다.
    평평한 순서는 추정이 틀려도 절대 그렇게 되지 않는다.

    Args:
        links: 한 집(또는 그 부분집합)의 링크들 — 호출자가 보낼 순서로 준 목록.

    Returns:
        추가구성상품이 앞, 본품이 뒤인 새 목록. **안정정렬**이라 같은 부류 안에서는
        받은 순서(수집 순서 ``id asc``)가 그대로 보존된다.
    """
    return sorted(links, key=lambda row: 0 if _is_addon_link(row) else 1)


def dispatch_call_order(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """**발주확인·발송처리** 호출 순서 — 본품 먼저, 추가구성상품 나중 (NVCLAIM-ORDER-01).

    :func:`claim_call_order` 와 **반대 방향**이고, 근거는 같은 문서다(Discussion #1321):

        발송 처리 (취소 철회(거부)) — 처리 순서: 1. 본상품 상품주문번호
        2. 추가상품 상품주문번호

    **이건 무해한 정리가 아니라 잠재 결함을 막는 것이다.** 지금 본품이 먼저 나가는 것은
    :func:`_links_of_group` 의 ``ORDER BY id ASC`` (:file:`fulfillment.py` 의 ``id.asc()``)가
    수집 순서와 우연히 일치해서일 뿐, 어디에도 규격으로 적혀 있지 않다. 변경 피드 재수집으로
    추가상품 행이 본품보다 **낮은 id** 를 받는 집이 만들어지면 발송처리가 그 순간 규격을
    위반하고, 발송처리는 되돌릴 수 없다(구매자에게 '배송 시작'이 뜨고 정산 시계가 돈다).

    Args:
        links: 한 집(또는 그 부분집합)의 링크들 — 호출자가 보낼 순서로 준 목록.

    Returns:
        본품이 앞, 추가구성상품이 뒤인 새 목록(안정정렬 — 부류 안 순서는 보존).
    """
    return sorted(links, key=lambda row: 1 if _is_addon_link(row) else 0)


def household_exchange_in_flight(links: list[ExternalOrderLink]) -> bool:
    """집 안에 **진행 중인 교환**이 있는가 (NVCLAIM-ORDER-01 T4).

    가드를 라인 스코프로 좁히면서 **집 단위로 남겨 둬야 하는 유일한 축**이다. 교환은
    본품과 추가구성상품이 한 덩어리로 재배송되는 흐름이라, 형제 한 건에 교환이 돌면 그 집의
    다른 라인에 반품을 거는 것 자체가 어긋난다(#1321 도 교환 재배송을 클레임 순서 조건에
    함께 적는다).

    판정은 :func:`mapping.extract_claim` 의 **단계(phase)** + **종류(kind)** 로 한다.
    :data:`mapping.BLOCKING_CLAIM_STATUSES` 를 재사용하지 **않는다** — 그 집합에는
    ``EXCHANGE_*`` 가 아예 없고(:func:`_claim_guard` 도스트링이 R-4, 2026-08-28 로 기록),
    축도 다르다("주문을 만들면 안 되는가").

    Args:
        links: 한 집의 링크 전부.

    Returns:
        요청됨(``requested``)·처리중(``in_progress``) 단계의 교환이 하나라도 있으면 True.
        완료·거부된 교환은 진행 중이 아니다.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        CLAIM_PHASE_PROGRESS, CLAIM_PHASE_REQUESTED, claim_kind, extract_claim,
    )

    for row in links:
        claim = extract_claim(row.raw_snapshot or {})
        if claim_kind(claim) != "EXCHANGE":
            continue
        if (claim.get("phase") or "") in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS):
            return True
    return False


def _claim_guard(session: Session, links: list[ExternalOrderLink], *,
                 action: str, stamp: datetime,
                 scope: Optional[list[ExternalOrderLink]] = None) -> None:
    """진행 중인 클레임이 걸린 상품주문에는 네이버를 부르지 않는다.

    화면은 클레임 집을 잠그지만(집 단위), 화면만 믿으면 링크 id 를 아는 요청이 그대로
    통과한다. 발송처리는 구매자에게 "배송 시작"으로 보이고 되돌릴 수 없다 — 마지막 문을
    서버가 닫는다. 판정 기준은 화면과 같은 :func:`mapping.extract_claim` 이다.

    판정은 :func:`mapping.blocks_irreversible` 이다. 예전에는 ``claim["blocking"]`` 을 봤는데
    그 집합에 ``EXCHANGE_*`` 가 없어서 **교환이 도는 집에 불가역 반품 접수가 그대로
    나갔다** — 바로 아래 :func:`request_return` 이 주석으로 막는다고 적어 둔 경우다
    (R-4, 2026-08-28). ``blocking`` 은 "주문을 만들면 안 되는가"라 축이 다르다.

    **거절 사유를 상태에 남긴다.** web 은 enqueue 만 하고 즉시 "요청했습니다"로 답하므로,
    워커가 조용히 거절하면 사람은 보냈다고 믿는다 — 실패 띠가 유일한 통로다.

    **스코프(2026-09-02, NVCLAIM-ORDER-01 T4).** 기본은 예전 그대로 **집 단위**다
    (``scope=None`` → ``links`` 전부를 보고 전부에 사유를 찍는다). ``scope`` 를 주면 그
    목록만 보고 그 목록에만 사유를 찍는다 — 반품 접수가 그렇게 쓴다. 축이 다르기 때문이다:
    발주확인·발송처리·취소는 집을 통째로 닫는 조작이라 형제 한 건의 클레임이 집 전체를 막는
    것이 맞지만, 반품 접수는 **행 단위로 보낼 것을 고르는** 조작이라(``is_return_pending``)
    이미 반품이 끝난 형제가 남은 본품을 영영 잠그면 안 된다(RC3, 황민철 집 사고).

    **덤으로 고쳐지는 것: 무고한 형제의 빨간 띠.** 예전에는 거절할 때 집 **전부**에
    ``_mark_failures`` 를 찍어, 아무 잘못 없는 형제까지 화면에서 빨갛게 떴다. 라인 스코프
    에서는 실제로 막힌 라인에만 찍힌다 — **되돌리지 말 것**(집 단위 호출은 지금도 예전
    동작 그대로다).

    Args:
        session: DB 세션.
        links: 한 집의 링크들(스코프를 안 주면 이 목록이 곧 판정 대상이다).
        action: ``confirm`` / ``dispatch`` / ``cancel`` / ``return``
            (화면 재시도가 이 값을 본다).
        stamp: 기록 시각.
        scope: 판정·기록 대상을 좁힐 목록(기본 None = 집 전체).

    Raises:
        FulfillmentError: 클레임이 걸린 상품주문이 대상 안에 있을 때.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        blocks_irreversible, extract_claim,
    )

    targets = links if scope is None else scope
    for row in targets:
        claim = extract_claim(row.raw_snapshot or {})
        if not blocks_irreversible(claim):
            continue
        reason = (f"취소·반품·교환이 걸린 주문입니다({claim.get('label') or '클레임'}) — "
                  "판매자센터에서 처리하세요.")
        _mark_failures({str(r.external_id): r for r in targets},
                       {str(r.external_id): reason for r in targets},
                       action=action, stamp=stamp)
        session.flush()
        raise FulfillmentError(reason)


#: 수집이 성공한 상태. 이 밖의 링크는 원본이 불완전할 수 있어 네이버로 보내지 않는다.
HEALTHY_SYNC_STATUSES = ("COLLECTED", "LINKED")


def _broken_collection_guard(session: Session, links: list[ExternalOrderLink], *,
                             action: str, stamp: datetime) -> None:
    """수집이 실패·보류된 상품주문이 섞인 집은 네이버를 부르지 않는다.

    화면(:func:`foms.web.admin.naver_ingest._place_groups`)이 ``FAILED``·``PENDING_REVIEW``
    를 목록에서 빼지만 **그건 화면일 뿐**이다. ``_links_of_group`` 은 상태를 안 보고,
    이력 탭의 '워크벤치' 링크는 ``PENDING_REVIEW`` 링크를 그대로 열어 준다 —
    그 집에서 발주확인 버튼이 열린다(2026-08-23 리뷰 H-B). 마지막 문은 서버가 닫는다.

    발주확인은 되돌릴 수 없다. 원본이 깨진 건을 네이버에 확정으로 보내면, 잘못 매핑된
    주문이 그대로 확정된다.

    Args:
        session: DB 세션.
        links: 한 집의 링크들.
        action: 화면 재시도가 보는 값(``confirm``).
        stamp: 기록 시각.

    Raises:
        FulfillmentError: 수집이 성공하지 않은 상품주문이 하나라도 있을 때.
    """
    broken = [row for row in links
              if (row.sync_status or "") not in HEALTHY_SYNC_STATUSES]
    if not broken:
        return
    reason = ("수집이 완료되지 않은 상품주문이 있는 건입니다"
              f"({', '.join(sorted({str(r.sync_status) for r in broken}))}) — "
              "수집을 먼저 정상화하세요.")
    _mark_failures({str(r.external_id): r for r in links},
                   {str(r.external_id): reason for r in links},
                   action=action, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def _cancel_guard(session: Session, links: list[ExternalOrderLink], *,
                  action: str, stamp: datetime) -> list[ExternalOrderLink]:
    """집 안에 **우리가 취소한** 상품주문이 있을 때 발주확인·발송처리를 어떻게 다룰지 정한다.

    :func:`_claim_guard` 로는 못 막는다 — 그건 ``raw_snapshot`` 의 네이버 클레임을 읽는데,
    우리가 방금 낸 취소는 **다음 수집 스윕 전까지 스냅샷에 없다**. 그 사이 발송처리를 누르면
    취소한 상품주문에 되돌릴 수 없는 호출이 나간다(2026-08-23 리뷰 [치명]).

    **집 전체를 막는 경우는 둘이다**(결정 5, 2026-09-11 — 예전 "한 건이라도 취소됐으면 집
    전체" 규칙을 표식 기반으로 완화했다):

    * 집 단위 취소 표식 — ``canceled_at`` 이 있고 ``cancel_scope`` 가 ``partial`` 이 아닌 행
      (키 없는 옛 표식 포함, :func:`cancel_locks_household_state`)이 하나라도 있다.
    * 취소가 **실패한 채 남은** 행(``last_error`` 가 있고 ``last_error_action == "cancel"``)이
      있다 — 남은 건을 발송할 상황이 아니라 취소를 다시 보낼 상황이다.

    그 밖이면 막지 않고 **일부 선택 취소**로 취소된 행(:func:`is_partial_canceled`)을 돌려준다.
    호출자는 그 행만 대상에서 뺀다 — 부분 취소 뒤 남은 상품주문은 발주확인·발송이 열린다.

    Args:
        session: DB 세션.
        links: 한 집의 링크들.
        action: ``confirm`` / ``dispatch`` (화면 재시도가 이 값을 본다).
        stamp: 기록 시각.

    Returns:
        발주확인·발송 대상에서 **빼야 할** 부분 취소 행 목록(집이 잠기지 않았을 때).

    Raises:
        FulfillmentError: 집 단위 취소 표식 또는 취소 실패 잔존이 있을 때.
    """
    locked = [row for row in links if cancel_locks_household_state(_state(row))]
    failed = [row for row in links
              if str(_state(row).get("last_error") or "").strip()
              and _state(row).get("last_error_action") == "cancel"]
    if not locked and not failed:
        return [row for row in links if is_partial_canceled(row)]
    if locked:
        canceled = [row for row in links if _state(row).get("canceled_at")]
        reason = ("취소한 주문입니다 — 발주확인·발송처리를 보내지 않습니다"
                  f"(취소된 상품주문 {len(canceled)}건).")
    else:
        reason = (f"취소가 실패한 상품주문이 있습니다({len(failed)}건) — 발주확인·발송처리를 "
                  "보내지 않습니다. 취소를 먼저 끝내세요.")
    # 취소 실패 기록(`last_error_action == "cancel"`)은 **덮지 않는다** — 덮으면 다음 클릭에서
    # 이 가드의 근거가 사라져, 취소하려던 행에 발송이 그대로 나간다(불가역).
    targets = [row for row in links if row not in failed]
    _mark_failures({str(row.external_id): row for row in targets},
                   {str(row.external_id): reason for row in targets},
                   action=action, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def _state(link: ExternalOrderLink) -> dict[str, Any]:
    """링크의 fulfillment 상태(없으면 빈 dict)."""
    state = link.triage_state if isinstance(link.triage_state, dict) else {}
    value = state.get(STATE_KEY)
    return dict(value) if isinstance(value, dict) else {}


def _write_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """fulfillment 상태를 병합 저장한다(다른 축은 건드리지 않는다)."""
    state = marks_to_change(link)
    current = dict(state.get(STATE_KEY) or {})
    current.update(patch)
    state[STATE_KEY] = current
    link.triage_state = state
    flag_modified(link, "triage_state")


def _dispatch_timestamp(now: datetime) -> str:
    """네이버가 요구하는 발송일 형식(ISO8601 밀리초 + 타임존)."""
    kst = now.replace(tzinfo=timezone.utc).astimezone(KST) if now.tzinfo is None else now.astimezone(KST)
    return kst.strftime("%Y-%m-%dT%H:%M:%S.") + f"{kst.microsecond // 1000:03d}" + kst.strftime("%z")[:3] + ":" + kst.strftime("%z")[3:]


def _split_result(payload: Any, ids: list[str], *,
                  known: Optional[Container[str]] = None) -> tuple[list[str], dict[str, str]]:
    """네이버 200 응답을 **건별 성공/실패**로 가른다.

    커머스API 는 HTTP 200 을 주면서 body 안에 건별 실패를 담는다
    (``failProductOrderInfos``). 그걸 안 보면 실패한 상품주문에도 성공 도장이 찍히고,
    멱등 규칙 때문에 **다시는 보내지지 않는다** — 조용한 미발송이 된다.

    모르는 모양의 응답(성공 목록 키도 실패 목록 키도 없는 body)은 예전처럼 전부 성공으로
    본다. 판단 근거가 없는데 실패로 몰면 이미 나간 호출을 사람이 다시 보내게 된다.

    Args:
        payload: 클라이언트가 돌려준 응답 payload.
        ids: 이번 호출로 보낸 상품주문번호 목록.
        known: 우리가 아는 상품주문번호. 주면 그 밖의 번호로 온 거절은 번호 없이 온 거절처럼 센다.
            누구의 거절인지 알 수 없어, 성공이라고 적혀 오지 않은 건은 성공으로 치지 않는다.

    Returns:
        ``(성공한 id 목록, {실패한 id: 사유})``.
    """
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, dict):
        data = payload if isinstance(payload, dict) else {}

    failures: dict[str, str] = {}
    #: 상품주문번호가 없어 어느 건인지 모르는 실패 항목의 사유. 버리면 "실패 목록이 없다"가
    #: 되어 전부 성공 도장이 찍히고, 멱등 규칙 때문에 영영 재발송되지 않는다.
    unattributed: list[str] = []
    whose = "상품주문번호가 없습니다"
    for row in (data.get("failProductOrderInfos") or []):
        if not isinstance(row, dict):
            continue
        reason = str(row.get("message") or row.get("failMessage")
                     or row.get("reason") or "네이버가 실패로 처리했습니다.")[:500]
        pid = str(row.get("productOrderId") or "").strip()
        if pid and known is not None and pid not in known:
            logger.warning("[NAVER] 우리 주문에 없는 번호를 거절했다는 답이 옴 pid=%s: %s", pid, reason)
            whose, pid = "우리 주문에 없는 번호입니다", ""
        if not pid:
            unattributed.append(reason)
            continue
        failures[pid] = reason

    raw_success = data.get("successProductOrderIds")
    if raw_success is None:
        infos = data.get("successProductOrderInfos")
        if isinstance(infos, list):
            raw_success = [row.get("productOrderId") for row in infos if isinstance(row, dict)]
    if isinstance(raw_success, list):
        reported_ok = {str(x) for x in raw_success if x}
        for pid in ids:
            # 성공 목록에도 실패 목록에도 없는 건 = 네이버가 처리했다고 말하지 않은 건.
            if pid not in reported_ok and pid not in failures:
                # 무기명 실패 사유가 함께 왔으면 그걸 붙인다 — 네이버가 준 진단을 버리면
                # 사람이 무엇을 고쳐야 하는지 알 수 없다.
                extra = ("; ".join(unattributed))[:400]
                failures[pid] = ("네이버가 성공 목록에 넣지 않았습니다."
                                 + (f" 사유: {extra}" if extra else ""))
    elif unattributed:
        # 실패는 왔는데 어느 건인지 모르고 성공 목록도 없다 — 누가 됐는지 알 수 없으므로
        # 아무에게도 성공 도장을 찍지 않는다(사람이 사유를 보고 다시 보낸다).
        # 무엇이 처리됐는지 알 수 없다. 성공 도장을 찍으면 진짜 안 나간 건이 영영 묻히고,
        # 안 찍으면 재시도가 이미 나간 건을 다시 부를 수 있다. 되돌릴 수 없는 쪽(미발송)을
        # 피하는 대신, 재시도 전에 판매자센터를 확인하라고 사유에 적는다.
        detail = "; ".join(unattributed)[:400]
        for pid in ids:
            if pid not in failures:
                failures[pid] = (f"네이버가 실패를 알렸으나 {whose}: {detail} "
                                 "— 다시 보내기 전에 판매자센터에서 처리 상태를 확인하세요.")
    elif not failures:
        # **모양 미상**(성공 목록 키도 실패 목록 키도 없는 body). 단건 API 는 200 이 곧
        # 성공이라 이 경로가 정상 동작이지만, 배치 API 의 응답 스키마가 바뀌면 같은
        # 경로로 **조용한 미처리**가 된다 — 전건 성공 도장이 찍히고 멱등 규칙 때문에
        # 다시는 안 나간다. 판정은 바꾸지 않고(근거 없이 실패로 몰면 이미 나간 호출을
        # 사람이 다시 보낸다) **관측만 남긴다**: 여러 건을 한 번에 보낸 호출이 모양 미상
        # 응답을 받으면 그건 스키마가 바뀌었다는 신호다(감사 F13).
        if len(ids) > 1:
            logger.warning("[NAVER] 응답 모양 미상 — 성공/실패 목록이 없어 %d건을 전건 "
                           "성공으로 처리했다. 응답 키: %s", len(ids),
                           sorted(data.keys())[:20])
        return list(ids), {}

    return [pid for pid in ids if pid not in failures], failures


def _mark_failures(rows: dict[str, ExternalOrderLink], failures: dict[str, str],
                   *, action: str, stamp: datetime) -> None:
    """실패한 상품주문에 사유를 남긴다 — **어느 작업**이 실패했는지 함께.

    화면의 '실패한 집만 다시 시도' 가 이 값을 보고 같은 작업으로 재시도한다. 없으면
    발송처리 실패를 발주확인으로 재시도하게 되고, 그건 멱등 규칙에 걸려 조용히 넘어간 뒤
    실패 띠만 영원히 남는다.
    """
    for pid, reason in failures.items():
        row = rows.get(pid)
        if row is None:
            continue
        _write_state(row, {"last_error": reason, "last_error_at": stamp.isoformat(),
                           "last_error_action": action})


def _clear_old_failures(rows: list[ExternalOrderLink]) -> None:
    """이미 발주확인이 끝난 건에 남은 낡은 실패 사유를 지운다.

    판매자센터에서 손으로 처리한 집은 우리 재전송이 성공할 일이 없어, 안 지우면 빨간 띠가 영구히 남는다
    (예전에는 재전송 성공이 지워 주던 자가치유 경로다).
    """
    for row in rows:
        if str(_state(row).get("last_error") or "").strip():
            _write_state(row, {"last_error": "", "last_error_at": "", "last_error_action": ""})


def confirm_place_order(session: Session, client: Any, *, link_id: int,
                        actor_user_id: Optional[int] = None,
                        now: Optional[datetime] = None) -> dict[str, Any]:
    """한 집을 발주확인 처리한다 (WORKER 실행).

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: :class:`~...client.NaverCommerceClient`.
        link_id: 기준 링크 id.
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"confirmed": [...], "skipped": [...]}`` — 이미 처리된 건은 skipped.

    Raises:
        FulfillmentError: 링크가 없거나 네이버 호출이 실패했을 때.
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    # 일부 선택 취소로 취소된 행은 대상이 아니다(결정 5) — 클레임 가드도 남은 행만 본다.
    # 재수집 뒤 그 행의 스냅샷에는 CANCEL_DONE 이 실리는데, 그것이 형제를 잠그면 안 된다.
    partial = [row for row in links if is_partial_canceled(row)]
    _claim_guard(session, links, action="confirm", stamp=stamp,
                 scope=[row for row in links if row not in partial])
    excluded = _cancel_guard(session, links, action="confirm", stamp=stamp)
    _broken_collection_guard(session, links, action="confirm", stamp=stamp)
    # 컬럼(place_order_status)도 함께 본다 — 판매자센터에서 손으로 발주확인한 형제를
    # 다시 보내면 네이버가 그 건을 실패로 돌려주고, 정상인데 빨간 띠가 남는다.
    # (발송처리 쪽 not_confirmed 판정은 이미 둘을 함께 본다.)
    #
    # 순서는 **본품 먼저**다(:func:`dispatch_call_order`, #1321). 아래 ``ids`` 가 이 목록
    # 순서 그대로 나가므로 호출 순서가 결정되는 자리는 여기다.
    todo = dispatch_call_order([row for row in links
                                if is_place_pending(row) and row not in excluded])
    settled = [row for row in links if row not in todo]
    if not todo:
        _clear_old_failures(settled)
        session.flush()
        return {"confirmed": [], "skipped": [row.external_id for row in links]}

    ids = [str(row.external_id) for row in todo]
    by_id = {str(row.external_id): row for row in todo}
    try:
        response = client.confirm_place_orders(ids)
    except Exception as exc:  # noqa: BLE001 - 사유를 상태에 남기고 그대로 올린다
        _clear_old_failures(settled)
        _mark_failures(by_id, {pid: str(exc)[:500] for pid in ids},
                       action="confirm", stamp=stamp)
        session.flush()
        logger.warning("[NAVER] 발주확인 실패 link=%s: %s", link_id, exc)
        raise FulfillmentError(f"발주확인에 실패했습니다: {exc}") from exc

    ok_ids, failures = _split_result(response, ids)
    _clear_old_failures(settled)
    _mark_failures(by_id, failures, action="confirm", stamp=stamp)
    for pid in ok_ids:
        row = by_id[pid]
        _write_state(row, {"place_confirmed_at": stamp.isoformat(),
                           "place_confirmed_by": actor_user_id,
                           "last_error": "", "last_error_at": "", "last_error_action": ""})
        # 화면 필터가 보는 사본도 같이 올린다(다음 스윕을 기다리지 않게).
        row.place_order_status = "OK"
    session.flush()
    if failures:
        # 성공분은 위에서 확정했다 — 워커가 이 예외에서 commit 하므로 그 표식은 남고,
        # 재시도는 실패한 상품주문만 다시 보낸다.
        logger.warning("[NAVER] 발주확인 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail = "; ".join(f"{pid}: {reason}" for pid, reason in failures.items())
        raise FulfillmentError(f"발주확인 일부가 실패했습니다: {detail}")
    logger.info("[NAVER] 발주확인 완료 link=%s 건수=%d", link_id, len(ok_ids))
    return {"confirmed": ok_ids, "skipped": [row.external_id for row in links if row not in todo]}


#: ``last_error_action`` 이 없는 옛 실패 기록이 읽히는 이름. 화면
#: (:func:`naver_ingest._failure_rows`)이 쓰는 기본값과 **글자 그대로 같아야 한다** —
#: 두 곳이 갈리면 띠에 보이는 줄과 `확인함` 이 지우는 줄이 어긋난다.
_DEFAULT_FAILURE_ACTION = "confirm"


def failure_action(link: ExternalOrderLink) -> str:
    """이 상품주문이 **어느 작업**에서 실패했나 (실패 기록이 없으면 빈 문자열).

    실패는 작업별로 뜻이 다르다 — 발주확인 실패와 반품 접수 실패는 대응도, 다음에
    눌러야 할 버튼도 다르다. 실패 띠가 집당 한 줄이면서 그 한 줄이 **작업 하나**를
    말하는 이유이고(:func:`naver_ingest._failure_rows`), `확인함` 의 범위를 정하는
    축도 이것이다(NVCLAIM-ORDER-01 RC5 2차).

    Args:
        link: 판정할 링크(상품주문 1건).

    Returns:
        소문자 작업 이름(``confirm``·``dispatch``·``cancel``·``return`` …).
        실패 사유가 비어 있으면 빈 문자열. 사유는 있는데 작업 이름이 없는 옛 기록은
        :data:`_DEFAULT_FAILURE_ACTION` 으로 읽는다(화면과 같은 규칙).
    """
    state = _state(link)
    if not str(state.get("last_error") or "").strip():
        return ""
    return str(state.get("last_error_action") or _DEFAULT_FAILURE_ACTION).strip().lower()


#: 클레임이 확정되면 **같은 축의** 실패만 내린다 (2026-09-04). 축을 넘어 지우면
#: 발주확인·반품 실패가 조용히 사라진다 — 반품 축 ``last_error`` 는 "이 본품은 환불되지
#: 않았다"는 유일한 DB 흔적이다(황민철 집 ERP 5026). 반품 **거부**는 넣지 않는다:
#: 거부는 클레임을 끝내지만 우리 접수 실패를 무효로 만들지 않는다.
CLAIM_SETTLED_CLEARS: dict[str, tuple[str, ...]] = {
    "cancel-approve": ("cancel", "cancel-approve"),
    "return-approve": ("return", "return-approve"),
}


def _demote_failure(row: ExternalOrderLink, *, action: str, stamp: datetime,
                    reason: str, actor_user_id: Optional[int] = None) -> None:
    """실패 사유를 지우지 않고 **내린다** — 규칙 한 벌 (RC5 · 2026-09-04 공유화).

    사람이 ``확인함`` 으로 닫는 자리와, 클레임 확정이 같은 축을 닫는 자리가 **같은 모양**을
    써야 나중에 "무엇을 무엇이 닫았나"를 DB 하나로 답할 수 있다.

    Args:
        row: 대상 링크.
        action: 내리는 실패의 작업 축(``cancel``·``confirm`` …).
        stamp: 시각.
        reason: 누가 닫았나 — ``human-ack``(사람) · ``cancel-approved``/``return-approved``
            (클레임 확정이 닫음).
        actor_user_id: 사람이 닫았으면 그 사람, 시스템이면 None.
    """
    text = str(_state(row).get("last_error") or "")
    _write_state(row, {"last_error": "", "last_error_at": "", "last_error_action": "",
                       # 증거는 지우는 게 아니라 내린다(RC5).
                       "last_error_cleared": text,
                       "last_error_cleared_action": action,
                       "failure_cleared_at": stamp.isoformat(),
                       "failure_cleared_reason": reason,
                       "failure_cleared_by": actor_user_id})


def _clear_settled_failures(rows: list[ExternalOrderLink], *, approve_action: str,
                            stamp: datetime) -> list[int]:
    """클레임 승인이 성공한 상품주문의 **같은 축** 실패를 내린다 (2026-09-04).

    성공이 실패를 안 지워서, 취소 승인으로 환불까지 끝난 집에 "취소 실패" 빨간 띠가 그대로
    남았다(운영 실측 2026-09-04 10:05 실패 → 10:12 승인 성공, 띠는 그대로). 범위는 **성공한
    상품주문 그 자체 · 축 2개**로 최소한이다 — 집 전체·전 축을 지우던 옛 동작이 RC5 에서
    되돌려진 그 경로다.

    Args:
        rows: 승인이 성공한 링크들.
        approve_action: ``cancel-approve`` 또는 ``return-approve``.
        stamp: 시각.

    Returns:
        실제로 내린 링크 id 목록.
    """
    axes = CLAIM_SETTLED_CLEARS.get(approve_action, ())
    if not axes:
        return []
    cleared: list[int] = []
    for row in rows:
        action = failure_action(row)
        if not action or action not in axes:
            continue
        _demote_failure(row, action=action, stamp=stamp,
                        reason=f"{approve_action}d" if approve_action.endswith("e")
                        else approve_action)
        cleared.append(int(row.id))
    if cleared:
        logger.info("[NAVER] 클레임 확정으로 %s 축 실패 %d건을 내렸다 link_ids=%s",
                    approve_action, len(cleared), cleared)
    return cleared


def clear_failure(session: Session, *, link_id: int,
                  actor_user_id: Optional[int] = None,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """사람이 **확인한 그 실패만** 지운다 (네이버를 부르지 않는다 — web 에서 돌아도 된다).

    실패 사유는 성공한 재시도가 지운다. 그런데 사람이 판매자센터에서 손으로 해결하거나
    네이버가 "이미 처리됨"으로 답하면 우리 쪽 기록은 영원히 남아, 화면 위 빨간 띠가
    모든 탭·모든 사용자에게 고정된다. 그 띠를 사람이 닫는 자리가 여기다.

    **범위는 집 전체가 아니라 ``link_id`` 와 같은 작업으로 실패한 형제들이다**
    (NVCLAIM-ORDER-01 RC5 2차). 예전에는 집 전체 ``last_error`` 를 지웠다 — 실패 띠는
    집당 한 줄이고 그 줄은 **작업 하나**만 말하므로(취소·반품 실패는 다른 실패를 가리고
    맨 위로 온다), 사람은 발주확인 실패 한 줄을 확인하면서 **본 적도 없는 반품 실패**를
    함께 지우고 있었다. 반품 접수에 실패한 라인에는 ``return`` 축 기록이 아예 없어서
    (기록은 성공분만 받는다) 그 ``last_error`` 가 "이 본품은 환불되지 않았다"는 유일한
    DB 흔적이다 — 황민철 집(ERP 5026)이 그 모양이었다.

    지운 사유는 버리지 않고 ``last_error_cleared`` 로 **강등해서** 남긴다. 띠는 닫히되
    나중에 "무엇을 확인하고 닫았나"를 DB 가 답할 수 있어야 한다.

    **성공 표식(``place_confirmed_at``·``dispatched_at``)은 건드리지 않는다** — 지우면
    멱등이 깨져 네이버를 두 번 부르게 된다. 누가 언제 닫았는지는 상태에 남긴다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        link_id: 사람이 띠에서 확인한 그 줄의 링크 id(범위의 기준점).
        actor_user_id: 닫은 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"cleared": 지운 수, "kept": 남긴 다른 작업의 실패 수, "action": 지운 작업,
        "link_ids": 실제로 지운 링크 id}``. 기준 링크의 실패가 이미 다른 탭에서 지워졌으면
        ``action`` 이 빈 문자열이고 아무것도 지우지 않는다 — 안 본 실패를 대신 지우느니
        띠를 한 번 더 띄운다.

    Raises:
        FulfillmentError: 링크를 찾을 수 없을 때.
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    anchor = next((row for row in links if int(row.id) == int(link_id)), None)
    target = failure_action(anchor) if anchor is not None else ""
    cleared: list[int] = []
    kept = 0
    for row in links:
        action = failure_action(row)
        if not action:
            continue
        if not target or action != target:
            kept += 1
            continue
        # 사유 원문을 **쓰기 전에** 집어 둔다 — 아래 patch 안에서 다시 읽으면 읽는 순서에
        # 기대는 코드가 된다.
        _demote_failure(row, action=action, stamp=stamp, reason="human-ack",
                        actor_user_id=actor_user_id)
        cleared.append(int(row.id))
    session.flush()
    logger.info("[NAVER] 실패 기록 지움 link=%s 작업=%s 건수=%d 남김=%d",
                link_id, target or "-", len(cleared), kept)
    return {"cleared": len(cleared), "kept": kept, "action": target, "link_ids": cleared}


def _naver_dispatched_at(link: ExternalOrderLink) -> str:
    """네이버 **원본이 말하는** 발송 시각 — 없으면 빈 문자열(2026-08-26 T5).

    멱등의 두 번째 신호다. 우리 표식(``dispatched_at``)은 **우리가 눌러서 나간 발송**만
    안다 — 판매자센터에서 사람이 직접 발송처리한 집은 우리 쪽에 아무 흔적이 없어서,
    지금까지 그 집에 두 번째 호출이 그대로 나갔다. 되돌릴 수 없는 호출이라
    "네이버가 400 으로 막아 주겠지"에 기대지 않는다(이 모듈 첫머리의 규율).

    Args:
        link: 판정할 링크(상품주문 1건).

    Returns:
        ``delivery.sendDate`` 원문(공백 제거). 원본에 배송 블록이 없거나 발송 전이면
        빈 문자열 — **없는 값을 지어내지 않는다**.
    """
    from foms.services.integrations.naver_commerce.mapping import extract_delivery

    return str(extract_delivery(link.raw_snapshot or {}).get("send_date") or "").strip()


def _naver_dispatched_text(value: str) -> str:
    """발송 시각 하나를 사람이 읽는 KST 문자열로 편다(못 읽으면 원문 그대로).

    이 문장은 실패 띠·폴링 응답을 타고 **사람 눈앞에 그대로** 간다. 시각이 없으면
    "이미 있습니다"만 남아 판매자센터에서 어느 건을 봐야 할지 모른다.

    Args:
        value: ``delivery.sendDate`` 원문(오프셋이 붙어 온다).

    Returns:
        ``YYYY-MM-DD HH:MM`` 문자열. 못 읽으면 **원문 그대로** — 못 읽었다고 지우면
        문장이 "발송 기록이 없다"고 거짓말한다.
    """
    from foms.services.datetime_kst import format_datetime_kst

    return format_datetime_kst(value, "%Y-%m-%d %H:%M") or value


def dispatch_order(session: Session, client: Any, *, link_id: int,
                   delivery_method: str = DIRECT_DELIVERY,
                   actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """한 집을 발송처리한다 (WORKER 실행).

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id.
        delivery_method: 배송방법 코드(기본 자사 직접 전달).
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"dispatched": [...], "skipped": [...], "claim_skipped": [...]}``.
        ``skipped`` 에는 우리 표식으로 이미 나간 건과 **네이버 원본이 이미 발송을 말하는
        건**(:func:`_naver_dispatched_at`)이 함께 들어간다 — 둘 다 네이버로 호출이 나가지
        않은 건이다. **모양은 종전 그대로 ``list[str]`` 이다**(이 모듈의 다른 함수·워커·
        기존 테스트가 그 모양을 읽는다). ``claim_skipped`` 는 2026-09-14 에 더한 키로,
        그중 **구매자 클레임 때문에** 뺀 상품주문 id 만 따로 담는다 — 화면이 "몇 건을 빼고
        보냈나"를 말하는 근거다.
        지금은 **테스트 전용 관측 키**다 — ``foms/`` 안에 읽는 곳이 아직 없다(화면은
        벌크 띠의 ``claim_excluded`` 로 같은 사실을 읽는다). 값의 뜻이 계약이므로
        소비처가 없다고 지우지 않는다.

    Raises:
        FulfillmentError: 링크가 없거나 (:data:`CLOSE_NOW_RELATIONS` 밖의 집인데 —
            신규·재결제) 발주확인 전이거나 네이버 호출이 실패했을 때. **보낼 것이
            네이버 기록 때문에 하나도 남지 않은 집**도 여기로 온다(아래 참조).
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    # 일부 선택 취소로 취소된 행은 대상이 아니다(결정 5) — 클레임 가드도 남은 행만 본다.
    partial = [row for row in links if is_partial_canceled(row)]
    # 구매자가 네이버에서 직접 낸 클레임이 걸린 행도 대상이 아니다(2026-09-14).
    # 2026-09-11 은 **우리가 취소한 행**에만 라인 스코프를 열어 뒀다 — 그 비대칭을 없앤다.
    # 판매자센터는 남은 상품주문 발송을 허용하는데 우리 화면에서만 집이 통째로 잠겼다(#5245).
    claimed = claim_blocked_rows(links)
    rest = [row for row in links if row not in partial and row not in claimed]
    # **보낼 수 있는 행이 하나도 없으면 클레임 행을 그대로 가드에 넘긴다.** 집 전부가
    # 클레임이면 오늘과 **같은 문구·같은 실패 표식**으로 거절된다(음성 대조군 불변).
    # 둘 다 비면(집 전부가 우리 부분 취소) 가드가 아무 일도 하지 않는다 — 옛 조용한
    # skip 을 유지한다. 집 전부를 넘기면 다음 수집이 그 행에 CANCEL_DONE 을 채우는 순간
    # 전 행에 실패 표식이 찍혀 워크벤치에 거짓 빨간 띠가 뜬다.
    _claim_guard(session, links, action="dispatch", stamp=stamp,
                 scope=rest or claimed)
    excluded = _cancel_guard(session, links, action="dispatch", stamp=stamp)
    # 관계 판정은 **집 단위**다(화면 배지와 같은 규칙). 붙이기가 집 전체를 함께 붙이지만
    # 백필 전 데이터는 형제 일부만 값이 있어, 한 건만 보면 화면과 서버가 갈린다.
    # **all** 이다: attach 이후 수집된 형제는 server_default 'NEW' 로 들어와 관계가 섞인다.
    # any 로 두면 그 NEW 형제까지 발주확인 없이 발송된다(2026-08-23 리뷰 F7).
    close_now = bool(links) and all(
        (row.relation or "").upper() in CLOSE_NOW_RELATIONS for row in links)
    # 신규·재결제 집은 발주확인이 먼저다 — 실제 출고 전 발송처리는 구매자에게 "배송 시작"
    # 으로 보이고 구매확정·정산 시계를 먼저 돌린다. 재결제는 원 주문의 물건이 **나중에 한 번
    # 나가므로** 여기 해당한다(D1 개정 2026-08-24). 추가결제만 물건이 따로 나가지 않아
    # 확인 뒤 바로 닫는다 — 네이버도 발송처리에서 발주확인을 함께 처리한다.
    # 부분 취소된 행은 발주확인이 영영 안 되므로 여기서도 뺀다 — 안 빼면 그 집은 발송을
    # 영원히 못 연다(결정 5).
    not_confirmed = [] if close_now else [
        row for row in links
        if row not in excluded
        and row not in claimed          # 클레임 행은 발주확인이 영영 안 된다(부분 취소 행과 같은 이유)
        and not (_state(row).get("place_confirmed_at")
                 or (row.place_order_status or "").upper() == "OK")]
    if not_confirmed:
        # 거절도 화면에 닿아야 한다 — web 은 enqueue 만 하고 이미 "요청했습니다"로 답했다.
        # 사유는 **막힌 건에만** 찍는다. 집 전체에 찍으면 이미 발주확인이 끝난 형제까지
        # 실패 목록에 집혀(_failure_rows) 멀쩡한 건이 빨갛게 뜬다.
        reason = "발주확인이 먼저입니다(발주확인 전 상품주문이 있습니다)."
        _mark_failures({str(row.external_id): row for row in not_confirmed},
                       {str(row.external_id): reason for row in not_confirmed},
                       action="dispatch", stamp=stamp)
        session.flush()
        raise FulfillmentError(reason)

    # 멱등 신호 두 벌(2026-08-26 T5). ①은 우리가 눌러서 나간 발송, ②는 판매자센터에서
    # 사람이 직접 보낸 발송이다. ②는 우리 쪽에 흔적이 없어 지금까지 그대로 두 번째 호출이
    # 나갔다 — 구매자에게 '배송 시작'이 다시 뜨고 되돌릴 수 없다.
    ours_done = [row for row in links if _state(row).get("dispatched_at")]
    naver_done = [row for row in links
                  if row not in ours_done and _naver_dispatched_at(row)]
    # 보낼 대상은 **술어 한 벌**로 고른다(:func:`is_dispatch_pending`) — 화면 모달이
    # 재진술하는 건수가 같은 함수에서 나온다. 위 두 목록은 사유 문장을 만들기 위해
    # (우리 표식 / 네이버 기록) 갈라 둔 것이고, 대상 선별은 여기 한 줄이 전부다.
    #
    # 그 목록을 **본품 먼저**로 세운다(:func:`dispatch_call_order`, #1321) — 아래
    # ``payload`` 가 이 순서 그대로 나간다. 대상을 고르는 축(술어)과 보내는 순서 축은
    # 서로 독립이라, 두 수정이 같은 줄에서 만나도 합쳐지는 것이 정상이다.
    todo = dispatch_call_order([row for row in links
                               if is_dispatch_pending(row)
                               and row not in excluded
                               and row not in claimed])
    if not todo:
        if naver_done:
            # **조용히 성공으로 돌려주지 않는다.** web 은 enqueue 만 하고 이미
            # "요청했습니다"로 답했다 — 아무 표식도 안 바뀌면 화면은 그대로고, 사람에게는
            # "눌렀는데 아무 일도 안 났다"로 보여 한 번 더 누른다(불가역 경로에서 재클릭은
            # 그 자체가 사고 경로다). 우리 표식으로 끝난 집은 화면이 이미 '발송처리 완료'
            # 라고 말하므로 조용해도 되지만, 이 집은 화면에 아무 말이 없다.
            # 사유는 **막힌 건에만** 찍는다(위 not_confirmed 와 같은 규율) — 집 전체에
            # 찍으면 우리가 정상 발송한 형제까지 실패 목록에서 빨갛게 뜬다.
            # 시각은 **그 상품주문 것**을 적는다. 대표 하나의 시각을 형제에게 돌려 쓰면
            # 화면이 그 건에 대해 없는 사실을 말하게 된다(발송은 건별로 찍힌다).
            reasons = {
                str(row.external_id):
                    ("네이버에 이미 발송 기록이 있습니다"
                     f"({_naver_dispatched_text(_naver_dispatched_at(row))}) — "
                     "발송처리를 보내지 않았습니다. 판매자센터에서 확인하세요.")
                for row in naver_done
            }
            reason = reasons[str(naver_done[0].external_id)]
            _mark_failures({str(row.external_id): row for row in naver_done},
                           reasons, action="dispatch", stamp=stamp)
            session.flush()
            logger.warning("[NAVER] 발송처리 생략 link=%s 네이버 기록=%d건",
                           link_id, len(naver_done))
            raise FulfillmentError(reason)
        return {"dispatched": [], "skipped": [row.external_id for row in links],
                "claim_skipped": [str(row.external_id) for row in claimed]}
    if naver_done:
        # 일부만 걸린 집은 남은 건을 그대로 보낸다 — 실패가 아니라 **뺀 것**이다.
        # 여기서 실패 사유를 찍으면 정상 처리된 집에 빨간 띠가 남는다.
        logger.info("[NAVER] 발송처리에서 네이버 기록분 제외 link=%s 제외=%d건 발송=%d건",
                    link_id, len(naver_done), len(todo))

    ids = [str(row.external_id) for row in todo]
    # 마지막 문(2026-09-14). 발송처리는 불가역이다 — 구매자에게 '배송 시작'으로 보이고
    # 정산 시계를 돌린다. `todo` 계산이 나중에 바뀌어도 클레임 행 id 가 네이버 payload 에
    # 실리지 않도록, 호출 **바로 앞**에서 한 겹 더 센다. 이 줄이 이 작업의 안전 전부다.
    claimed_ids = {str(row.external_id) for row in claimed}
    leaked = [pid for pid in ids if pid in claimed_ids]
    if leaked:
        raise FulfillmentError(
            f"클레임이 걸린 상품주문이 발송 대상에 섞였습니다({', '.join(leaked)}) — "
            "보내지 않았습니다.")
    by_id = {str(row.external_id): row for row in todo}
    payload = [{"productOrderId": pid,
                "deliveryMethod": delivery_method,
                "dispatchDate": _dispatch_timestamp(stamp)}
               for pid in ids]
    try:
        response = client.dispatch_product_orders(payload)
    except Exception as exc:  # noqa: BLE001
        _mark_failures(by_id, {pid: str(exc)[:500] for pid in ids},
                       action="dispatch", stamp=stamp)
        session.flush()
        logger.warning("[NAVER] 발송처리 실패 link=%s: %s", link_id, exc)
        raise FulfillmentError(f"발송처리에 실패했습니다: {exc}") from exc

    ok_ids, failures = _split_result(response, ids)
    _mark_failures(by_id, failures, action="dispatch", stamp=stamp)
    for pid in ok_ids:
        _write_state(by_id[pid], {"dispatched_at": stamp.isoformat(),
                                  "dispatched_by": actor_user_id,
                                  "delivery_method": delivery_method,
                                  "last_error": "", "last_error_at": "",
                                  "last_error_action": ""})
    session.flush()
    if failures:
        logger.warning("[NAVER] 발송처리 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail = "; ".join(f"{pid}: {reason}" for pid, reason in failures.items())
        raise FulfillmentError(f"발송처리 일부가 실패했습니다: {detail}")
    logger.info("[NAVER] 발송처리 완료 link=%s 건수=%d", link_id, len(ok_ids))
    return {"dispatched": ok_ids,
            "skipped": [row.external_id for row in links if row not in todo],
            # 화면이 "몇 건을 빼고 보냈나"를 말할 수 있게 클레임 제외분을 따로 싣는다.
            "claim_skipped": [str(row.external_id) for row in claimed]}


def record_task_failure(session: Session, *, link_id: int, action: str, reason: str,
                        now: Optional[datetime] = None) -> None:
    """워커가 서비스 **바깥에서** 죽었을 때 사유를 남긴다(클라이언트 생성 실패·인증 만료 등).

    web 은 enqueue 뒤 즉시 "요청했습니다"로 답한다. 서비스가 남기는 실패 사유가 유일한
    통지 경로인데, `FulfillmentError` 가 아닌 예외는 워커가 rollback 해서 아무 흔적이
    없었다 — 특히 취소는 재시도 버튼도 없다(2026-08-23 리뷰). 실패해도 조용하지 않게 한다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        link_id: 기준 링크 id.
        action: ``confirm`` / ``dispatch`` / ``cancel``.
        reason: 사람에게 그대로 보여줄 사유 문장.
        now: 시각 주입(테스트).
    """
    stamp = now or now_utc_naive()
    try:
        links = _links_of_group(session, link_id)
    except FulfillmentError:
        # 이 함수 자체가 **마지막 통지 경로**다. 여기서 조용히 돌아서면 워커가 죽은
        # 사실이 어디에도 안 남는다 — 화면은 "요청했습니다"로 멈춰 있고, 취소는
        # 재시도 버튼도 없다. 사유를 못 남기더라도 **못 남겼다는 것은 남긴다**.
        logger.warning("[NAVER] 실패 사유 기록 실패(집을 못 찾음) link=%s action=%s 사유=%s",
                       link_id, action, str(reason)[:200], exc_info=True)
        return
    _mark_failures({str(row.external_id): row for row in links},
                   {str(row.external_id): str(reason)[:500] for row in links},
                   action=action, stamp=stamp)


#: 취소 축에서 클레임이 걸린 상품주문을 뺄 때 남기는 사유(키 부재 경로).
CANCEL_BLOCKED_TEXT = ("이미 취소·반품·교환이 걸린 상품주문입니다 — 취소를 보내지 않았습니다. "
                       "판매자센터에서 상태를 확인하세요.")

#: 교환이 도는 집에 클레임 요청을 보내지 않을 때의 사유(축별).
_EXCHANGE_REFUSAL_TEXT = {
    "cancel": ("같은 주문에 진행 중인 교환이 있습니다 — 취소를 보내지 않았습니다. "
               "판매자센터에서 처리하세요."),
    "return": ("같은 주문에 진행 중인 교환이 있습니다 — 반품 접수를 보내지 "
               "않았습니다. 판매자센터에서 처리하세요."),
}


def _plan_rows(links: list[ExternalOrderLink], ids: list[str]) -> list[ExternalOrderLink]:
    """plan 의 id 목록을 링크 행으로 되돌린다(**id 목록 순서** 그대로 — 호출 순서다).

    Args:
        links: 집 전체 링크.
        ids: :func:`plan_claim_scope` 가 준 ``productOrderId`` 목록.

    Returns:
        해당 행 목록. 집에 없는 id 는 건너뛴다(unknown 은 그 전에 거절된다).
    """
    by_id = {str(row.external_id): row for row in links}
    return [by_id[pid] for pid in ids if pid in by_id]


def _refuse_rows(session: Session, rows: list[ExternalOrderLink], reason: str, *,
                 action: str, stamp: datetime, return_axis: bool = False) -> NoReturn:
    """``rows`` 에 사유를 찍고 flush 한 뒤 :class:`FulfillmentError` 를 올린다.

    **0건 전송 규율**(계약 C3)의 공통 출구다 — web 은 이미 "요청했습니다"로 답했으므로
    거절도 실패 띠로 화면에 닿아야 한다.

    Args:
        session: DB 세션.
        rows: 사유를 남길 행.
        reason: 사람이 읽는 사유(예외 문장과 같다).
        action: ``cancel`` / ``return`` (화면 재시도가 본다).
        stamp: 기록 시각.
        return_axis: 반품 축 기록(:func:`_mark_return_failures`)도 남길지.

    Raises:
        FulfillmentError: 항상.
    """
    by_id = {str(row.external_id): row for row in rows}
    failures = {pid: reason for pid in by_id}
    _mark_failures(by_id, failures, action=action, stamp=stamp)
    if return_axis:
        _mark_return_failures(by_id, failures, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def _claim_plan_or_refuse(links: list[ExternalOrderLink], *, action: str,
                          product_order_ids: Optional[list[str]]) -> dict[str, Any]:
    """대상 범위 계획을 세우고 **표식 없이** 거절할 것(빈 목록·집 밖 id)을 먼저 거절한다.

    Args:
        links: 집 전체 링크.
        action: ``cancel`` / ``return``.
        product_order_ids: 세 의미(None = 집 전체 / [] = 거절 / 목록 = 그 행만).

    Returns:
        :func:`plan_claim_scope` 결과.

    Raises:
        FulfillmentError: 정규화 뒤 빈 목록이거나 이 집에 없는 id 가 섞였을 때(네이버 0회).
    """
    if product_order_ids is not None and not _normalize_product_order_ids(product_order_ids):
        raise FulfillmentError("대상 상품주문을 고르세요.")
    plan = plan_claim_scope(links, action=action, product_order_ids=product_order_ids)
    if plan["unknown"]:
        raise FulfillmentError(plan["message"])
    return plan


def _refuse_dispatched_for_cancel(session: Session, links: list[ExternalOrderLink], *,
                                  stamp: datetime) -> None:
    """발송처리가 나간 집(키 부재 경로)은 취소가 아니라 반품 흐름이다 — 거절한다.

    **신호를 둘 본다.** 우리 표식(``dispatched_at``)만 보면 **판매자센터에서 사람이 직접
    발송한 집**을 놓친다 — 우리 쪽에 흔적이 없어서다. 그 집에 취소를 보내면 되돌릴 수 없는
    경로에서 400 을 받아 보며 배우는 꼴이 되고, 화면은 이미 다른 자리(정리 띠·관계 블록)에서
    같은 집을 "반품 건"이라고 부르고 있었다(:func:`_naver_dispatched_at` 사용처와 같은 규율).

    Args:
        session: DB 세션.
        links: 집 전체 링크.
        stamp: 기록 시각.

    Raises:
        FulfillmentError: 발송된 상품주문이 하나라도 있을 때(그 행에만 사유를 찍는다).
    """
    dispatched = [row for row in links
                  if _state(row).get("dispatched_at") or _naver_dispatched_at(row)]
    if dispatched:
        _refuse_rows(session, dispatched,
                     "이미 발송처리한 주문입니다 — 취소가 아니라 반품으로 처리해야 합니다"
                     "(판매자센터).", action="cancel", stamp=stamp)


def _cancel_scope(session: Session, links: list[ExternalOrderLink], *, plan: dict[str, Any],
                  partial: bool, stamp: datetime) -> tuple[list[ExternalOrderLink], dict[str, str]]:
    """취소를 **실제로 보낼 행**을 확정한다 — 집 단위 가드·교환·클레임 라인·범위 규격(FAQ 3880).

    두 경로의 차이는 **막힌 라인을 어떻게 다루는가**뿐이다: 목록 경로(``partial``)는 사용자가
    고른 것 중 하나라도 보낼 수 없으면 **0건 전송**으로 거절하고(C4 조용한 축소 금지), 키 부재
    경로는 오늘 반품과 같이 막힌 라인을 빼고 사유를 남겨 **실패로 세며** 나머지를 보낸다.

    Args:
        session: DB 세션.
        links: 집 전체 링크.
        plan: :func:`plan_claim_scope` 결과(``action="cancel"``).
        partial: ``product_order_ids`` 가 주어졌는가.
        stamp: 기록 시각.

    Returns:
        ``(보낼 행 — claim_call_order 순, 미리 실패로 센 라인 {id: 사유})``. 미리 센 라인의 사유는
        호출자가 나머지를 다 보낸 뒤에 적는다 — 먼저 적으면 네이버가 답하는 동안 이 집의 줄을 잡고 있게 된다.

    Raises:
        FulfillmentError: 발송된 집(키 부재)·교환 중·막힌 라인(목록 경로 또는 보낼 것이 없을 때)·
            추가구성상품 범위 미충족·클레임 가드.
    """
    todo = _plan_rows(links, plan["todo"])
    if partial:
        blocked = _plan_rows(links, [row["external_id"] for row in plan["blocked"]])
    else:
        _refuse_dispatched_for_cancel(session, links, stamp=stamp)
        blocked = [row for row in links
                   if not _state(row).get("canceled_at") and not cancel_sendable(row)]
    # 집 단위로 남기는 유일한 축: 진행 중인 교환(반품 :func:`request_return` 의 거울).
    if household_exchange_in_flight(links):
        _refuse_rows(session, todo + blocked, _EXCHANGE_REFUSAL_TEXT["cancel"],
                     action="cancel", stamp=stamp)
    if blocked and (partial or not todo):
        _refuse_rows(session, blocked, plan["message"] if partial else CANCEL_BLOCKED_TEXT,
                     action="cancel", stamp=stamp)
    if not todo:
        return [], {}
    blocked_failures = {str(row.external_id): CANCEL_BLOCKED_TEXT for row in blocked}
    # **범위 규격**을 취소 축에도 건다(결정 4, 2026-09-11). 걸리면 한 건도 안 보낸다 — 대상에 든
    # 추가구성상품은 취소에 성공한 뒤 본품만 거절당하고, 그 취소는 되돌릴 수 없다.
    gap = addon_return_gap(links, todo)
    if gap:
        gap_ids = ", ".join(str(row.external_id) for row in gap)
        _refuse_rows(session, todo,
                     f"함께 취소해야 하는 추가구성상품 {len(gap)}건이 대상에서 빠졌습니다({gap_ids}) "
                     "— 네이버는 본상품보다 그 추가구성상품을 먼저 처리하라고 요구합니다. "
                     "취소를 보내지 않았습니다. 판매자센터에서 처리하세요.",
                     action="cancel", stamp=stamp)
    # 마지막 문(방어 깊이) — 라인 스코프다. 집 단위로 부르면 형제의 CANCEL_DONE 이 남은
    # 상품주문의 취소까지 막는다(운영 #2354 가 그 모양이었다).
    _claim_guard(session, links, action="cancel", stamp=stamp, scope=todo)
    return todo, blocked_failures


def cancel_order(session: Session, client: Any, *, link_id: int, reason: str,
                 detail: Optional[str] = None, actor_user_id: Optional[int] = None,
                 now: Optional[datetime] = None,
                 product_order_ids: Optional[list[str]] = None) -> dict[str, Any]:
    """한 집(또는 고른 상품주문만)을 **판매자 직접취소** 한다 (WORKER 실행, 스펙 §3.4 ·
    NVCLAIM-PARTIAL-01).

    네이버 취소는 상품주문 1건씩이라(배치 없음) 대상을 돌며 부른다. 한 건이 실패해도 나머지는
    계속 부른다 — 반쪽만 취소된 채 사람이 사유를 못 보는 상태가 제일 나쁘다.

    **대상 범위의 세 의미**(``product_order_ids``, 계약 §0 — 어디에도 "빈 선택 = 전체" 는 없다):

    * ``None`` (키 부재) — 집 전체. 옛 화면과 같은 동작. 성공 표식 ``cancel_scope="household"``.
    * ``[]`` — 거절(:class:`FulfillmentError`, 네이버 0회, 표식 없음).
    * ``[id…]`` — 그 상품주문만. 본품을 골랐으면 남은 추가구성상품을 서버가 **자동 동반**한다
      (FAQ 3880, :func:`plan_claim_scope`). 성공 표식 ``cancel_scope="partial"`` — 그 행만
      발주확인·발송 대상에서 빠지고 집은 잠기지 않는다(결정 5).

    ``quantity``(``cancelQuantity``)는 **넘기지 않는다**(결정 7) — 상품주문 단위 전체 수량이다.

    **FOMS 주문은 건드리지 않는다.** 네이버 쪽만 취소한다. 주문 취소는 주문 화면의 일이고,
    두 곳에서 상태를 쓰면 SSOT 가 갈린다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id(집 판정의 기준).
        reason: 취소 사유 코드(:data:`CANCEL_REASONS` 안의 값).
        detail: 취소 상세 사유(선택, 500자).
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).
        product_order_ids: 취소할 상품주문 id 목록(위 세 의미).

    Returns:
        ``{"canceled": [...], "skipped": [...], "scope": "partial"|"household",
        "auto_added": [...]}``.

    Raises:
        FulfillmentError: 링크가 없거나, 사유 코드가 목록 밖이거나, 빈 목록·집 밖 id 이거나,
            이미 발송처리한 집(키 부재)이거나, 교환이 도는 집이거나, 클레임이 걸린 상품주문을
            골랐거나, 함께 취소해야 하는 추가구성상품이 빠졌거나(결정 4), 네이버 호출이
            실패했을 때.
    """
    stamp = now or now_utc_naive()
    code = str(reason or "").strip().upper()
    if code not in CANCEL_REASONS:
        # 네이버가 모르는 코드는 400 으로 돌아온다. 되돌릴 수 없는 경로라 호출 전에 막는다.
        raise FulfillmentError(f"취소 사유 코드가 올바르지 않습니다 ({reason}).")

    links = _links_of_group(session, link_id)
    partial = product_order_ids is not None
    scope_name = CANCEL_SCOPE_PARTIAL if partial else CANCEL_SCOPE_HOUSEHOLD
    plan = _claim_plan_or_refuse(links, action="cancel", product_order_ids=product_order_ids)
    # 클레임 **요청**이라 순서는 추가구성상품 먼저다(:func:`claim_call_order`, #1321) —
    # ``plan["todo"]`` 가 그 순서고, 아래 ``by_id`` 의 삽입 순서가 곧 호출 순서다.
    todo, blocked_failures = _cancel_scope(session, links, plan=plan, partial=partial,
                                           stamp=stamp)
    if not todo:
        return {"canceled": [], "skipped": [row.external_id for row in links],
                "scope": scope_name, "auto_added": plan["auto_added"]}

    ok_ids: list[str] = []
    failures: dict[str, str] = {}
    by_id = {str(row.external_id): row for row in todo}
    for pid, row in by_id.items():
        try:
            response = client.request_cancel_product_order(pid, reason=code, detail=detail)
        except Exception as exc:  # noqa: BLE001 - 사유 문장을 그대로 사람에게 보여준다
            logger.warning("[NAVER] 취소 실패 link=%s po=%s: %s", link_id, pid, exc)
            failures[pid] = str(exc)[:500]
            continue
        # 커머스API 는 HTTP 200 안에 건별 실패를 담는다 — 발주확인·발송처리와 같은 파서를 쓴다.
        # 우리 주문에 없는 번호의 거절로 멈추면 앞에서 취소된 제품의 기록까지 사라진다.
        succeeded, failed = _split_result(response, [pid], known=by_id)
        failures.update(failed)
        ok_ids.extend(succeeded)

    # 실패로 적기 **전에** 한 번 확인한다(2026-09-04). 고객이 우리보다 먼저 취소를 요청하면
    # 네이버는 판매자 취소를 "취소 불가능 주문상태"로 거절하는데, 그건 우리가 원한 방향으로
    # 이미 가 있다는 뜻이지 사람이 판매자센터로 달려갈 일이 아니다(운영 실측 2026-09-04:
    # 고객 요청이 우리 클릭보다 32.6초 빨랐다). 읽기 1회를 **실패가 있을 때만** 더 쓴다.
    # 미리 뺀 라인(``blocked_failures``)은 여기 넣지 않는다 — 호출이 안 나간 건이라 재분류
    # 대상이 아니고, ``by_id`` 에도 없다.
    superseded_notes = dict(failures)
    superseded = _buyer_claim_superseded(client, failures) if failures else {}
    for pid in ok_ids:
        _write_state(by_id[pid], {"canceled_at": stamp.isoformat(),
                                  "canceled_by": actor_user_id,
                                  "cancel_reason": code,
                                  "cancel_detail": (detail or "")[:500],
                                  "cancel_scope": scope_name,
                                  "last_error": "", "last_error_at": "",
                                  "last_error_action": ""})
    for pid, status in superseded.items():
        failures.pop(pid, None)
        # 취소 축에만 적는다 — `last_error` 에 적으면 빨간 실패 띠가 뜬다. 성공 도장
        # (`canceled_at`)도 찍지 않는다: 우리가 취소한 게 아니다(승인이 남아 있다).
        _write_cancel_axis_state(by_id[pid], {
            "superseded_at": stamp.isoformat(),
            "superseded_status": status,
            "superseded_note": str(superseded_notes.get(pid, ""))[:500],
            "superseded_our_reason": code,
        })
    _mark_failures(by_id, failures, action="cancel", stamp=stamp)
    # 미리 뺀 라인도 **실패로 센다**(C4).
    _mark_failures({str(row.external_id): row for row in links}, blocked_failures,
                   action="cancel", stamp=stamp)
    session.flush()
    failures.update(blocked_failures)
    if superseded:
        logger.info("[NAVER] 취소 호출이 고객 클레임에 밀렸다 link=%s 건수=%d (승인이 남았다)",
                    link_id, len(superseded))
    if failures:
        logger.warning("[NAVER] 취소 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail_text = "; ".join(f"{pid}: {why}" for pid, why in failures.items())
        raise FulfillmentError(f"취소 일부가 실패했습니다: {detail_text}")
    logger.info("[NAVER] 취소 완료 link=%s 건수=%d scope=%s", link_id, len(ok_ids), scope_name)
    return {"canceled": ok_ids,
            "skipped": [row.external_id for row in links if row not in todo],
            "scope": scope_name, "auto_added": plan["auto_added"]}


def _return_state(link: ExternalOrderLink) -> dict[str, Any]:
    """``triage_state['return']`` 을 준다(없으면 빈 dict) — T8-S1 자기표식.

    ``fulfillment`` 축과 **다른 키**를 쓴다. 발송처리 상태와 반품 접수 상태는 서로
    다른 축이고, 한 dict 에 섞으면 `clear_failure` 같은 기존 조작이 반품 표식을
    같이 지운다.

    Args:
        link: 읽을 링크.

    Returns:
        반품 축 상태 dict(사본이 아니라 읽기용 참조).
    """
    state = link.triage_state or {}
    value = state.get("return")
    return value if isinstance(value, dict) else {}


def _write_return_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """``triage_state['return']`` 에 patch 를 병합한다 (JSONB 수정 규약).

    Args:
        link: 쓸 링크.
        patch: 병합할 키/값.
    """
    state = marks_to_change(link)
    bucket = state.get("return")
    if not isinstance(bucket, dict):
        bucket = {}
    bucket.update(patch)
    state["return"] = bucket
    link.triage_state = state
    flag_modified(link, "triage_state")



def _mark_return_failures(rows: dict[str, ExternalOrderLink], failures: dict[str, str],
                          *, stamp: datetime) -> None:
    """반품 접수에 실패한 라인에 **반품 축 기록**을 남긴다 (NVCLAIM-ORDER-01 T3).

    :func:`_mark_failures` 와 **다른 축**이다. 그쪽은 ``fulfillment.last_error`` 로,
    실패 띠가 읽고 ``clear_failure`` 가 지우는 **닫을 수 있는 통지**다. 이쪽은 반품 축의
    **지워지지 않는 사실**이다 — 사람이 띠를 닫아도 "이 상품주문은 반품 접수가 실패한
    채다"가 DB 에 남는다.

    이 기록이 없던 것이 RC5 였다: 성공분만 ``return`` 축을 받아서, 실패한 라인은 축이
    비어 **"아직 안 보냄"과 구분되지 않았고**, ``확인함`` 한 번이면 유일한 흔적이던
    ``last_error`` 마저 사라졌다(황민철 집, ERP 5026). 그 때문에 임시로 걸어 둔
    ``확인함`` 잠금을 이 기록이 대체한다.

    ``requested_at`` 은 건드리지 않는다 — 실패는 접수가 아니고,
    :func:`is_return_pending` 은 그 키로 멱등을 판정한다. 실패한 라인은 다시 보낼
    대상으로 남아야 한다.

    Args:
        rows: ``productOrderId`` → 링크 행.
        failures: ``productOrderId`` → 실패 사유.
        stamp: 이번 작업 시각.

    Returns:
        None.
    """
    for pid, reason in failures.items():
        row = rows.get(pid)
        if row is None:
            continue
        _write_return_state(row, {"failed_at": stamp.isoformat(),
                                  "failed_reason": str(reason)[:500]})


def return_failure(link: ExternalOrderLink) -> dict[str, str]:
    """이 상품주문의 **반품 접수 실패 기록**(없으면 빈 값) — 화면과 서버의 공통 술어.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        ``{"failed_at", "failed_reason"}``. 접수에 성공했거나 한 번도 안 보냈으면
        두 값 모두 빈 문자열이다.
    """
    state = _return_state(link)
    return {"failed_at": str(state.get("failed_at") or ""),
            "failed_reason": str(state.get("failed_reason") or "")}


#: 네이버가 **클레임 창을 닫은** 상품주문 상태(``productOrderStatus``).
#:
#: 구매확정 뒤에는 반품·취소 API 가 아예 없다. 반품 요청 endpoint 문서가 진입 상태를
#: "발송완료·배송중·배송완료"로만 적고, 취소도 공식 답변(commerce-api Discussions #1618,
#: 커머스API 권현철)이 "'취소 요청API', '취소 요청 승인API'는 구매확정 이전의 주문에
#: 대해서만 정상 반영이 가능합니다. 구매확정 후 취소는 '구매자와 협의 후'
#: [판매관리 > 구매확정 내역]에서 취소 처리로 진행"이라고 못박는다.
PURCHASE_DECIDED_STATUS = "PURCHASE_DECIDED"

#: 구매확정 건에서 사람이 읽을 **다음 행동**. 버튼 안내·서버 거절 사유가 같은 문장을 쓴다 —
#: 두 벌로 적으면 화면과 실패 띠가 다른 곳을 가리킨다.
PURCHASE_DECIDED_BLOCK_TEXT = (
    "구매확정된 주문이라 네이버가 반품 접수를 받지 않습니다 — 판매자센터 "
    "[판매관리 > 구매확정 내역]에서 구매자와 협의 후 취소 처리해야 합니다."
)


def is_purchase_decided(link: ExternalOrderLink) -> bool:
    """이 상품주문이 **구매확정**인가 — 반품·취소 API 가 닫힌 상태.

    사본 컬럼(``product_order_status``)을 먼저 보고, 없으면 원본 스냅샷으로 떨어진다.
    사본이 아직 안 채워진 옛 행에서도 판정이 흔들리지 않게 두 자리를 같은 함수가 읽는다.

    왜 필요한가: 지금까지 화면은 이 상태를 보지 않아 **보낼 수 없는 건에 반품 접수 버튼이
    열려 있었다.** 눌러야만 네이버가 400 ``주문상태 확인 필요(반품 불가능 주문상태)`` 로
    거절했고, 그 실패가 워크벤치 실패 띠에 쌓였다(운영 2026090895141851 이가령 4건,
    2026-09-22).

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        구매확정이면 True.
    """
    mirror = str(getattr(link, "product_order_status", "") or "").strip().upper()
    if mirror:
        return mirror == PURCHASE_DECIDED_STATUS
    snapshot = link.raw_snapshot if isinstance(link.raw_snapshot, dict) else {}
    product = snapshot.get("productOrder")
    nested = product.get("productOrderStatus") if isinstance(product, dict) else None
    flat = snapshot.get("productOrderStatus")
    return str(nested or flat or "").strip().upper() == PURCHASE_DECIDED_STATUS


def is_return_pending(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **반품 접수를 보낼 것인가** — 화면 재진술과 서버 처리의 공통 술어.

    :func:`request_return` 이 실제로 보낼 대상(``todo``)을 고르는 조건 그대로다.
    :func:`is_place_pending` 과 같은 이유로 여기 한 벌만 둔다 — 화면이 집 전체 수로
    재진술하면 "3건 반품 접수합니다"라고 읽히는데 서버는 발송된 1건만 보낸다.
    **불가역 경로라 그 과대 진술이 그대로 사고다**(계약 §0-2, 2026-08-27 CEO 지적).

    두 조건이다:

    - **나간 물건이어야 한다.** 안 나간 것은 반품이 아니라 취소다. 우리 표식과 네이버
      원본(``delivery.sendDate``)을 함께 본다 — 판매자센터에서 손으로 발송한 건은
      우리 표식이 없다.
    - **아직 우리가 접수하지 않았어야 한다.** 멱등은 우리 표식으로만 판정한다.
      네이버 ``requestChannel`` 은 API 접수분과 판매자센터 수동분을 갈라 주지 않는다.

    Args:
        link: 수집 링크.

    Returns:
        반품 접수를 보낼 건이면 True.
    """
    if is_purchase_decided(link):
        # 구매확정은 네이버가 클레임 창을 닫은 상태다 — 보낼 수 있는 건이 아니다.
        # 여기서 빼야 화면 버튼·모달 건수·서버 ``todo`` 가 **한 술어로** 같이 닫힌다.
        return False
    dispatched = bool(_state(link).get("dispatched_at") or _naver_dispatched_at(link))
    return dispatched and not _return_state(link).get("requested_at")


def return_sendable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 반품 접수를 **실제로 보낼 수 있는가** (NVCLAIM-ORDER-01 T4).

    :func:`is_return_pending`("보낼 것인가")에 **서버 가드가 통과시킬 것인가**를 더한 술어다.
    화면이 이 술어로 버튼을 열면, 형제가 반품 완료라는 이유로 남은 본품 버튼까지 닫히던
    집 단위 잠금(RC3)이 풀린다 — 그러면서도 이미 클레임이 걸린 라인에는 버튼이 안 열린다.
    :func:`_claim_guard` 와 **같은 판정**(:func:`mapping.blocks_irreversible`)을 쓰는 것이
    핵심이다. 술어가 갈리면 화면이 연 버튼을 서버가 거절한다.

    **좁히되 조용히 좁히지 않는다.** :func:`request_return` 은 ``is_return_pending`` 으로
    대상을 고른 뒤 이 술어로 막힌 라인을 빼는데, 뺀 라인마다 사유를 남기고 그 라인을
    **실패로 세어** 마지막에 예외를 올린다. 두 규율을 같이 지켜야 하기 때문이다:

    * 막힌 형제 하나 때문에 **멀쩡한 라인까지 못 보내면** RC3(집 단위 all-or-nothing)이
      한 단계 아래에서 되살아난다 — 담당자는 같은 막다른 길에 다시 선다.
    * 그렇다고 **말없이** 빼면 막힌 집이 ``{"returned": []}`` 로 성공처럼 돌아오고,
      그건 T3 가 없애는 바로 그 결함이다.

    화면 재진술도 이 술어로 한다 — 서버가 보내는 수와 모달이 말하는 수가 갈리면
    불가역 경로의 과대 진술이 된다(계약 §0-2, 2026-08-27 CEO).

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        반품 접수를 보낼 대상이고 클레임 가드에도 안 걸리면 True.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        blocks_irreversible, extract_claim,
    )

    return (is_return_pending(link)
            and not blocks_irreversible(extract_claim(link.raw_snapshot or {})))


def cancel_sendable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 판매자 직접취소를 **실제로 보낼 수 있는가** (NVCLAIM-PARTIAL-01 T1).

    :func:`return_sendable` 의 거울이다. **화면(체크 가능)·모달 기본 건수(``cancel_sendable_count``)·
    서버 ``todo``(:func:`plan_claim_scope`)가 같은 술어를 쓴다** — 술어가 갈리면 화면이 연
    체크박스를 서버가 거절하고, 불가역 경로의 재진술이 처리와 어긋난다(계약 C1).

    세 조건이다: 우리가 아직 취소하지 않았고(멱등 표식 ``canceled_at``), 발송되지 않았고
    (우리 표식·네이버 ``delivery.sendDate`` 두 신호 — 나간 물건은 취소가 아니라 반품이다),
    네이버 클레임이 걸려 있지 않다(:func:`mapping.blocks_irreversible` — :func:`_claim_guard`
    와 같은 판정).

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        취소를 보낼 수 있으면 True.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        blocks_irreversible, extract_claim,
    )

    state = _state(link)
    if state.get("canceled_at"):
        return False
    if state.get("dispatched_at") or _naver_dispatched_at(link):
        return False
    return not blocks_irreversible(extract_claim(link.raw_snapshot or {}))


def is_partial_canceled(link: ExternalOrderLink) -> bool:
    """우리가 **일부 선택 취소**로 취소한 상품주문인가 (결정 5, 2026-09-11).

    이 행은 발주확인·발송처리 대상에서 **빠지되** 집을 잠그지 않는다(:func:`_cancel_guard`).
    화면의 클레임 가드·집 잠금 계산도 이 행을 제외한다.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        ``canceled_at`` 이 있고 ``cancel_scope == "partial"`` 이면 True.
    """
    state = _state(link)
    return bool(state.get("canceled_at")) and state.get("cancel_scope") == CANCEL_SCOPE_PARTIAL


def claim_blocked_rows(links: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """네이버 클레임이 걸려 **불가역 호출을 보내면 안 되는** 상품주문 (판정 SSOT).

    판정은 :func:`mapping.blocks_irreversible` 한 벌이다 — :func:`_claim_guard` 와 같은 술어.
    우리가 낸 부분 취소(:func:`is_partial_canceled`)는 **여기서 빼지 않는다**: 호출자가
    두 목록을 각각 제외하므로, 여기서 빼면 다음 수집에서 그 행에 ``CANCEL_DONE`` 이 붙었을 때
    어느 목록에도 안 들어가 발송 대상에 그대로 남는다.

    Args:
        links: 한 집의 링크들(또는 그 부분집합).

    Returns:
        클레임이 걸려 대상에서 빼야 할 행 목록(입력 순서 보존).
    """
    from foms.services.integrations.naver_commerce.mapping import (
        blocks_irreversible, extract_claim,
    )

    return [row for row in links
            if blocks_irreversible(extract_claim(row.raw_snapshot or {}))]


def cancel_locks_household_state(state: dict[str, Any]) -> bool:
    """이 fulfillment 상태가 **집 전체를 잠그는 취소 표식**인가.

    ``cancel_scope`` 가 ``partial`` 이 아닌 취소 — ``household`` 또는 **키가 없는 옛 표식**
    (2026-09-11 이전 취소는 전부 집 단위였다) — 은 오늘처럼 집 전체를 막는다. 모르는 표식을
    부분으로 읽어 발송을 열면 취소한 상품주문에 불가역 호출이 나간다.

    Args:
        state: :func:`_state` 결과(``triage_state['fulfillment']``).

    Returns:
        집을 잠가야 하면 True.
    """
    return bool(state.get("canceled_at")) and state.get("cancel_scope") != CANCEL_SCOPE_PARTIAL


def cancel_lock(links: list[ExternalOrderLink]) -> bool:
    """이 집이 취소 때문에 **통째로 잠겼는가** — 화면 ``canceled`` 배지의 술어.

    집 단위 취소 표식이 하나라도 있거나, 부분 취소만으로도 **전부** 취소돼 남은 행이 없으면
    잠긴 것이다. 부분 취소 행이 섞였을 뿐 남은 행이 있으면 잠기지 않는다(결정 5).

    Args:
        links: 한 집의 링크 전부.

    Returns:
        잠겼으면 True. 빈 목록은 False.
    """
    if any(cancel_locks_household_state(_state(row)) for row in links):
        return True
    return bool(links) and all(_state(row).get("canceled_at") for row in links)


def addon_return_covered(link: ExternalOrderLink,
                         scope_ids: frozenset[str]) -> bool:
    """이 **추가구성상품**이 본품 반품의 선행조건을 이미 채웠는가 (규격 감사 F2).

    판매자센터 FAQ 3880 은 본상품을 반품하려면 그 본상품의 추가구성 상품을 **모두
    접수하여** 처리하라고 적는다. 커머스API 도 같은 말을 오류로 돌려준다 —
    ``추가상품 반품진행 후, 본 상품 반품진행을 할 수 있습니다.`` (2026-09-01 사고 원문).

    "채웠다"로 인정하는 축은 셋이고, 각각 다른 사실이라 합칠 수 없다:

    * **이번에 함께 나간다** — 지금 만드는 대상 목록(``scope_ids``) 안에 있다.
    * **우리가 이미 보냈다** — 반품 축 ``requested_at`` 또는 취소 축 ``canceled_at``.
      네이버 스냅샷은 수집 시점 사실이라, 접수 직후 재수집 전에는 클레임 상태가 아직
      비어 있다. 우리 표식을 안 보면 그 창에서 멀쩡한 본품이 막힌다.
    * **네이버에 돈이 되돌아가는 클레임이 걸려 있다** — 취소·반품이 요청·처리중·완료
      중 하나. 교환은 대체품이 다시 나가므로 인정하지 않는다(추가구성상품이 살아 있다).
      거부(``rejected``)와 **모르는 상태**(빈 단계)도 인정하지 않는다 — 불가역 경로에서
      모르는 값은 충족으로 읽지 않는다.

    Args:
        link: 추가구성상품 링크 1건.
        scope_ids: 이번에 반품 접수를 보낼 ``productOrderId`` 집합.

    Returns:
        선행조건을 채웠으면 True.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        CLAIM_PHASE_DONE, CLAIM_PHASE_PROGRESS, CLAIM_PHASE_REQUESTED,
        MONEY_BACK_CLAIM_KINDS, claim_kind, extract_claim,
    )

    if str(link.external_id) in scope_ids:
        return True
    if _return_state(link).get("requested_at") or _state(link).get("canceled_at"):
        return True
    claim = extract_claim(link.raw_snapshot or {})
    if (claim.get("phase") or "") not in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS,
                                          CLAIM_PHASE_DONE):
        return False
    return claim_kind(claim) in MONEY_BACK_CLAIM_KINDS


def addon_return_gap(links: list[ExternalOrderLink],
                     scope: list[ExternalOrderLink]) -> list[ExternalOrderLink]:
    """본품을 반품하는데 **함께 가지 않는 추가구성상품**을 준다 (규격 감사 F2).

    :func:`claim_call_order` 는 순서만 세운다 — 대상에 든 것들 사이의 순서다. 규격은
    그 위에 **범위** 조건을 하나 더 건다: 본상품을 반품하려면 그 본상품의 추가구성
    상품이 전부 처리돼 있어야 한다(판매자센터 FAQ 3880). 그 검사가 없던 자리가
    감사 F2 다.

    **왜 미리 막는가.** 네이버가 어차피 거절할 텐데 왜 우리가 먼저 막느냐 — 거절이
    본품에만 오기 때문이다. 대상에 든 추가구성상품은 그사이 **접수에 성공**하고, 그건
    되돌릴 수 없다. 그 결과가 2026-09-01 사고의 모양 그대로다: 추가상품만 환불되고
    본품이 남는다. 그래서 이 검사에 걸리면 **한 건도 보내지 않는다** — 부분 전송이
    바로 그 사고다.

    **집 전체 all-or-nothing(RC3)의 부활이 아니다.** 축이 다르다. RC3 는 "형제가 이미
    끝났으니 남은 본품도 못 보낸다"였고 여기는 "함께 보내야 할 것이 빠졌다"다. 이미
    끝난 형제는 :func:`addon_return_covered` 가 충족으로 읽으므로, 사고 복구 경로
    (추가상품 3건 ``RETURN_DONE`` + 본품 하나 남음)는 그대로 열려 있다.

    **본품별로 나누지 않는다.** 어느 추가구성상품이 어느 본품의 것인지는
    :mod:`...attribution` 의 **추정**이라, 불가역 경로의 판정을 거기 묶지 않는다
    (:func:`claim_call_order` 의 같은 규율). 집 전체를 보는 것은 그 상위집합이다 —
    추정이 틀려도 규격 위반을 놓치지 않는다. 대신 **더 자주 막는다**: 반품과 무관한
    다른 본품의 추가구성상품이 미발송이어도 걸린다. 불가역 경로에서는 그쪽이 안전측이고,
    막힌 집은 판매자센터에서 처리한다.

    **취소 축도 검사한다**(결정 4, 2026-09-11, 안전측). FAQ 3880 은 반품 문서지만 인용
    문장이 "반품/취소 처리하셔야 합니다"로 취소를 함께 적고, 위반 시 거절은 본품에만 오며
    이미 나간 추가구성상품 취소는 되돌릴 수 없다. :func:`cancel_order` 와
    :func:`plan_claim_scope` 가 반품과 **같은 이 함수**를 부른다. 순서(:func:`claim_call_order`)는
    #1321 이 취소까지 함께 적으므로 이미 지켜진다.

    Args:
        links: 집 전체 링크.
        scope: 이번에 반품 접수를 보낼 링크 목록.

    Returns:
        선행조건을 못 채운 추가구성상품 목록(수집 순서). 대상에 본품이 없으면 빈 목록 —
        추가구성상품만 반품하는 것은 규격이 막지 않는다(사고가 그 반대 방향이었다).
    """
    if not any(not _is_addon_link(row) for row in scope):
        return []
    scope_ids = frozenset(str(row.external_id) for row in scope)
    return [row for row in links
            if _is_addon_link(row) and not addon_return_covered(row, scope_ids)]


#: :func:`plan_claim_scope` 가 아는 클레임 축과 사람 말.
_PLAN_ACTION_LABEL = {"cancel": "취소", "return": "반품"}


def _normalize_product_order_ids(values: Any) -> list[str]:
    """상품주문 id 목록을 정규화한다 — ``str(x).strip()``, 빈 값 제거, 순서 보존 중복 제거.

    Args:
        values: 호출자가 준 목록(문자열·정수가 섞여 올 수 있다). None 은 빈 목록으로 본다.

    Returns:
        정규화된 문자열 목록.
    """
    seen: set[str] = set()
    out: list[str] = []
    for value in values or ():
        pid = str(value if value is not None else "").strip()
        if not pid or pid in seen:
            continue
        seen.add(pid)
        out.append(pid)
    return out


def resolve_claim_scope(links: list[ExternalOrderLink],
                        product_order_ids: Optional[list[str]]
                        ) -> tuple[list[ExternalOrderLink], list[str]]:
    """호출자가 고른 상품주문 id 를 집의 행으로 푼다 (NVCLAIM-PARTIAL-01 §0).

    Args:
        links: 집 전체 링크(수집 순서).
        product_order_ids: ``None`` = 키 부재 = 집 전체. 목록이면 그 id 만(정규화는 여기서).

    Returns:
        ``(scope 행 목록 — links 순서, 이 집에 없는 id — 준 순서)``.
        None 이면 ``(list(links), [])``.
    """
    if product_order_ids is None:
        return list(links), []
    wanted = _normalize_product_order_ids(product_order_ids)
    known = {str(row.external_id) for row in links}
    unknown = [pid for pid in wanted if pid not in known]
    picked = set(wanted)
    return [row for row in links if str(row.external_id) in picked], unknown


def _claim_row_reason(link: ExternalOrderLink, action: str) -> tuple[str, str]:
    """상품주문 1건을 왜 보낼 수 없는지 — ``(reason, reason_code)``. 보낼 수 있으면 ``("", "")``.

    화면은 **reason_code 로만 분기**하고 reason 은 그대로 출력한다(계약 §1). 판정 순서는
    :func:`cancel_sendable` / :func:`return_sendable` 의 조건 순서와 같다.

    Args:
        link: 수집 링크.
        action: ``cancel`` / ``return``.

    Returns:
        ``(사람이 읽는 사유, 코드)``. 코드는 ``canceled_ours``·``dispatched``·``not_dispatched``·
        ``return_requested``·``claim``·``""`` 중 하나.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        blocks_irreversible, extract_claim,
    )

    state = _state(link)
    dispatched = bool(state.get("dispatched_at") or _naver_dispatched_at(link))
    if action == "cancel":
        if state.get("canceled_at"):
            return "우리가 이미 취소한 상품주문입니다.", "canceled_ours"
        if dispatched:
            return "이미 발송처리된 상품주문입니다 — 취소가 아니라 반품입니다.", "dispatched"
    else:
        if _return_state(link).get("requested_at"):
            return "우리가 이미 반품 접수한 상품주문입니다.", "return_requested"
        if not dispatched:
            return "아직 발송처리 전입니다 — 반품이 아니라 취소입니다.", "not_dispatched"
    claim = extract_claim(link.raw_snapshot or {})
    if blocks_irreversible(claim):
        return (f"취소·반품·교환이 걸린 상품주문입니다({claim.get('label') or '클레임'}) — "
                "판매자센터에서 처리하세요."), "claim"
    return "", ""


def _plan_selection(links: list[ExternalOrderLink], *, action: str,
                    product_order_ids: Optional[list[str]]
                    ) -> tuple[dict[str, list[ExternalOrderLink]], list[str]]:
    """계약 §1 규칙 ①~⑦ — 행 묶음을 만든다(:func:`plan_claim_scope` 의 계산부).

    Args:
        links: 집 전체 링크.
        action: ``cancel`` / ``return``.
        product_order_ids: 세 의미(None / [] / 목록).

    Returns:
        ``({"selected","already","blocked","selected_ok","auto","todo","gap"}, unknown_ids)``.
    """
    sendable = cancel_sendable if action == "cancel" else return_sendable
    if action == "cancel":
        done = lambda row: bool(_state(row).get("canceled_at"))  # noqa: E731
    else:
        done = lambda row: bool(_return_state(row).get("requested_at"))  # noqa: E731
    scope, unknown = resolve_claim_scope(links, product_order_ids)
    # ① 키 부재 = 보낼 수 있는 전부(오늘 동작), 목록 = 그 행(막힌 것도 포함해 아래서 가른다).
    selected = [row for row in scope if sendable(row)] if product_order_ids is None else scope
    # ② 이미 우리가 처리한 행은 조용히 제외(멱등, C5). ③ 나머지 중 술어 거짓 = 막힘.
    already = [row for row in selected if done(row)]
    blocked = [row for row in selected if row not in already and not sendable(row)]
    selected_ok = [row for row in selected if row not in already and row not in blocked]
    # ⑤ 본품이 들었으면 남은 추가구성상품을 자동 동반(FAQ 3880 — 이미 처리된 것은 빼고).
    auto: list[ExternalOrderLink] = []
    if any(not _is_addon_link(row) for row in selected_ok):
        ok_ids = frozenset(str(row.external_id) for row in selected_ok)
        auto = [row for row in links
                if _is_addon_link(row) and row not in selected_ok and sendable(row)
                and not addon_return_covered(row, ok_ids)]
    # ⑥ 호출 순서(추가구성상품 먼저). ⑦ 범위 규격 재검사 — 자동 동반이 못 채운 구멍.
    todo = claim_call_order(selected_ok + auto)
    gap = addon_return_gap(links, todo)
    return ({"selected": selected, "already": already, "blocked": blocked,
             "selected_ok": selected_ok, "auto": auto, "todo": todo, "gap": gap}, unknown)


def _plan_message(plan: dict[str, Any]) -> str:
    """plan 의 상태를 사람 문장 하나로(우선순위: unknown → blocked → gap → 빈 대상 → "")."""
    label = _PLAN_ACTION_LABEL[plan["action"]]
    if plan["unknown"]:
        return "이 주문에 없는 상품주문입니다: " + ", ".join(plan["unknown"])
    if plan["blocked"]:
        return ("보낼 수 없는 상품주문이 선택됐습니다: "
                + ", ".join(row["external_id"] for row in plan["blocked"]))
    if plan["gap"]:
        return (f"함께 {label}해야 하는 추가구성상품 {len(plan['gap'])}건이 대상에서 "
                f"빠졌습니다({', '.join(plan['gap'])}) — 네이버는 본상품보다 그 추가구성상품을 "
                "먼저 처리하라고 요구합니다.")
    if not plan["todo"]:
        return "대상 상품주문을 고르세요."
    return ""


def _plan_row(link: ExternalOrderLink, *, action: str, sendable: bool,
              groups: dict[str, list[ExternalOrderLink]]) -> dict[str, Any]:
    """plan ``rows`` 의 한 줄 — 화면이 체크박스 한 줄을 그리는 데 필요한 것 전부."""
    reason, code = _claim_row_reason(link, action)
    auto = link in groups["auto"]
    if auto and not reason:
        reason = "본품과 함께 자동 포함"
    return {"external_id": str(link.external_id),
            "link_id": int(link.id) if link.id is not None else 0,
            "is_addon": _is_addon_link(link),
            "product_class_known": product_class_known(link),
            "sendable": sendable,
            "selected": link in groups["selected"],
            "auto": auto,
            "already": link in groups["already"],
            "reason": reason, "reason_code": code}


def plan_claim_scope(links: list[ExternalOrderLink], *, action: str,
                     product_order_ids: Optional[list[str]]) -> dict[str, Any]:
    """취소·반품 요청의 **대상 범위 계획** — 순수 함수(session·client·네이버 없음), NVCLAIM-PARTIAL-01 T5.

    화면 미리보기(``claim-plan`` 라우트)와 서버 처리(:func:`cancel_order`·:func:`request_return`)
    가 **같은 함수**로 대상을 계산한다 — 모달이 재진술하는 목록이 곧 서버 ``todo`` 다(계약 C1).

    Args:
        links: 집 전체 링크(수집 순서).
        action: ``cancel`` / ``return`` (그 밖은 :class:`ValueError`).
        product_order_ids: ``None`` = 키 부재 = 보낼 수 있는 전부 / ``[]`` = 빈 선택(``ok`` 거짓,
            "대상 상품주문을 고르세요.") / ``[id…]`` = 그 행만(+ 자동 동반).

    Returns:
        ``action`` · ``selected``(사용자가 고른 id — None 이면 selected 전체 id) · ``todo``(호출
        순서) · ``auto_added`` · ``already`` · ``gap`` · ``blocked``([{external_id, reason,
        reason_code}]) · ``unknown`` · ``ok`` · ``message`` · ``rows``(집 전체, claim_call_order 순).
    """
    if action not in _PLAN_ACTION_LABEL:
        raise ValueError(f"알 수 없는 클레임 축입니다: {action}")
    sendable = cancel_sendable if action == "cancel" else return_sendable
    groups, unknown = _plan_selection(links, action=action, product_order_ids=product_order_ids)
    ids = lambda rows: [str(row.external_id) for row in rows]  # noqa: E731
    blocked = []
    for row in groups["blocked"]:
        reason, code = _claim_row_reason(row, action)
        blocked.append({"external_id": str(row.external_id), "reason": reason,
                        "reason_code": code})
    plan: dict[str, Any] = {
        "action": action,
        "selected": (_normalize_product_order_ids(product_order_ids)
                     if product_order_ids is not None else ids(groups["selected"])),
        "todo": ids(groups["todo"]),
        "auto_added": ids(groups["auto"]),
        "already": ids(groups["already"]),
        "gap": ids(groups["gap"]),
        "blocked": blocked,
        "unknown": list(unknown),
    }
    plan["ok"] = (not unknown and not blocked and not groups["gap"] and bool(groups["todo"]))
    plan["message"] = "" if plan["ok"] else _plan_message(plan)
    plan["rows"] = [_plan_row(row, action=action, sendable=sendable(row), groups=groups)
                    for row in claim_call_order(list(links))]
    return plan


#: 반품 **승인**을 걸 수 있는 클레임 상태. 이 밖이면 부르지 않는다.
#:
#: 접수 직후에는 네이버 쪽 상태가 아직 안 넘어와 있을 수 있다. 그때 승인을 부르면
#: 400 이 나는데, 불가역 경로에서 400 을 받아 보고 배우지 않는다 — 상태를 먼저 읽고 건다.
#: 수거중·수거완료가 함께 있는 이유: 실물이 없는 우리 반품은 접수 직후 네이버가
#: `collectCompletedDate` 를 `returnCompletedDate` 와 같은 시각으로 찍고 지나간다
#: (운영 25건 전수 관측). 그 순간을 통과하는 건을 상태만 보고 막으면 안 된다.
#: 그중 **문서가 규정한** 상태. 반품 승인 endpoint 와 상태 흐름도가 승인 출발점으로
#: 적는 값이다(거부 축 :data:`RETURN_REJECTABLE_STATUSES` 와 같은 출처).
RETURN_APPROVABLE_STATUSES_DOCUMENTED = ("RETURN_REQUEST", "RETURN_REQUESTED")

#: 그중 **관측으로만** 근거가 있는 상태(감사 F8). 실물이 없는 우리 반품은 접수 직후
#: 네이버가 ``collectCompletedDate`` 를 ``returnCompletedDate`` 와 같은 시각으로 찍고
#: 지나가서(운영 25건 전수 관측) 이 두 상태를 통과하는 건이 실재한다. **문서에는 없다.**
#:
#: 두 축을 가른 이유는 F6(취소 사유 게이트)에서 산 것과 같다: 관측값과 규정값을 한
#: 상수에 섞으면 **어느 값이 왜 거기 있는지**가 사라지고, 다음 사람이 관측값을 규정처럼
#: 넓힌다. 여는 쪽 확장이라 위험 방향이 나쁘다. 지금은 **좁히지 않는다** — 좁히면 그
#: 순간을 지나는 실사용 건의 승인이 막힌다. 대신 관측 축으로 승인할 때마다 로그를 남겨
#: 실측을 쌓는다(:func:`_approve_returns`).
RETURN_APPROVABLE_STATUSES_OBSERVED = ("COLLECTING", "COLLECT_DONE")

RETURN_APPROVABLE_STATUSES = (RETURN_APPROVABLE_STATUSES_DOCUMENTED
                              + RETURN_APPROVABLE_STATUSES_OBSERVED)


def _approve_returns(client: Any, by_id: dict[str, ExternalOrderLink],
                     pids: list[str], *, stamp: datetime,
                     actor_user_id: Optional[int], link_id: int) -> list[str]:
    """접수 성공분을 **승인**한다 — 환불 확정 (T8-S2).

    건마다 **상세를 다시 읽고** 두 가지를 본 뒤에만 부른다:

    * **보류(`holdbackStatus`)가 걸려 있으면 승인하지 않는다.** 네이버는 보류가 걸린 건의
      승인을 막고, 우리는 **보류를 풀지 않는다** — 반품안심케어 건은 보류해제 자체가
      금지이고(공식), 해제가 반품비를 0원으로 초기화하는 갈래도 있다. 사람이
      판매자센터에서 판단할 일이다. (운영 25건 전수에 보류는 0건이고 사용자도 "한 번도
      걸린 적 없다"고 했다 — 그래서 **주 경로가 아니라 가드**다.)
    * 클레임 상태가 :data:`RETURN_APPROVABLE_STATUSES` 안이어야 한다.

    **여기서 기다리지 않는다.** 상태가 아직 안 넘어왔으면 그대로 두고 사유를 남긴다.
    sleep 루프를 돌면 워커를 점유하고, 실패를 "성공한 것처럼" 늦춘다. 접수는 이미 됐으니
    사람이 나중에 승인만 다시 누르면 된다 — 화면이 `승인 남음` 과 사유를 말한다.

    Args:
        client: 네이버 클라이언트.
        by_id: ``productOrderId`` → 링크 행.
        pids: 접수에 성공한 상품주문번호 목록.
        stamp: 이번 작업 시각.
        actor_user_id: 누른 사람.
        link_id: 기준 링크 id(로그용).

    Returns:
        승인에 성공한 ``productOrderId`` 목록.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        extract_claim,
        extract_claim_holdback,
        extract_external_id,
    )

    try:
        details = client.get_product_orders(pids)
    except Exception as exc:  # noqa: BLE001 - 못 읽으면 승인하지 않는다(사유는 남긴다)
        logger.error("[NAVER] 승인 전 재조회 실패 link=%s: %s", link_id, exc, exc_info=True)
        for pid in pids:
            _write_return_state(by_id[pid],
                                {"approve_skipped_reason": f"상태를 다시 읽지 못했습니다: {exc}"[:500]})
        return []

    by_pid = {extract_external_id(d): d for d in (details or []) if isinstance(d, dict)}
    approved: list[str] = []
    done = {"approved_at": stamp.isoformat(), "approved_by": actor_user_id, "approve_skipped_reason": ""}
    marks: list[tuple[ExternalOrderLink, dict[str, Any]]] = []  # 다 묻고 나서 적는다
    # 승인도 **클레임 승인**이라 추가구성상품 먼저다(:func:`claim_call_order`, #1321).
    # 정렬을 이 함수 **안**에서 하는 이유: 부르는 곳이 둘이라(``request_return(approve=True)``
    # 와 :func:`approve_return`) 한 자리에서 못 박아야 둘 다 고쳐진다. 안정정렬이라 이미
    # 정렬된 목록을 다시 정렬해도 결과가 같다(멱등).
    pids = [str(row.external_id) for row in claim_call_order([by_id[pid] for pid in pids])]
    for pid in pids:
        row = by_id[pid]
        detail = by_pid.get(pid)
        if detail is None:
            marks.append((row, {"approve_skipped_reason": "승인 전 상태를 읽지 못했습니다."}))
            continue
        holdback = extract_claim_holdback(detail)
        if holdback.get("holdback_status"):
            marks.append((row, {
                "approve_skipped_reason": (
                    f"네이버가 보류를 걸어 둔 건입니다({holdback['holdback_status']}) — "
                    "판매자센터에서 처리하세요. 보류 해제는 FOMS 가 하지 않습니다."),
                "holdback_status": holdback["holdback_status"],
                "holdback_block": holdback.get("holdback_block"),
            }))
            logger.warning("[NAVER] 보류 걸린 건이라 승인 안 함 link=%s pid=%s status=%s",
                           link_id, pid, holdback["holdback_status"])
            continue
        status = str(extract_claim(detail).get("status") or "")
        if status not in RETURN_APPROVABLE_STATUSES:
            marks.append((row, {
                "approve_skipped_reason": (
                    f"승인할 수 있는 상태가 아닙니다(지금 {status or '알 수 없음'}) — "
                    "잠시 뒤 다시 승인하세요.")}))
            continue
        if status in RETURN_APPROVABLE_STATUSES_OBSERVED:
            # 문서가 규정하지 않은 상태에서 부르고 있다(감사 F8). 막지 않는다 — 막으면
            # 접수 직후 수거완료로 지나가는 실사용 건이 승인되지 않는다. 대신 **실측을
            # 쌓는다**: 이 로그가 쌓이면 다음 사람이 문서 없이도 근거를 갖는다.
            logger.info("[NAVER] 관측 근거 상태에서 반품 승인 link=%s pid=%s status=%s",
                        link_id, pid, status)
        try:
            response = client.approve_return_product_order(pid)
        except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
            marks.append((row, {"approve_skipped_reason": f"승인 실패: {exc}"[:500]}))
            logger.error("[NAVER] 반품 승인 실패 link=%s pid=%s: %s", link_id, pid, exc,
                         exc_info=True)
            continue
        # 우리 주문에 없는 번호의 거절로 멈추면 앞에서 환불된 제품의 승인 기록까지 사라진다.
        ok, fails = _split_result(response, [pid], known=by_id)
        approved.extend(ok)
        marks.extend((row, done) for _ in ok)
        marks.extend((by_id[failed_pid], {"approve_skipped_reason": f"승인 실패: {why}"[:500]})
                     for failed_pid, why in fails.items())
    for row, patch in marks:
        _write_return_state(row, patch)
    return approved


def _return_household_scope(session: Session, links: list[ExternalOrderLink], *,
                            stamp: datetime
                            ) -> tuple[list[ExternalOrderLink], dict[str, str]]:
    """반품 접수의 **키 부재 경로**(집 전체) 대상 확정 — 2026-09-11 이전 코드를 그대로 옮겼다.

    Args:
        session: DB 세션.
        links: 집 전체 링크.
        stamp: 기록 시각.

    Returns:
        ``(보낼 행 — claim_call_order 순, 미리 실패로 센 라인 {id: 사유})``. 보낼 것이 없으면
        ``([], {})``. 미리 센 라인의 사유는 호출자가 나머지를 다 보낸 뒤에 적는다 — 먼저 적으면 네이버가
        답하는 동안 이 집의 줄을 잡고 있게 된다.

    Raises:
        FulfillmentError: 교환이 도는 집이거나, 막힌 라인만 남았을 때.
    """
    # 멱등 + **행 단위** 발송 판정 (2026-08-27 CEO). 위 가드는 "집에 발송분이 하나라도
    # 있는가"만 본다 — 분할발송이라 집 안에서 나간 것과 안 나간 것이 섞이는데, 거기서
    # 집 단위로만 통과시키면 **안 나간 상품주문에도 반품 요청이 나간다**(불가역).
    # 그래서 실제로 보낼 목록은 **그 행이 나갔는지**로 다시 거른다 —
    # 술어는 :func:`is_return_pending` 한 벌이고 화면도 같은 것을 센다.
    #
    # 멱등은 우리 표식으로만 판정한다 — 네이버 `requestChannel` 은 API 접수분과
    # 판매자센터 수동분을 갈라 주지 않는다(문서가 보증하지 않는 값에 불가역 경로를 걸지 않는다).
    #
    # 순서는 **추가구성상품 먼저**다(:func:`claim_call_order`, #1321). 아래 ``by_id`` 의
    # 삽입 순서가 곧 호출 순서라, 정렬은 ``by_id`` 를 만들기 **전에** 해야 한다.
    todo = claim_call_order([row for row in links if is_return_pending(row)])
    if not todo:
        return [], {}

    # 집 단위로 **남겨 두는** 유일한 축: 진행 중인 교환. 교환은 본품·추가구성상품이 한
    # 덩어리로 재배송되는 흐름이라, 형제 한 건이 교환 중이면 이 집에 반품을 거는 것 자체가
    # 어긋난다(R-4, 2026-08-28 의 약속을 라인 스코프로 좁히면서도 지키는 자리).
    if household_exchange_in_flight(links):
        _refuse_rows(session, todo, _EXCHANGE_REFUSAL_TEXT["return"], action="return",
                     stamp=stamp)

    # 이미 클레임이 걸린 **그 라인**은 대상에서 뺀다 — 집 전체가 아니라 라인 단위다.
    # 반품이 끝난 형제가 남은 본품을 영영 잠그던 자리가 RC3 인데, 그 잠금을 한 단계
    # 아래에서 되살리지 않으려면 여기서도 라인으로 갈라야 한다: 형제 한 건에 고객
    # 클레임이 걸렸다는 이유로 **멀쩡한 라인까지 못 보내면** 담당자는 같은 막다른 길에
    # 다시 선다(화면은 :func:`return_sendable` 로 버튼을 열어 두므로 모순까지 난다).
    #
    # **조용히 빼는 것이 아니다.** 뺀 라인마다 사유를 돌려주고, :func:`request_return` 이
    # 그것까지 세어 예외를 올린다 — 실패 띠가 어느 상품주문이 왜 빠졌는지 말한다.
    # 조용한 축소는 빈 ``todo`` 를 ``{"returned": []}`` 성공으로 만들고, 그것이 이번
    # 사고의 결함 그 자체다.
    blocked = [row for row in todo if not return_sendable(row)]
    todo = [row for row in todo if return_sendable(row)]
    blocked_reason = ("이미 취소·반품·교환이 걸린 상품주문입니다 — 반품 접수를 보내지 "
                      "않았습니다. 판매자센터에서 상태를 확인하세요.")
    if not todo:
        _refuse_rows(session, blocked, blocked_reason, action="return", stamp=stamp, return_axis=True)
    return todo, {str(row.external_id): blocked_reason for row in blocked}


def _mark_blocked_returns(links: list[ExternalOrderLink], reasons: dict[str, str], *,
                          stamp: datetime) -> None:
    """대상에서 뺀 라인의 사유를 실패 띠와 반품 축에 함께 적는다. 더 보낼 것이 없을 때 부른다."""
    rows = {str(row.external_id): row for row in links}
    _mark_failures(rows, reasons, action="return", stamp=stamp)
    _mark_return_failures(rows, reasons, stamp=stamp)


def _return_scope(session: Session, links: list[ExternalOrderLink], *, plan: dict[str, Any],
                  stamp: datetime) -> list[ExternalOrderLink]:
    """반품 접수의 **목록 경로**(사용자가 고른 상품주문만) 대상 확정 — NVCLAIM-PARTIAL-01.

    고른 것 중 보낼 수 없는 라인이 하나라도 있으면 **0건 전송**으로 거절한다(C4 조용한 축소
    금지) — 키 부재 경로처럼 빼고 나머지를 보내지 않는다. 사용자가 그 라인을 직접 골랐기
    때문이다(화면은 :func:`return_sendable` 거짓인 행을 체크 못 하게 그리므로 우회 요청이다).

    Args:
        session: DB 세션.
        links: 집 전체 링크.
        plan: :func:`plan_claim_scope` 결과(``action="return"``).
        stamp: 기록 시각.

    Returns:
        보낼 행(claim_call_order 순). 비어 있을 수 있다(고른 것이 전부 이미 접수됨 = 멱등).

    Raises:
        FulfillmentError: 교환이 도는 집이거나 막힌 라인이 선택됐을 때.
    """
    todo = _plan_rows(links, plan["todo"])
    blocked = _plan_rows(links, [row["external_id"] for row in plan["blocked"]])
    if household_exchange_in_flight(links):
        _refuse_rows(session, todo + blocked, _EXCHANGE_REFUSAL_TEXT["return"],
                     action="return", stamp=stamp, return_axis=True)
    if blocked:
        _refuse_rows(session, blocked, plan["message"], action="return", stamp=stamp,
                     return_axis=True)
    return todo


def request_return(session: Session, client: Any, *, link_id: int, reason: str,
                   detail: Optional[str] = None, actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None,
                   approve: bool = False,
                   product_order_ids: Optional[list[str]] = None) -> dict[str, Any]:
    """한 집(또는 고른 상품주문만)의 **반품을 판매자가 접수**한다 (WORKER 실행, T8-S1).
    ``approve=True`` 면 접수 성공분을 **이어서 승인**한다 (T8-S2).

    **대상 범위의 세 의미**(``product_order_ids``, NVCLAIM-PARTIAL-01 계약 §0): ``None`` (키
    부재) = 집 전체(오늘 동작) / ``[]`` = 거절(네이버 0회) / ``[id…]`` = 그 행만 + 본품을 골랐으면
    남은 추가구성상품 자동 동반(:func:`plan_claim_scope`). 목록 경로에서 고른 것 중 보낼 수 없는
    라인이 있으면 **0건 전송**으로 거절한다(C4). ``quantity`` 는 넘기지 않는다(결정 7).

    취소와 같은 모양이다 — 네이버 반품 접수는 상품주문 1건씩이라 집을 돌며 부르고,
    한 건이 실패해도 나머지는 계속 부른다. 반쪽만 접수된 채 사람이 사유를 못 보는
    상태가 제일 나쁘다.

    **되돌릴 수 없다.** 접수하면 구매자에게 반품 진행이 보이고, 커머스API 로는 수거
    정보를 다시 바꿀 수 없다. ``approve=True`` 면 **환불까지 확정된다** — 그쪽은 되돌리는
    엔드포인트조차 없다.

    승인을 여기 붙인 이유(2026-08-31): 접수만 하고 승인은 판매자센터로 가야 하면 사람이
    두 군데를 왕복한다. 운영 실측이 그걸 보여줬다 — 접수 기능 실호출 **0회**인데 같은
    기간 사람은 판매자센터에서 **9건을 접수+승인 한 번에** 처리했다(22~60초).

    **FOMS 주문은 건드리지 않는다.** 네이버 쪽만 접수한다 — 취소와 같은 규율이다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id(같은 집 전체가 함께 처리된다).
        reason: 반품 사유 코드(:data:`RETURN_REASONS` 안의 값).
        detail: 반품 상세 사유(선택, 500자).
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).
        approve: 접수 성공분을 이어서 승인할지.
        product_order_ids: 반품 접수할 상품주문 id 목록(위 세 의미).

    Returns:
        ``{"returned": [...], "approved": [...], "skipped": [...], "scope": "partial"|"household",
        "auto_added": [...]}``.

    Raises:
        FulfillmentError: 링크가 없거나, 사유 코드가 목록 밖이거나, 빈 목록·집 밖 id 이거나,
            **아직 발송처리가 안 된 집**이거나, 클레임이 이미 도는 집이거나, **함께 반품해야 하는
            추가구성상품이 대상에서 빠졌거나**(:func:`addon_return_gap`), 네이버 호출이
            실패했을 때.
    """
    stamp = now or now_utc_naive()
    code = str(reason or "").strip().upper()
    if code not in RETURN_REASONS:
        # 목록 밖 코드는 400 이다. 불가역 경로라 호출 전에 막는다(취소와 같은 규율).
        raise FulfillmentError(f"반품 사유 코드가 올바르지 않습니다 ({reason}).")

    links = _links_of_group(session, link_id)
    partial = product_order_ids is not None
    scope_name = CANCEL_SCOPE_PARTIAL if partial else CANCEL_SCOPE_HOUSEHOLD
    plan = _claim_plan_or_refuse(links, action="return", product_order_ids=product_order_ids)
    # **클레임 가드는 아래 ``todo`` 를 고른 뒤에 부른다**(2026-09-02, NVCLAIM-ORDER-01 T4).
    # 라인 스코프로 좁히려면 대상이 먼저 정해져 있어야 해서다. 그 대가로 **사용자가 처음
    # 보는 에러가 바뀐다** — 바로 아래 "발송 전이면 취소다" 가드가 먼저 걸린다. 그게 더
    # 정확하다: 발송조차 안 된 집은 클레임 유무와 무관하게 반품 대상이 아니다.

    # **발송 전이면 반품이 아니라 취소다** — `cancel_order` 의 거울상 가드.
    # 안 나간 물건을 반품으로 접수하면 구매자에게 없는 배송이 되돌아오는 것으로 보인다.
    dispatched = [row for row in links
                  if _state(row).get("dispatched_at") or _naver_dispatched_at(row)]
    if not dispatched:
        reason_text = ("아직 발송처리가 안 된 주문입니다 — 반품이 아니라 "
                       "취소로 처리해야 합니다.")
        _mark_failures({str(row.external_id): row for row in links},
                       {str(row.external_id): reason_text for row in links},
                       action="return", stamp=stamp)
        session.flush()
        raise FulfillmentError(reason_text)

    # **구매확정 뒤에는 반품 API 가 없다** — 위 발송 가드의 짝이다. 보낼 수 있는 행이
    # 하나도 없고 막은 이유가 구매확정이면, 조용히 빈 결과를 돌려주지 않고 사람 말로
    # 거절한다. 조용히 끝내면 화면은 "요청했습니다"로 답하고 아무 일도 일어나지 않는다.
    if not any(is_return_pending(row) for row in links) and any(
            is_purchase_decided(row) for row in links):
        decided = [row for row in links if is_purchase_decided(row)]
        _mark_failures({str(row.external_id): row for row in decided},
                       {str(row.external_id): PURCHASE_DECIDED_BLOCK_TEXT
                        for row in decided},
                       action="return", stamp=stamp)
        session.flush()
        raise FulfillmentError(PURCHASE_DECIDED_BLOCK_TEXT)

    # 대상 확정은 경로별 헬퍼가 한다 — 키 부재는 오늘 코드 그대로(:func:`_return_household_scope`),
    # 목록은 plan 의 todo(:func:`_return_scope`). 둘 다 순서는 **추가구성상품 먼저**다
    # (:func:`claim_call_order`, #1321) — 아래 ``by_id`` 의 삽입 순서가 곧 호출 순서다.
    blocked_failures: dict[str, str] = {}
    if partial:
        todo = _return_scope(session, links, plan=plan, stamp=stamp)
    else:
        todo, blocked_failures = _return_household_scope(session, links, stamp=stamp)
    if not todo:
        return {"returned": [], "skipped": [row.external_id for row in links],
                "scope": scope_name, "auto_added": plan["auto_added"]}

    # **범위 규격**(판매자센터 FAQ 3880, 감사 F2): 본품을 반품하려면 그 집의 추가구성
    # 상품이 전부 처리돼 있어야 한다. 순서 규격(#1321)과 다른 축이고, 순서를 지켜도
    # 범위가 빠지면 사고가 그대로 재현된다 — 대상에 든 추가상품은 **접수에 성공한 뒤**
    # 본품만 거절당하기 때문이다(불가역). 그래서 걸리면 한 건도 안 보낸다.
    gap = addon_return_gap(links, todo)
    if gap:
        gap_ids = ", ".join(str(row.external_id) for row in gap)
        reason_text = ("함께 반품해야 하는 추가구성상품 "
                       f"{len(gap)}건이 대상에서 빠졌습니다({gap_ids}) — 네이버는 본상품보다 "
                       "그 추가구성상품을 먼저 처리하라고 요구합니다. 반품 접수를 보내지 "
                       "않았습니다. 판매자센터에서 처리하세요.")
        _mark_blocked_returns(links, blocked_failures, stamp=stamp)
        _refuse_rows(session, todo, reason_text, action="return", stamp=stamp, return_axis=True)

    # 마지막 문은 그대로 둔다(방어 깊이). 위에서 이미 걸러 통과가 정상이지만, 판정이
    # 한 벌이라 갈릴 일이 없고 비용도 없다.
    _claim_guard(session, links, action="return", stamp=stamp, scope=todo)

    ok_ids: list[str] = []
    # 승인 실패는 접수 실패와 **다른 축**이다 — 그 라인은 접수가 됐으므로 반품 축의
    # `failed_at` 을 찍으면 안 되고(다시 보낼 대상이 아니다), 사람에게 할 말도 다르다.
    approve_failures: dict[str, str] = {}
    # 위에서 대상에서 뺀 라인도 **실패로 센다** — 아래 ``if failures:`` 가 그것까지 보고
    # 예외를 올려야 담당자가 "그 상품주문은 왜 안 나갔나"를 실패 띠에서 읽는다.
    failures: dict[str, str] = dict(blocked_failures)
    by_id = {str(row.external_id): row for row in todo}
    for pid, row in by_id.items():
        try:
            response = client.request_return_product_order(
                pid, reason=code, collect_method=RETURN_COLLECT_METHOD, detail=detail)
        except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
            failures[pid] = str(exc)[:500]
            logger.error("[NAVER] 반품 접수 실패 link=%s pid=%s: %s", link_id, pid, exc,
                         exc_info=True)
            continue
        ok, fails = _split_result(response, [pid])
        ok_ids.extend(ok)
        failures.update(fails)

    approved: list[str] = []
    if approve and ok_ids:
        # **접수에 성공한 건만** 승인한다. 실패한 건은 네이버에 반품 요청 자체가 없다.
        approved = _approve_returns(client, by_id, ok_ids, stamp=stamp,
                                    actor_user_id=actor_user_id, link_id=link_id)
    for pid in ok_ids:
        _write_return_state(by_id[pid], {
            "requested_at": stamp.isoformat(),
            "requested_by": actor_user_id,
            "reason": code,
            "collect_method": RETURN_COLLECT_METHOD,
            # 성공하면 옛 실패 기록을 지운다 — 남겨 두면 접수된 건이 화면에서 영원히
            # "접수 실패"로 읽힌다.
            "failed_at": "", "failed_reason": "",
        })
    _mark_blocked_returns(links, blocked_failures, stamp=stamp)
    _mark_return_failures(by_id, failures, stamp=stamp)
    if failures:
        _mark_failures(by_id, failures, action="return", stamp=stamp)

    if approve and ok_ids:
        # **승인 0건도 실패다**(2026-09-02). 여기가 "부분 실패는 실패다" 를 못 지킨
        # 다섯 번째 자리였다 — 접수가 전건 성공하고 승인이 하나도 안 나가도 성공으로
        # 끝났다. 같은 일을 하는 독립 경로 :func:`approve_return` 은 이미 예외를 올린다
        # (``if skipped:``). 두 경로의 완료 판정이 갈리면 감사 원장이 거짓말을 한다.
        #
        # 화면이 `승인 남음` 으로 말해 주긴 하지만, 담당자가 받는 **즉시 응답은 성공**이고
        # 실패 띠는 안 켜진다 — 환불이 안 나간 채 잊히는 자리가 정확히 거기다.
        missing = [pid for pid in ok_ids if pid not in set(approved)]
        if missing:
            approve_failures = {
                pid: str(_return_state(by_id[pid]).get("approve_skipped_reason")
                         or "승인되지 않았습니다.")[:500]
                for pid in missing
            }
            _mark_failures(by_id, approve_failures, action="return-approve", stamp=stamp)
    session.flush()

    # **부분 실패는 실패다**(2026-09-02, NVCLAIM-ORDER-01 T3). 예전에는 성공이 한 건이라도
    # 있으면 조용히 성공으로 끝내서, 황민철 집의 본품 1건 실패가 화면 어디에도 안 떴다.
    # 올려도 안전하다: :func:`foms.services.jobs.tasks` 의 ``except FulfillmentError`` 는
    # rollback 이 아니라 **commit 한 뒤 re-raise** 하므로 성공분 표식과 실패 사유가 둘 다
    # 남고, :mod:`foms.services.jobs.queue` 에는 ``Retry``/``retry=`` 가 하나도 없어
    # 불가역 호출이 자동으로 다시 나가지 않는다.
    if failures or approve_failures:
        # 접수 실패와 승인 실패는 **다음에 할 일이 다르다** — 접수는 다시 보내야 하고,
        # 승인은 상태가 넘어오길 기다렸다 승인만 다시 누른다. 한 문장에 뭉뚱그리면
        # 담당자가 이미 접수된 건을 또 보낸다.
        parts: list[str] = []
        if failures:
            parts.append("접수 실패 — " + "; ".join(
                f"{pid}: {why}" for pid, why in failures.items()))
        if approve_failures:
            parts.append("승인 안 됨 — " + "; ".join(
                f"{pid}: {why}" for pid, why in approve_failures.items()))
        raise FulfillmentError("반품 처리가 완료되지 않았습니다. " + " / ".join(parts))
    logger.info("[NAVER] 반품 접수 link=%s 성공=%d 실패=%d 승인=%d", link_id, len(ok_ids),
                len(failures), len(approved))
    return {"returned": ok_ids, "approved": approved,
            "skipped": [pid for pid in failures],
            "scope": scope_name, "auto_added": plan["auto_added"]}


#: 우리 취소 호출을 **밀어낸** 고객 클레임 상태 (2026-09-04). 취소 축만 본다 —
#: 반품·교환까지 넣으면 "취소가 안 됐는데 됐다고 읽는" 다른 결함이 된다.
BUYER_CLAIM_SUPERSEDES: tuple[str, ...] = ("CANCEL_REQUEST", "CANCEL_REQUESTED",
                                           "CANCELING", "CANCEL_DONE")


def _buyer_claim_superseded(client: Any, failures: dict[str, str]) -> dict[str, str]:
    """실패한 상품주문 중 **고객 취소 클레임이 이미 열려 있어** 밀린 건을 가려낸다.

    네이버는 이미 취소 요청이 걸린 상품주문에 판매자 취소를 부르면 "주문상태 확인
    필요(취소 불가능 주문상태)"로 거절한다. 그 문장을 빨간 실패로 옮기면 화면이 거짓을
    말한다 — 주문은 우리가 원한 방향(취소)으로 가 있고, 남은 일은 **승인 한 번**이며 그
    버튼은 같은 화면에 이미 열려 있다.

    **모르면 실패로 남긴다.** 재조회가 실패하면 빈 dict 를 돌려준다 — 모르는 상태에서
    실패 통지를 지우면 사람이 해야 할 일이 조용히 사라진다
    (:func:`fresh_claim_statuses` 가 정한 규율과 같은 방향).

    Args:
        client: 커머스API 클라이언트.
        failures: ``{productOrderId: 네이버가 준 사유}``.

    Returns:
        ``{productOrderId: 지금 클레임 상태}`` — 밀린 건만. 없으면 빈 dict.
    """
    if not failures:
        return {}
    fresh, err = fresh_claim_statuses(client, sorted(failures))
    if err:
        logger.warning("[NAVER] 취소 실패 재분류용 재조회 실패(전건 실패로 남긴다): %s", err)
        return {}
    return {pid: fresh[pid] for pid in failures
            if fresh.get(pid) in BUYER_CLAIM_SUPERSEDES}


def fresh_claim_statuses(client: Any, pids: list[str]) -> tuple[dict[str, str], str]:
    """네이버에 **지금 상태**를 다시 묻는다 — 불가역 호출 직전의 마지막 확인 (감사 F10).

    ``link.raw_snapshot`` 은 **수집 시점**의 사실이다. 화면 술어
    (:func:`is_cancel_approvable`·:func:`is_return_rejectable`)가 그 값으로 버튼을 여는 것은
    옳지만, **되돌릴 수 없는 호출**까지 그 값으로 결정하면 그사이 구매자가 철회했거나
    네이버가 상태를 넘긴 건에 환불 확정·거부 문장이 나간다. 반품 승인
    (:func:`_approve_returns`)은 처음부터 재조회를 했는데 취소 승인·반품 거부는 안 했다 —
    같은 불가역 등급인데 규율이 갈려 있던 자리다.

    **못 읽으면 부르지 않는다.** 모르는 상태에서 되돌릴 수 없는 호출을 여는 것이 이 감사
    항목의 핵심이라, 조회 실패는 "그대로 진행"이 아니라 사유가 있는 중단이다.

    Args:
        client: 커머스API 클라이언트.
        pids: 확인할 ``productOrderId`` 목록.

    Returns:
        ``({pid: 지금 claimStatus}, 실패 사유)``. 성공하면 사유가 빈 문자열이고, 조회에
        실패하면 dict 가 비고 사유가 채워진다. 응답에 없는 pid 는 dict 에 없다 —
        호출자가 "모르는 건"으로 다뤄야 한다(빈 문자열로 채워 넣지 않는다).
    """
    from foms.services.integrations.naver_commerce.mapping import (
        extract_claim, extract_external_id,
    )

    if not pids:
        return {}, ""
    try:
        details = client.get_product_orders(pids)
    except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
        logger.error("[NAVER] 불가역 호출 전 재조회 실패 pids=%s: %s", pids, exc,
                     exc_info=True)
        return {}, f"네이버에서 지금 상태를 읽지 못했습니다: {exc}"[:500]

    out: dict[str, str] = {}
    for detail in (details or []):
        if not isinstance(detail, dict):
            continue
        pid = str(extract_external_id(detail) or "")
        if not pid:
            continue
        out[pid] = str(extract_claim(detail).get("status") or "").upper()
    return out, ""


def _stale_scope_guard(client: Any, by_id: dict[str, ExternalOrderLink],
                       allowed: tuple[str, ...], *, what: str) -> dict[str, str]:
    """재조회한 상태로 대상을 다시 거른다 — 통과 못 한 건의 사유를 준다 (감사 F10).

    **조용히 빼지 않는다.** 호출자는 여기서 받은 사유를 실패로 세어 예외를 올린다 —
    빈 대상을 성공으로 돌려주는 것이 NVCLAIM-ORDER-01 사고의 결함 그 자체였다.

    Args:
        client: 커머스API 클라이언트.
        by_id: ``productOrderId`` → 링크(호출자가 고른 대상 전부).
        allowed: 지금 상태가 이 안에 있어야 부른다.
        what: 사람에게 보여줄 작업 이름("취소 승인" 등).

    Returns:
        ``{pid: 사유}`` — 대상에서 빼야 하는 건만. 전부 통과하면 빈 dict.
        조회 자체가 실패하면 **전건**에 같은 사유가 담긴다(모르면 안 부른다).
    """
    fresh, error = fresh_claim_statuses(client, list(by_id))
    if error:
        return {pid: f"{what} 호출을 보내지 않았습니다 — {error}" for pid in by_id}
    blocked: dict[str, str] = {}
    for pid in by_id:
        status = fresh.get(pid)
        if status is None:
            blocked[pid] = (f"{what} 호출을 보내지 않았습니다 — 네이버 응답에 이 "
                            "상품주문이 없습니다. 판매자센터에서 상태를 확인하세요.")
            continue
        if status not in allowed:
            blocked[pid] = (f"{what} 호출을 보낼 수 있는 상태가 아닙니다(지금 "
                            f"{status or '알 수 없음'}) — 수집 이후 상태가 바뀌었습니다.")
    return blocked


#: 반품 **거부**를 걸 수 있는 클레임 상태 (T8-S3).
#:
#: **문서가 정한 값이다**(커머스API 공개 문서 2026-09-01 원문): 거부 endpoint 는
#: "반품요청·수거중 상태를 반품철회로 전이"시킨다. 상태 흐름도의 R-2(거부) 분기도
#: 1단계 ``RETURN_REQUEST`` 또는 ``COLLECTING`` 에서만 갈라진다. ``RETURN_REQUESTED``
#: 는 읽기 쪽 별칭이다(:data:`mapping.CLAIM_STATUS_LABELS` 에 이미 있다).
#:
#: 승인(:data:`RETURN_APPROVABLE_STATUSES`)보다 여전히 **좁다** — ``COLLECT_DONE``
#: (수거 완료)은 넣지 않는다. 문서 서술이 거부 용례로 "회수된 상품에 문제"를 들긴 하지만
#: **상태 전이를 규정한 문장과 흐름도는 둘 다 수거완료를 거부 출발점으로 적지 않는다.**
#: 불가역 경로에서는 서술이 아니라 규정 문장을 따른다 — 400 을 받아 보며 배우지 않는다.
RETURN_REJECTABLE_STATUSES = ("RETURN_REQUEST", "RETURN_REQUESTED", "COLLECTING")

#: 거부 사유 문장 상한. **여전히 네이버 제한이 아니라 우리 상한이다.**
#: 2026-09-01 공개 문서 원문에도 ``rejectReturnReason`` 의 길이 제한이 **없다**
#: (타입 string·필수만 적혀 있다). 상한이 문서에 없는 것이 확인된 것이라, 취소·반품
#: 상세사유와 같은 500 자를 보수적으로 유지한다.
RETURN_REJECT_REASON_MAX = 500

#: 자주 쓰는 거부 문장 — **채워 넣기만 한다**(사용자 결정 2026-08-31: 문안은 자유 입력).
#:
#: 강제하지 않는 이유: 담당자가 자유 입력을 골랐다. 그래도 매번 처음부터 쓰게 두면 오타와
#: 감정 섞인 문장이 그대로 구매자에게 간다 — 되돌릴 수 없다. 그래서 버튼을 누르면 입력칸에
#: 들어가고 **그 자리에서 고칠 수 있게** 한다.
#:
#: 상황 5종은 사용자가 지목한 실제 업무다(제작 착수·시공 완료·사용 파손·기간 경과·실측 후).
#: **문장 자체는 초안이다** — 주문제작품 청약철회 제한은 조건이 걸리는 영역이라
#: 운영에 켜기 전에 사용자가 확정한다(설계서 §7 Q1).
RETURN_REJECT_FILLS = (
    {"label": "제작 착수",
     "text": "주문하신 상품은 고객님 치수에 맞춰 이미 제작에 들어가 재판매가 불가능하여 "
             "반품이 어렵습니다."},
    {"label": "시공 완료",
     "text": "시공이 완료된 건으로 원상 복구가 불가능하여 반품이 어렵습니다."},
    {"label": "사용·파손",
     "text": "제품에 사용·파손 흔적이 확인되어 반품 조건에 해당하지 않습니다."},
    {"label": "기간 경과",
     "text": "반품 가능 기간이 지나 단순 변심에 의한 반품이 어렵습니다."},
    {"label": "실측 후",
     "text": "실측 방문이 완료된 건으로 방문 비용이 발생하여 단순 변심에 의한 반품이 "
             "어렵습니다."},
)


def is_return_rejectable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **반품 거부를 보낼 것인가** — 화면과 서버의 공통 술어 (T8-S3).

    :func:`reject_return` 이 실제로 보낼 대상을 고르는 조건 그대로다. 한 벌만 두는 이유는
    :func:`is_return_pending` 과 같다 — 화면이 집 전체 수로 재진술하면 "3건 거부합니다"로
    읽히는데 서버는 요청이 걸린 1건만 보낸다. **불가역 경로에서 그 과대 진술이 곧 사고다.**

    조건 셋:

    1. 클레임 상태가 :data:`RETURN_REJECTABLE_STATUSES` 안이다(반품 **요청**·**수거중**).
    2. **보류가 걸려 있지 않다.** 걸렸으면 우리가 풀지 않는다 — 안심케어 건은 보류해제
       자체가 금지다(승인과 같은 규율).
    3. 아직 우리가 **승인·거부하지 않았다.** 멱등은 우리 표식으로만 판정한다 —
       네이버 ``requestChannel`` 은 API 분과 판매자센터 수동분을 갈라 주지 않는다.

    Args:
        link: 수집 링크.

    Returns:
        거부를 보낼 건이면 True.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        extract_claim,
        extract_claim_holdback,
    )

    snapshot = link.raw_snapshot or {}
    status = str(extract_claim(snapshot).get("status") or "")
    if status not in RETURN_REJECTABLE_STATUSES:
        return False
    if extract_claim_holdback(snapshot).get("holdback_status"):
        return False
    state = _return_state(link)
    return not (state.get("rejected_at") or state.get("approved_at"))


def reject_return(session: Session, client: Any, *, link_id: int, reason: str,
                  actor_user_id: Optional[int] = None,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """고객이 낸 반품 요청을 **거부**한다 (WORKER 실행, T8-S3).

    접수·승인과 같은 모양이다 — 상품주문 1건씩이라 집을 돌며 부르고, 한 건이 실패해도
    나머지는 계속 부른다. 반쪽만 처리된 채 사람이 사유를 못 보는 상태가 제일 나쁘다.

    **되돌릴 수 없다.** 거부하면 구매자에게 거부 사실과 **이 문장이 그대로** 간다.
    그래서 문장은 상태와 감사 로그 양쪽에 원문으로 남긴다 — 분쟁이 나면 무엇을 보냈는가가
    유일한 방어선이다.

    **FOMS 주문은 건드리지 않는다**(접수·취소와 같은 규율). 주문 이력에 표식을 남기는 것은
    라우트의 일이다 — 여기서 하면 워커 실패 때 이력만 남는다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id(같은 집 전체가 함께 처리된다).
        reason: 구매자에게 그대로 전달되는 거부 사유 문장.
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"rejected": [...], "skipped": [...]}``.

    Raises:
        FulfillmentError: 사유 문장이 비었거나, 거부할 건이 하나도 없거나,
            네이버 호출이 전부 실패했을 때.
    """
    stamp = now or now_utc_naive()
    text = str(reason or "").strip()
    if not text:
        # 빈 문장으로 불가역 API 를 때리지 않는다(사유 코드 화이트리스트와 같은 자리).
        raise FulfillmentError("거부 사유 문장을 입력하세요 — 구매자에게 그대로 전달됩니다.")
    text = text[:RETURN_REJECT_REASON_MAX]

    links = _links_of_group(session, link_id)
    if not links:
        raise FulfillmentError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")

    # 술어는 화면과 **한 벌**이다. 여기서 다시 구현하면 재진술 건수와 처리 건수가 갈린다.
    #
    # 순서는 **본품 먼저**다(:func:`dispatch_call_order`). 반품 거부의 호출 순서는
    # **문서에 없다**(NOT IN DOCS — #1321 은 취소 요청·취소 승인·반품 요청·반품 승인·
    # 교환 재배송만 적고 거부·보류는 목록에 없다, 2026-09-02 원문 재확인). 그래서 판정을
    # 바꾸지 않고 **지금 동작을 명시**한다: 거부는 클레임을 되돌리는 방향이라 취소 철회
    # (발송처리)와 대칭으로 보는 것이 지금 코드의 추정이고, 그 순서는 지금까지
    # ``_links_of_group`` 의 ``id.asc()`` 가 **우연히** 맞춰 주고 있었다. 우연은 계약이
    # 아니다 — 변경 피드 재수집으로 추가상품이 더 낮은 id 를 받으면 조용히 뒤집히고,
    # 거부는 되돌릴 수 없다(구매자에게 거부 문장이 그대로 간다). 발송처리에서 이미 한 번
    # 잡은 잠재 결함과 같은 모양이라 같은 방식으로 못 박는다(감사 F7).
    todo = dispatch_call_order([row for row in links if is_return_rejectable(row)])
    if not todo:
        raise FulfillmentError(
            "거부할 반품 요청이 없습니다 — 이미 처리됐거나, 네이버가 보류를 걸어 둔 "
            "건입니다(보류는 판매자센터에서 처리하세요).")

    rows = {str(row.external_id): row for row in todo}
    # **낡은 스냅샷으로 불가역 호출을 결정하지 않는다**(감사 F10). 화면 술어는 수집 시점
    # 값으로 버튼을 열지만, 거부 문장은 구매자에게 그대로 가고 되돌릴 수 없다 — 그사이
    # 구매자가 반품을 철회했거나 네이버가 상태를 넘겼으면 부르면 안 된다.
    stale = _stale_scope_guard(client, rows, RETURN_REJECTABLE_STATUSES, what="반품 거부")
    by_id = {pid: row for pid, row in rows.items() if pid not in stale}

    ok_ids: list[str] = []
    failures: dict[str, str] = dict(stale)
    for pid, row in by_id.items():
        try:
            response = client.reject_return_product_order(pid, reason=text)
        except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
            failures[pid] = str(exc)[:500]
            logger.error("[NAVER] 반품 거부 실패 link=%s pid=%s: %s", link_id, pid, exc,
                         exc_info=True)
            continue
        ok, fails = _split_result(response, [pid])
        ok_ids.extend(ok)
        failures.update(fails)

    # 조용히 빼지 않는다 — 뺀 라인마다 사유를 남기고 실패로 센다. 나머지를 다 보낸 뒤에 적는다:
    # 먼저 적으면 네이버가 답하는 동안 이 집의 줄을 잡고 있게 된다.
    _mark_failures(rows, stale, action="return-reject", stamp=stamp)
    if not by_id:
        session.flush()
        raise FulfillmentError("; ".join(sorted(set(stale.values()))))
    for pid in ok_ids:
        _write_return_state(by_id[pid], {
            "rejected_at": stamp.isoformat(),
            "rejected_by": actor_user_id,
            # 보낸 문장 원문. 요약하지 않는다 — 분쟁에서 필요한 것은 요약이 아니다.
            "reject_reason": text,
        })
    if failures:
        _mark_failures(by_id, failures, action="return-reject", stamp=stamp)
    session.flush()

    # 부분 실패는 실패다(T3, 접수·승인과 같은 규율).
    if failures:
        detail_text = "; ".join(f"{pid}: {why}" for pid, why in failures.items())
        raise FulfillmentError(f"반품 거부가 실패했습니다 — {detail_text}")
    logger.info("[NAVER] 반품 거부 link=%s 성공=%d 실패=%d", link_id, len(ok_ids),
                len(failures))
    return {"rejected": ok_ids, "skipped": [pid for pid in failures]}


# --------------------------------------------------------------------------- #
# 클레임 승인 — 취소 승인 신설 + 반품 승인 독립 경로 (T9)
#
# 두 승인 모두 **환불이 확정되고 되돌리는 엔드포인트가 없다.** 그래서 규율이 거부와 같다:
# 술어를 화면과 한 벌로 두고, 보류가 걸린 건은 우리가 풀지 않으며, 대상이 0건이면 조용히
# 성공하지 않고 :class:`FulfillmentError` 를 올린다.
# --------------------------------------------------------------------------- #

#: ``triage_state`` 안 **취소 축** 키. ``fulfillment`` 축의 ``canceled_at``("우리가 취소를
#: 냈다")과 의미가 다른 값이라 같은 칸에 섞지 않는다. 반품 축(``return``)과 대칭이다.
CANCEL_STATE_KEY = "cancel"

#: 취소 **승인**을 걸 수 있는 클레임 상태 (2026-09-01 공식 흐름도 규정 문장).
#:
#: 분기 C 가 ``CANCEL_REQUEST``(발주확인 후 취소요청)에서 ``approveCancelApplication`` →
#: 환불처리 → ``CANCEL_DONE`` 을 적고, 분기 B 가 환불처리 불가로 ``CANCELING`` 에 머문
#: 건도 같은 호출로 재판정한다고 적는다. ``CANCEL_DONE``·``CANCEL_REJECT`` 는 계약
#: 테스트의 **음성 대조군**이다 — 관측된 값이라고 승인 대상에 넣지 않는다.
CANCEL_APPROVABLE_STATUSES = ("CANCEL_REQUEST", "CANCEL_REQUESTED", "CANCELING")


def _cancel_axis_state(link: ExternalOrderLink) -> dict[str, Any]:
    """``triage_state['cancel']`` 을 준다(없으면 빈 dict) — T9 자기표식.

    Args:
        link: 읽을 링크.

    Returns:
        취소 축 상태 dict(읽기용 참조).
    """
    state = link.triage_state or {}
    value = state.get(CANCEL_STATE_KEY)
    return value if isinstance(value, dict) else {}


def _write_cancel_axis_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """``triage_state['cancel']`` 에 patch 를 병합한다 (JSONB 수정 규약).

    Args:
        link: 쓸 링크.
        patch: 병합할 키/값.
    """
    state = marks_to_change(link)
    bucket = state.get(CANCEL_STATE_KEY)
    if not isinstance(bucket, dict):
        bucket = {}
    bucket.update(patch)
    state[CANCEL_STATE_KEY] = bucket
    link.triage_state = state
    flag_modified(link, "triage_state")


def is_cancel_approvable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **취소 승인을 보낼 것인가** — 화면과 서버의 공통 술어 (T9-G1).

    :func:`approve_cancel` 이 실제로 보낼 대상을 고르는 조건 그대로다.
    :func:`is_return_rejectable` 과 같은 세 조건이고, 한 벌만 두는 이유도 같다 —
    화면이 집 전체 수로 재진술하면 "3건 승인합니다"로 읽히는데 서버는 요청이 걸린 1건만
    보낸다. **불가역 경로에서 그 과대 진술이 곧 사고다.**

    1. 클레임 상태가 :data:`CANCEL_APPROVABLE_STATUSES` 안이다.
    2. **보류가 걸려 있지 않다.** 걸렸으면 우리가 풀지 않는다(승인·거부와 같은 규율).
    3. 아직 우리가 승인하지 않았다. 멱등은 **우리 표식**으로만 판정한다 — 네이버가 주는
       ``cancelApprovalDate``(:func:`mapping.extract_claim` 의 ``cancel_approved_at``)는
       판매자센터 수동분과 API 분을 갈라 주지 않는 **읽기** 값이다.

    Args:
        link: 수집 링크.

    Returns:
        취소 승인을 보낼 건이면 True.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        extract_claim,
        extract_claim_holdback,
    )

    snapshot = link.raw_snapshot or {}
    status = str(extract_claim(snapshot).get("status") or "")
    if status not in CANCEL_APPROVABLE_STATUSES:
        return False
    if extract_claim_holdback(snapshot).get("holdback_status"):
        return False
    return not _cancel_axis_state(link).get("approved_at")


def is_return_approvable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 **반품 승인을 보낼 것인가** — 화면과 서버의 공통 술어 (T9-G2).

    독립 승인 경로가 생기면서 필요해졌다. 접수 경로(:func:`request_return` → 내부
    ``_approve_returns``)는 "방금 접수에 성공한 건"이라는 전제로 대상을 골랐는데,
    **고객이 먼저 낸 반품은 우리 ``requested_at`` 이 없다.** 그 전제를 그대로 쓰면
    독립 버튼이 주 대상을 통째로 놓친다.

    조건은 :func:`is_return_rejectable` 과 같은 모양이고 상태 목록만 다르다 —
    :data:`RETURN_APPROVABLE_STATUSES` 를 **넓히지도 좁히지도 않고** 그대로 쓴다
    (수거중·수거완료가 들어 있는 근거는 그 상수의 주석 참조).

    Args:
        link: 수집 링크.

    Returns:
        반품 승인을 보낼 건이면 True.
    """
    from foms.services.integrations.naver_commerce.mapping import (
        extract_claim,
        extract_claim_holdback,
    )

    snapshot = link.raw_snapshot or {}
    status = str(extract_claim(snapshot).get("status") or "")
    if status not in RETURN_APPROVABLE_STATUSES:
        return False
    if extract_claim_holdback(snapshot).get("holdback_status"):
        return False
    state = _return_state(link)
    return not (state.get("approved_at") or state.get("rejected_at"))


def approve_cancel(session: Session, client: Any, *, link_id: int,
                   actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """구매자가 낸 **취소 요청을 승인**한다 (WORKER 실행, T9-G1).

    거부·접수와 같은 모양이다 — 네이버 취소 승인은 상품주문 1건씩이라 집을 돌며 부르고,
    한 건이 실패해도 나머지는 계속 부른다. 반쪽만 처리된 채 사람이 사유를 못 보는 상태가
    제일 나쁘다.

    **되돌릴 수 없다.** 승인 시점에 결제 환불이 자동 처리된다. 취소를 **거절**하는 API 는
    존재하지 않는다(철회는 구매자만 한다) — 잘못 눌러도 되돌릴 곳이 없다.

    **FOMS 주문은 건드리지 않는다**(접수·취소·거부와 같은 규율). 주문 이력 표식은
    라우트의 일이다 — 여기서 하면 워커 실패 때 이력만 남는다. ERP 주문을 접는 것도
    이 함수의 일이 아니다(유령 폐기 버튼이 계속 담당한다).

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id(같은 집 전체가 함께 처리된다).
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"approved": [...], "skipped": [...]}``.

    Raises:
        FulfillmentError: 승인할 건이 하나도 없거나, 네이버 호출이 전부 실패했을 때.
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    if not links:
        raise FulfillmentError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")

    # 술어는 화면과 **한 벌**이다. 여기서 다시 구현하면 재진술 건수와 처리 건수가 갈린다.
    # 순서는 **추가구성상품 먼저**다(:func:`claim_call_order`, #1321 — "취소 요청 승인"이
    # 조건에 그대로 적혀 있다). 아래 ``by_id`` 삽입 순서가 곧 호출 순서다.
    todo = claim_call_order([row for row in links if is_cancel_approvable(row)])
    if not todo:
        raise FulfillmentError(
            "승인할 취소 요청이 없습니다 — 이미 승인됐거나, 네이버가 보류를 걸어 둔 "
            "건입니다(보류는 판매자센터에서 처리하세요).")

    rows = {str(row.external_id): row for row in todo}
    # **낡은 스냅샷으로 환불을 확정하지 않는다**(감사 F10). 반품 승인
    # (:func:`_approve_returns`)은 처음부터 재조회를 했는데 이쪽만 안 했다 — 같은 불가역
    # 등급인데 규율이 갈려 있던 자리다. 구매자가 취소를 철회한 뒤면 부르면 안 된다.
    stale = _stale_scope_guard(client, rows, CANCEL_APPROVABLE_STATUSES, what="취소 승인")
    by_id = {pid: row for pid, row in rows.items() if pid not in stale}

    ok_ids: list[str] = []
    failures: dict[str, str] = dict(stale)
    for pid, row in by_id.items():
        try:
            response = client.approve_cancel_product_order(pid)
        except Exception as exc:  # noqa: BLE001 - 사유를 사람에게 그대로 보여준다
            failures[pid] = str(exc)[:500]
            logger.error("[NAVER] 취소 승인 실패 link=%s pid=%s: %s", link_id, pid, exc,
                         exc_info=True)
            continue
        ok, fails = _split_result(response, [pid], known=by_id)
        ok_ids.extend(ok)
        failures.update(fails)

    # 그사이 상태가 바뀐 제품의 까닭도 나머지를 다 보낸 뒤에 적는다. 먼저 적으면 네이버가 답하는 동안 줄을 잡고 있게 된다.
    for pid, why in stale.items():
        _write_cancel_axis_state(rows[pid], {"approve_skipped_reason": why[:500]})
    _mark_failures(rows, stale, action="cancel-approve", stamp=stamp)
    if not by_id:
        session.flush()
        raise FulfillmentError("; ".join(sorted(set(stale.values()))))
    for pid in ok_ids:
        _write_cancel_axis_state(by_id[pid], {
            "approved_at": stamp.isoformat(),
            "approved_by": actor_user_id,
            "approve_skipped_reason": "",
        })
    # 승인이 성공했으면 **같은 축의** 옛 실패는 더 이상 사람이 할 일이 아니다(2026-09-04).
    # 축 밖(발주확인·반품)은 손대지 않는다 — 넓게 지우면 진짜 실패가 조용히 사라진다.
    cleared_link_ids = _clear_settled_failures([by_id[pid] for pid in ok_ids],
                                               approve_action="cancel-approve", stamp=stamp)
    if failures:
        for pid, why in failures.items():
            # 그사이 상태가 바뀐 제품은 보내지 않아 여기 없다. 멈추면 이미 환불된 제품의 승인 기록까지 사라진다.
            if pid in by_id:
                _write_cancel_axis_state(by_id[pid],
                                         {"approve_skipped_reason": f"승인 실패: {why}"[:500]})
        # fulfillment 축에도 남긴다 — 화면의 실패 띠(last_error)가 이 축만 읽는다.
        _mark_failures(by_id, failures, action="cancel-approve", stamp=stamp)
    session.flush()

    # 부분 실패는 실패다(T3). 성공분 표식은 워커가 commit 한 뒤 이 예외를 다시 올린다.
    if failures:
        detail_text = "; ".join(f"{pid}: {why}" for pid, why in failures.items())
        raise FulfillmentError(f"취소 승인이 실패했습니다 — {detail_text}")
    logger.info("[NAVER] 취소 승인 link=%s 성공=%d 실패=%d", link_id, len(ok_ids),
                len(failures))
    return {"approved": ok_ids, "skipped": [pid for pid in failures],
            "cleared_link_ids": cleared_link_ids}


def approve_return(session: Session, client: Any, *, link_id: int,
                   actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """고객이 낸 **반품 요청을 승인**한다 — 접수와 분리된 독립 경로 (WORKER 실행, T9-G2).

    **환불이 확정된다. 되돌리는 엔드포인트가 없다.**

    기존 ``_approve_returns`` 를 **그대로 감싼다** — 시그니처도 부작용도 손대지 않는다.
    접수 경로(:func:`request_return`)가 같은 함수를 쓰고 있어서, 여기서 그 함수를 고치면
    이미 운영에 나간 접수+승인 체크박스가 함께 흔들린다. 래퍼가 하는 일은 셋뿐이다:

    * 대상 선별을 :func:`is_return_approvable` 로 새로 한다(접수 성공분 전제가 없다).
    * ``_approve_returns`` 가 요구하는 ``by_id``(pid→링크 **전수**)를 만들어 넘긴다 —
      그 함수가 실패 pid 를 ``by_id[failed_pid]`` 로 직접 인덱싱한다.
    * 실패를 fulfillment 축(``last_error``)에도 남기고 flush 한다.

    :func:`_claim_guard` 는 **부르지 않는다** — 반품 요청 자체가 불가역 조작을 막는
    클레임(``blocks_irreversible``)이라 전건 거절된다. 승인은 그 클레임을 **끝내는**
    조작이지 그 위에 얹는 조작이 아니다.

    Args:
        session: DB 세션(호출자가 commit 을 소유한다).
        client: 커머스API 클라이언트.
        link_id: 기준 링크 id(같은 집 전체가 함께 처리된다).
        actor_user_id: 누른 사람(기록용).
        now: 시각 주입(테스트).

    Returns:
        ``{"approved": [...], "skipped": [...]}``.

    Raises:
        FulfillmentError: 승인할 건이 하나도 없거나, 한 건도 승인되지 않았을 때.
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    if not links:
        raise FulfillmentError(f"수집 기록을 찾을 수 없습니다 (link {link_id}).")

    # 순서는 **추가구성상품 먼저**다(:func:`claim_call_order`, #1321 — "반품 승인").
    # ``_approve_returns`` 도 안에서 같은 정렬을 하지만(안정정렬이라 멱등), 이 함수가
    # ``pids`` 를 만드는 자리이기도 해서 여기서도 순서를 못 박는다.
    todo = claim_call_order([row for row in links if is_return_approvable(row)])
    if not todo:
        raise FulfillmentError(
            "승인할 반품 요청이 없습니다 — 이미 승인·거부됐거나, 네이버가 보류를 걸어 둔 "
            "건입니다(보류는 판매자센터에서 처리하세요).")

    by_id = {str(row.external_id): row for row in links}
    pids = [str(row.external_id) for row in todo]
    approved = _approve_returns(client, by_id, pids, stamp=stamp,
                                actor_user_id=actor_user_id, link_id=link_id)

    cleared_link_ids = _clear_settled_failures(
        [by_id[pid] for pid in approved if pid in by_id],
        approve_action="return-approve", stamp=stamp)
    skipped = [pid for pid in pids if pid not in set(approved)]
    if skipped:
        # _approve_returns 는 반품 축에만 사유를 남긴다. 화면 실패 띠는 fulfillment
        # 축을 읽으므로 여기서 옮겨 적는다 — 안 그러면 400 이 어디에도 안 보인다.
        failures = {
            pid: str(_return_state(by_id[pid]).get("approve_skipped_reason")
                     or "승인되지 않았습니다.")[:500]
            for pid in skipped
        }
        _mark_failures(by_id, failures, action="return-approve", stamp=stamp)
    session.flush()

    # 부분 실패는 실패다(T3). 예전에는 한 건이라도 승인되면 조용히 성공으로 끝나서,
    # 승인되지 않은 형제가 화면 어디에도 안 떴다 — 승인은 환불 확정이라 되돌릴 수 없다.
    if skipped:
        detail_text = "; ".join(
            "{0}: {1}".format(
                pid,
                _return_state(by_id[pid]).get("approve_skipped_reason") or "사유 없음")
            for pid in skipped)
        raise FulfillmentError(f"반품 승인이 실패했습니다 — {detail_text}")
    logger.info("[NAVER] 반품 승인(독립) link=%s 성공=%d 실패=%d", link_id, len(approved),
                len(skipped))
    return {"approved": approved, "skipped": skipped,
            "cleared_link_ids": cleared_link_ids}
