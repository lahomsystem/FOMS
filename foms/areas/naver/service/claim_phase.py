"""클레임이 어느 단계인지, 되돌릴 수 없는 일을 막아야 하는지 가린다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_blocks import (
    CLAIM_BLOCK_KEYS,
    CLAIM_STATUS_LABELS,
    MONEY_BACK_CLAIM_KINDS,
    _claim_blocks,
    _first_text,
)
from foms.areas.naver.service.detail import _text, unwrap_detail

#: 주문을 만들면 안 되는 클레임 상태(취소·반품 진행/완료). 거부·철회는 정상 진행이라 뺀다.
#: **여기 넣는 값은 반드시 ``CLAIM_STATUS_LABELS`` 에도 넣는다** — 차단은 되는데 라벨이
#: 없으면 배지에 영문 상수가 뜨고, 담당자가 왜 잠겼는지 화면에서 못 읽는다(T8-S0).
BLOCKING_CLAIM_STATUSES = frozenset({
    "CANCEL_REQUEST", "CANCEL_REQUESTED", "CANCELING", "CANCEL_DONE", "ADMIN_CANCEL_DONE",
    "RETURN_REQUEST", "RETURN_REQUESTED", "RETURN_DONE", "COLLECTING", "COLLECT_DONE",
})

#: 클레임 **단계**. 라벨(무엇이 일어났나)·잠금(막을까)에 이은 세 번째 축이다 —
#: "네이버가 이미 확정했나, 아직 요청 상태인가".
#:
#: 이 축이 없던 시절 화면 두 곳(`order_candidates`·`ghost_orders`)이 "claimStatus 가
#: 비어 있지 않은가" 한 비트로 판정했고, 승인 전 취소가 `취소 완료` 로 표기됐다. 표기만
#: 틀린 게 아니라 그 판정이 **주문 폐기(soft delete) 버튼의 허가증**이었다 — 아직 살아 있을
#: 수 있는 주문이 휴지통으로 갈 수 있었다(2026-08-28, 운영 `link 79` / 주문 `#4998`).
CLAIM_PHASE_REQUESTED = "requested"      # 접수됐고 네이버가 아직 확정하지 않았다
CLAIM_PHASE_PROGRESS = "in_progress"     # 처리 중(수거 등) — 아직 확정이 아니다
CLAIM_PHASE_DONE = "done"                # 네이버가 확정했다
CLAIM_PHASE_REJECTED = "rejected"        # 거부·철회 = 주문은 살아 있다
CLAIM_PHASE_OTHER = "other"              # 클레임이지만 위 넷 어디도 아니다

#: 상태 → 단계. 키는 ``CLAIM_STATUS_LABELS`` 와 **1:1로 같아야 한다**(계약 테스트가 잠근다) —
#: 라벨은 있는데 단계가 없으면 화면은 "취소 요청"이라 적으면서 판정은 모름으로 떨어진다.
#: **모르는 상태는 여기 없다 = 빈 문자열**이고, 빈 문자열은 절대 ``done`` 취급하지 않는다
#: (모르면 파괴적 동작을 열지 않는다).
CLAIM_PHASES = {
    "CANCEL_REQUEST": CLAIM_PHASE_REQUESTED,
    "CANCEL_REQUESTED": CLAIM_PHASE_REQUESTED,
    "RETURN_REQUEST": CLAIM_PHASE_REQUESTED,
    "RETURN_REQUESTED": CLAIM_PHASE_REQUESTED,
    "EXCHANGE_REQUEST": CLAIM_PHASE_REQUESTED,
    "CANCELING": CLAIM_PHASE_PROGRESS,
    # 수거가 끝난 것이지 반품이 확정된 게 아니다 — ``COLLECT_DONE`` 을 ``done`` 에 넣으면
    # 환불 전 주문이 유령으로 접힌다.
    "COLLECTING": CLAIM_PHASE_PROGRESS,
    "COLLECT_DONE": CLAIM_PHASE_PROGRESS,
    "CANCEL_DONE": CLAIM_PHASE_DONE,
    # 직권취소는 **확정**이다 — 부분 수량 취소가 없고(공식 답변 #2028: "구매확정된 수량,
    # 금액에 맞춰 취소") 되돌리는 절차도 없다.
    "ADMIN_CANCEL_DONE": CLAIM_PHASE_DONE,
    "RETURN_DONE": CLAIM_PHASE_DONE,
    "EXCHANGE_DONE": CLAIM_PHASE_DONE,
    "CANCEL_REJECT": CLAIM_PHASE_REJECTED,
    "RETURN_REJECT": CLAIM_PHASE_REJECTED,
    "EXCHANGE_REJECT": CLAIM_PHASE_REJECTED,
    "PURCHASE_DECISION_HOLDBACK": CLAIM_PHASE_OTHER,
}

#: 상태 이름 앞머리 → 클레임 종류. ``claimType`` 이 없을 때만 쓰는 폴백이다.
#: ``COLLECTING``·``COLLECT_DONE`` 은 ``RETURN`` 으로 시작하지 않는다 — 접두어만 보면
#: 수거 단계 반품이 종류 미상으로 떨어진다(그 실수가 유령 목록에 아직 남아 있다).
_CLAIM_KIND_PREFIXES = (
    # 직권취소(``ADMIN_CANCEL_DONE``)를 **먼저** 본다 — 뒤에 두면 어느 접두어에도 안 걸려
    # 종류 미상이 되고, 확정 취소가 "살아 있는 결제"로 읽힌다(2026-09-22).
    ("ADMIN_CANCEL", "CANCEL"),
    ("CANCEL", "CANCEL"),
    ("RETURN", "RETURN"),
    ("COLLECT", "RETURN"),
    ("EXCHANGE", "EXCHANGE"),
)

#: 네이버 ``claimType`` 별칭 → 우리가 쓰는 종류. 읽기 전용 축이다(쓰기 enum 이 아니다 —
#: 우리가 보낼 수 있는 코드는 ``OFFICIAL_CANCEL_REASONS`` 쪽이 따로 잠근다).
CLAIM_KIND_ALIASES = {"ADMIN_CANCEL": "CANCEL"}


def claim_kind(claim: dict) -> str:
    """이 클레임이 **취소인가 반품인가 교환인가**.

    정답 축은 ``claimType`` 이다. 없을 때만 상태 이름으로 되짚는다 — 접두어 판정을
    **먼저** 쓰면 ``COLLECTING``/``COLLECT_DONE`` 이 종류 미상이 된다.

    쓰는 곳: 자기 접수 알림 억제(:mod:`claim_watch`)가 "우리가 낸 것과 같은 종류의
    클레임인가"를 물을 때. 종류를 안 보면 표식 하나가 모든 클레임을 덮어, 반품을 한 번
    접수한 링크는 그 뒤 진짜 고객 취소가 나도 영영 조용해진다.

    Args:
        claim: :func:`extract_claim` 결과.

    Returns:
        ``"CANCEL"``·``"RETURN"``·``"EXCHANGE"`` 중 하나. 모르면 빈 문자열
        (**모르는 것을 아는 종류로 우기지 않는다** — 억제는 빈 문자열에서 열리지 않는다).
    """
    kind = (claim.get("type") or "").strip().upper()
    if kind in ("CANCEL", "RETURN", "EXCHANGE"):
        return kind
    # 네이버는 구매확정 뒤 취소를 **다른 종류 이름**으로 준다(``ADMIN_CANCEL`` = 직권 취소,
    # 공식 답변 #2028). 돈이 돌아가는 축은 취소와 같으므로 여기서 취소로 접는다 —
    # 접지 않으면 ``MONEY_BACK_CLAIM_KINDS`` 밖이라 확정 취소가 "살아 있는 결제"로 읽힌다.
    if kind in CLAIM_KIND_ALIASES:
        return CLAIM_KIND_ALIASES[kind]
    status = (claim.get("status") or "").strip().upper()
    for prefix, resolved in _CLAIM_KIND_PREFIXES:
        if status.startswith(prefix):
            return resolved
    return ""


def is_money_back_claim(claim: dict) -> bool:
    """이 클레임 때문에 **돈이 되돌아가는가(또는 갔는가)**.

    화면 세 곳이 "라벨이 비어 있지 않은가" 한 비트로 이것을 판정했다. 그래서
    ``RETURN_REJECT``("반품 거부")에 도크가 "환불액은 아직 빠지지 않은 금액입니다"라고
    적고, ⚠ 경고 배지를 **살아 있는 주문**에 붙였다 — 환불이 영영 없는 건이다
    (R-8, 2026-08-28).

    :func:`blocks_irreversible` 과 다른 질문이다. 그쪽은 "불가역 호출을 보내도 되는가"라
    **진행 중인 교환도 막는다**. 여기는 돈의 축이라 교환은 아니다(대체품을 받는다).

    ``done`` 도 참이다 — 환불이 이미 나갔어도 ``totalPaymentAmount`` 는 결제 시점 값이라
    "그 금액에서 아직 안 빠졌다"는 설명이 그대로 맞다.

    Args:
        claim: :func:`extract_claim` 결과.

    Returns:
        bool: 취소·반품이 요청·처리중·완료 중 하나면 True. 거부·모르는 상태는 False.
    """
    if (claim.get("phase") or "") not in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS,
                                          CLAIM_PHASE_DONE):
        return False
    return claim_kind(claim) in MONEY_BACK_CLAIM_KINDS


def blocks_irreversible(claim: dict) -> bool:
    """이 클레임이 걸린 집에 **되돌릴 수 없는 호출**(발주확인·발송처리·취소·반품 접수)을
    보내면 안 되는가.

    :data:`BLOCKING_CLAIM_STATUSES` 와 **다른 축**이다. 그쪽은 "주문을 만들면 안 되는가"라
    돈이 되돌아간 클레임(취소·반품)만 담는다 — 교환은 고객이 대체품을 받으므로 ERP 주문이
    **있어야** 하고, 거기에 넣으면 교환 건이 주문 만들기에서 막힌다.

    이 함수의 규칙은 둘이다:

    * **진행 중인 클레임은 종류 불문 막는다.** 불가역 호출 앞에서는 안전한 쪽으로 튼다.
      ``request_return`` 은 주석에 "이미 클레임(취소·반품·**교환**)이 도는 집에 반품을 또
      걸지 않는다"고 적어 놓고 교환을 안 막았다 — 그 약속을 코드로 만든다(R-4, 2026-08-28).
    * **끝난 클레임은 돈이 되돌아간 종류만 막는다.** 취소·반품 완료는 주문이 죽었다.
      교환 완료는 대체품 발송이 남아 있을 수 있어 막지 않는다(막으면 보낼 길이 없어진다).

    모르는 상태는 단계가 빈 문자열이라 막지 않는다 — 예전 ``blocking`` 판정과 같다.

    Args:
        claim: :func:`extract_claim` 결과.

    Returns:
        bool: 막아야 하면 True.
    """
    phase = claim.get("phase") or ""
    if phase in (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS):
        return True
    if phase == CLAIM_PHASE_DONE:
        return claim_kind(claim) in MONEY_BACK_CLAIM_KINDS
    return False


def extract_claim(detail: dict) -> dict:
    """취소·반품·교환(클레임) 상태를 뽑는다.

    **``productOrderStatus`` 만 봐서는 취소를 알 수 없다** — 2026-08-14 스테이징 실측:
    상태가 ``PAYED`` 인데 ``claimStatus = CANCEL_REQUEST`` 인 건이 실재했다(수집 필터가
    PAYED 하나뿐이라 취소 요청 건도 그대로 수집된다). 그 값을 아무도 읽지 않아 화면에
    표시되지 않았고, 사람이 "주문 만들기"를 누르면 취소 건이 정상 주문이 됐다.

    ``detailed_reason`` 은 네이버의 취소·반품 상세 원문이다. 고객 사유뿐 아니라
    판매자가 고객에게 보낸 취소 안내도 포함하므로 작성 주체를 단정하지 않는다.
    코드값(``reason``)만 봐서는 취소가 "재결제하려고 무른 것"인지
    "안 사겠다는 것"인지 갈리지 않아, 지금까지 사람이 네이버를 따로 열어 확인했다.
    **둘을 합치지 않는다** — ``reason`` 은 집계·판정에 쓰는 코드고 ``detailed_reason`` 은
    사람이 읽는 문장이라 축이 다르다.

    Args:
        detail: 상품주문 상세 1건.

    Returns:
        ``{"status", "type", "reason", "requested_at", "label", "blocking", "phase",
        "detailed_reason"}``.
        클레임이 없으면 ``status``·``phase``·``detailed_reason`` 이 빈 문자열이고
        ``blocking`` 은 False.
    """
    order, product_order, _shipping = unwrap_detail(detail)
    blocks = _claim_blocks(detail)

    status = (_text(product_order.get("claimStatus"))
              or _first_text(blocks, "claimStatus")
              or _text(order.get("claimStatus")))
    upper = status.upper()
    return {
        "status": status,
        "type": _text(product_order.get("claimType")) or _first_text(blocks, "claimType"),
        "reason": _first_text(blocks, "cancelReason", "returnReason"),
        "requested_at": _first_text(blocks, "claimRequestDate"),
        "label": CLAIM_STATUS_LABELS.get(upper, status),
        "blocking": upper in BLOCKING_CLAIM_STATUSES,
        # 확정됐나 아직인가. 모르는 상태는 빈 문자열이고, 빈 문자열은 ``done`` 이 아니다.
        "phase": CLAIM_PHASES.get(upper, ""),
        # 취소·반품 상세 원문. ``reason`` 과 **같은 블록 규칙**(:func:`_claim_blocks`)을 쓰고,
        # 취소·반품 어느 이름으로 와도 잡는다. 없으면 빈 문자열(화면이 줄을 안 낸다).
        # 반품이 별도 블록으로 오면 예전 규칙(``cancel`` 만 보던 시절)에서는 이 값이 영영
        # 빈 문자열이었다 — 배송메모와 같은 모양의 조용한 유실이다(T8-S0).
        "detailed_reason": _first_text(blocks, "cancelDetailedReason", "returnDetailedReason"),
    }


def extract_claim_holdback(detail: Any) -> dict:
    """반품 **보류**(``holdbackStatus``)와 **반품 배송비 귀책**(``claimDeliveryFeePayMethod``)
    을 뽑는다 — 관측용(화면 없음).

    이 두 값은 반품 **승인** 분기의 입력이다: 보류가 걸려 있으면 승인 결과가 달라지고,
    배송비를 누가 무는지에 따라 돈의 방향이 갈린다. 그런데 스테이징 실데이터 392행에
    이 두 값이 **0건**이라 우리는 진짜 반품의 모양을 본 적이 없다 — 어느 블록에 실려
    오는지조차 모른다.

    그래서 :func:`_claim_blocks` 의 블록 탐색 규약을 그대로 따라 훑고(``cancel`` →
    ``returnInfo``/``return``/``exchange`` → ``currentClaim``), 마지막으로 상품주문·주문
    본체까지 본 뒤 **없으면 ``None``** 을 준다. 값이 없다고 예외를 내면 실물 반품 1건이
    들어온 바로 그 스윕이 통째로 실패해 관측 기회 자체가 사라진다 — 이 함수의 존재
    이유를 스스로 부수는 셈이다.

    표시 축이 아니라 **기록 축**이라 :data:`RETURN_BLOCK_KEYS` 로 좁히지 않는다. 취소
    블록에 실려 온 보류도 그때 우리가 본 사실 그대로 남겨야 나중에 모양을 읽을 수 있다.

    **그래서 값이 어느 블록에서 나왔는지도 함께 준다**(``*_block``). 좁히지 않은 대가로
    ``cancel`` 블록 값이 반품 보류처럼 보일 수 있는데(:data:`RETURN_BLOCK_KEYS` 가
    갈라져 나온 바로 그 누출), 출처 이름을 안 남기면 사후에 구분할 방법이 없다. 게다가
    "어느 블록에 실려 오는지 모른다"가 이 함수의 관측 목표라 **출처가 곧 답**이다.

    Args:
        detail: 상품주문 상세 1건(dict 가 아니면 전부 ``None``).

    Returns:
        ``{"holdback_status", "holdback_block", "fee_pay_method", "fee_block"}`` —
        값은 찾은 원문 문자열, 출처는 블록 이름(``cancel``·``returnInfo``·
        ``productOrder`` 등). 못 찾으면 둘 다 ``None``.
    """
    order, product_order, _shipping = unwrap_detail(detail)
    named: list[tuple[str, dict]] = []
    if isinstance(detail, dict):
        current = detail.get("currentClaim")
        for prefix, holder in (("", detail),
                               ("currentClaim.", current if isinstance(current, dict) else {})):
            for key in CLAIM_BLOCK_KEYS:
                block = holder.get(key) if isinstance(holder, dict) else None
                if isinstance(block, dict) and block:
                    named.append((prefix + key, block))
        if isinstance(detail.get("currentClaim"), dict) and detail["currentClaim"]:
            named.append(("currentClaim", detail["currentClaim"]))
    named += [("productOrder", product_order or {}), ("order", order or {})]

    def _pick(field: str) -> tuple[Optional[str], Optional[str]]:
        """``named`` 를 우선순위 순으로 훑어 (값, 출처 블록 이름)을 준다."""
        for name, block in named:
            text = _text(block.get(field))
            if text:
                return text, name
        return None, None

    holdback_status, holdback_block = _pick("holdbackStatus")
    fee_pay_method, fee_block = _pick("claimDeliveryFeePayMethod")
    return {
        "holdback_status": holdback_status,
        "holdback_block": holdback_block,
        "fee_pay_method": fee_pay_method,
        "fee_block": fee_block,
    }
