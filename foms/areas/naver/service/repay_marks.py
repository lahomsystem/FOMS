"""다시 결제할 예정 · 다시 결제 끝 표시를 주문에 적고 읽는다."""

from __future__ import annotations

import logging

import copy
from typing import Any, Optional

from sqlalchemy import func
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.claim_blocks import CLAIM_BLOCK_KEYS, MONEY_BACK_CLAIM_KINDS, RETURN_BLOCK_KEYS
from foms.areas.naver.service.claim_phase import (
    CLAIM_PHASE_DONE,
    CLAIM_PHASE_PROGRESS,
    CLAIM_PHASE_REQUESTED,
    claim_kind,
    extract_claim,
)
from foms.services.datetime_kst import now_kst
from foms.services.orders.erp_policy_constants import STAGE_LABELS
from models import ExternalOrderLink

logger = logging.getLogger(__name__)

#: 유령 모집단에 넣는 단계. ``rejected``(거부·철회)는 주문이 살아 있다는 뜻이라 뺀다.
GHOST_CLAIM_PHASES = (CLAIM_PHASE_DONE, CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS)

#: 유령 모집단에 넣는 **종류**. 단계만 보면 ``EXCHANGE_DONE`` 이 확정 취소와 같은 칸에
#: 들어가 살아 있는 주문에 폐기 버튼이 열린다(R-2, 2026-08-28). 이 모듈 docstring 이
#: 모집단을 "취소·반품"이라 적어 놓고 코드는 종류를 안 본 자리다.
GHOST_CLAIM_KINDS = MONEY_BACK_CLAIM_KINDS

#: 띠에서 펼쳐 보여줄 최대 건수. 더 많으면 사람이 못 훑는다(수는 배지가 말한다).
GHOST_LIST_LIMIT = 20

#: 부분 취소 띠(:func:`find_partial_claim_orders`)가 세는 단계 — **확정 전**만.
#: 확정된 부분 취소는 재결제로 이미 정리된 정상 모양이 대부분이다(운영 실조회 2026-09-21:
#: 죽은 집 + 살아 있는 집이 공존하는 주문 24건 중 확정 전은 1건). 나머지의 정리는 옛 주문
#: 정리 띠(``order_candidates.pending_origin_cleanup``)가 이미 말한다 — 같은 사실을 두 띠가
#: 외치면 둘 다 안 읽힌다.
PARTIAL_PENDING_PHASES = (CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS)

#: 부분 취소 띠의 펼침 상한 — 유령 띠와 같은 수로 둔다(두 띠가 다른 규칙이면 헷갈린다).
PARTIAL_LIST_LIMIT = GHOST_LIST_LIMIT

#: `취소 처리`(soft delete) 를 **사유 없이** 바로 열어 주는 진행 단계.
#:
#: 실측 이후 단계는 방문 기록·치수가 붙어 있어 접으면 그 이력이 화면에서 사라진다.
#: 그래서 예전에는 이 목록 **밖이면 아예 못 접게** 막았는데, 그러면 결제가 확정 취소된
#: 죽은 주문이 실측·도면 대시보드에 영원히 남는다(#5088 이 그 사례다). 재결제 짝이
#: 없으면 승계할 곳도 없다.
#:
#: **사용자 결정 2026-09-02**: 단계 제한을 없애되, 이 목록 밖은 **관리자가 사유 문장을
#: 적어야** 접힌다. 휴지통은 복구되므로 잃는 것은 없고, 남는 것은 "왜 접었나"다.
DISCARDABLE_STATUSES = ("RECEIVED",)

#: 사람이 손으로 켜는 **재결제 예정** 표시가 사는 ``structured_data`` 키.
#:
#: 왜 사람이 켜는가: :func:`find_repay_candidate_links` 는 **이미 네이버 큐에 들어온 집**만
#: 짝으로 찾는다. 아직 결제가 안 들어온 건은 구조적으로 `짝 없음` 이라, 고객이 다시 결제하기로
#: 했다는 사실은 시스템이 알 수 없다 — 담당자만 안다(사용자 결정 2026-09-14).
REPAY_EXPECTED_SD_KEY = "naver_repay_expected"

#: 표시에 붙이는 메모 한 줄의 최대 길이.
REPAY_EXPECTED_NOTE_MAX = 200

#: 표시가 켜져 있을 때 화면에 나가는 **잠금 사유**.
#: 마침표를 찍지 않는다 — pane 템플릿이 ``{{ ghost_discard.discard_block }}.`` 로 붙인다
#: (다른 갈래와 같은 규칙).
REPAY_EXPECTED_BLOCK_TEXT = "재결제 예정으로 표시돼 있습니다 — 결제가 들어오면 저절로 풀립니다"

#: 재결제를 **사람이 손으로 끝냈다**는 기록이 사는 ``structured_data`` 키 (2026-10-01).
#:
#: 네이버 취소 뒤 회사 계좌로 직접 받은 주문은 재결제가 네이버 큐에 영영 안 들어온다 —
#: '재결제 예정' 표시가 저절로 풀릴 날이 없어 띠에 영원히 남았다(#5374). 사용자 결정
#: 2026-10-01: 재결제 예정 표시를 **거친 주문만** 사람이 메모(필수)를 적고 끝낸다. 끝낸
#: 주문은 띠 모집단에서 빠지고, pane 에 기록과 되돌리기가 남는다.
REPAY_SETTLED_SD_KEY = "naver_repay_settled"

#: 유령 스캔의 축소 스냅샷이 남기는 **클레임 블록 키**. 손으로 적지 않고
#: :mod:`mapping` 에서 파생한다 — 블록 이름이 늘 때 여기만 옛 목록으로 남으면 얇은 경로가
#: "클레임 없음" 으로 갈린다(R-7 이 정확히 그 사고였다: `claimStatus` 가 top-level
#: `return` 에만 실려 오는 반품에서 얇은 경로와 두꺼운 경로의 판정이 달라졌다).
GHOST_PROJECTION_BLOCK_KEYS = tuple(dict.fromkeys(
    tuple(CLAIM_BLOCK_KEYS) + tuple(RETURN_BLOCK_KEYS) + ("currentClaim", "beforeClaim")))


def _ghost_snapshot_projection(session):
    """유령 스캔이 읽는 경로만 담은 **축소 스냅샷** SQL 식.

    :func:`find_ghost_orders` 는 주문에 붙은 링크를 **전부** 읽는다. 그런데 판정이 보는 것은
    클레임 블록과 결제 금액뿐이고, 나머지(제품명·옵션·주소·배송 이력)는 한 술어도 읽지 않는다.
    2026-09-13 운영 실측: 그 전량이 **1,958KB**, 축소하면 **290KB** 로 줄고 조회 시간이
    788ms → 167ms 가 됐다(같은 연결·같은 489행). 파이썬 판정 자체는 어느 쪽이든 2ms 다 —
    비용은 파싱이 아니라 **읽어 오는 양**이다.

    판정 함수는 한 줄도 갈라지지 않는다. 축소 문서를 ``raw_snapshot`` 자리에 그대로 넣으므로
    :func:`_claim_of` 와 :func:`_fold_link` 가 같은 경로를 읽는다 — 술어가 아니라 **입력만**
    얇게 한다(같은 규율의 선례가 `naver_ingest._snapshot_projection` 이다).

    ``COALESCE`` 는 ``unwrap_detail`` 의 평평한 응답 폴백을 옮긴 것이다(``productOrder`` 가
    dict 가 아니면 최상위에서 찾는다).

    Args:
        session: 요청 스코프 DB 세션(방언 판정용).

    Returns:
        SQL 식. PostgreSQL 이 아니면 ``raw_snapshot`` 컬럼 그대로 — 결과는 같고 비용만
        옛 값이다(SQLite 테스트 레인 보호).
    """

    bind = session.get_bind()
    if getattr(getattr(bind, "dialect", None), "name", "") != "postgresql":
        return ExternalOrderLink.raw_snapshot
    raw = ExternalOrderLink.raw_snapshot
    return func.jsonb_build_object(
        "order", func.jsonb_build_object("claimStatus", raw["order"]["claimStatus"]),
        "productOrder", func.jsonb_build_object(
            "claimStatus", func.coalesce(raw["productOrder"]["claimStatus"],
                                         raw["claimStatus"]),
            "claimType", func.coalesce(raw["productOrder"]["claimType"],
                                       raw["claimType"]),
            # 금액 축(`_fold_link` 의 `amount_total`). 표시 전용처럼 보이지만 띠 문장이
            # 이 합계를 말한다 — 빼면 얇은 경로의 금액이 항상 0 이 된다.
            # **COALESCE 를 쓰지 않는다**: `_fold_link` 는 `productOrder` 안만 보므로,
            # 최상위 폴백을 넣으면 평평한 응답에서 얇은 경로가 두꺼운 경로보다 큰 금액을
            # 낸다(계약 테스트가 이 차이를 잡았다). 여기서는 동치가 먼저다.
            "totalPaymentAmount", raw["productOrder"]["totalPaymentAmount"]),
        *[arg for key in GHOST_PROJECTION_BLOCK_KEYS for arg in (key, raw[key])],
    )


def _claim_of(snapshot: Any) -> tuple[str, str, str]:
    """상품주문 스냅샷의 클레임 **상태·단계·종류**.

    판정 규칙은 :func:`mapping.extract_claim` 한 곳에만 둔다 — 예전에는 이 파일이
    "비어 있지 않은가"를 따로 판정해 SSOT 밖에 술어가 한 벌 더 있었다(2026-08-28).

    Args:
        snapshot: ``ExternalOrderLink.raw_snapshot``.

    Returns:
        ``(상태 원문, 단계, 종류)``. 클레임이 없으면 전부 빈 문자열. 모르는 상태면 단계가 빈
        문자열이고, **빈 단계는 ``done`` 이 아니다**(모르면 폐기 버튼을 열지 않는다).
        종류도 같은 규율이다 — 모르는 종류는 모집단에 넣지 않는다.
    """
    if not isinstance(snapshot, dict) or not snapshot:
        return "", "", ""
    try:
        claim = extract_claim(snapshot)
    except (ValueError, TypeError, AttributeError) as exc:  # 목록 보조라 흐름을 막지 않는다
        logger.warning("[NAVER] 유령 판정 클레임 추출 실패: %s", exc)
        return "", "", ""
    return (str(claim.get("status") or "").strip(), str(claim.get("phase") or ""),
            claim_kind(claim))


def stage_label(status: Any) -> str:
    """진행 단계 코드를 **사람이 읽는 한글**로 (:data:`STAGE_LABELS` 가 정본).

    화면과 라우트 오류 문장이 ``MEASURE`` 같은 enum 을 그대로 찍어 왔다. 담당자에게
    그 낱말은 코드지 단계가 아니다 — 사용자 결정 2026-09-04.

    Args:
        status: ``Order.status``.

    Returns:
        한글 라벨. 모르는 코드는 원문 그대로(빈 값이면 빈 문자열).
    """
    text = str(status or "")
    return STAGE_LABELS.get(text, text)


def read_repay_expected(order) -> Optional[dict[str, Any]]:
    """재결제 예정 표시 — 있으면 ``{"at","by","by_name","note"}`` dict, 없으면 ``None``.

    ``structured_data`` 가 dict 가 아니거나 값이 dict 가 아니면 ``None`` 이다.
    **모르면 없는 것으로 읽는다** — 모양이 깨진 값이 휴지통을 잠그면 화면에서 푸는 길이
    없어진다(표시를 푸는 버튼도 이 값으로 그려지기 때문이다).

    Args:
        order: ERP 주문 ORM 인스턴스.

    Returns:
        표시 dict 또는 ``None``.
    """
    data = getattr(order, "structured_data", None)
    if not isinstance(data, dict):
        return None
    mark = data.get(REPAY_EXPECTED_SD_KEY)
    return mark if isinstance(mark, dict) else None


def set_repay_expected(order, *, actor_user_id: int, actor_name: str = "",
                       note: str = "") -> dict[str, Any]:
    """재결제 예정 표시를 켠다 — 제자리 수정, **커밋은 호출자**.

    ``at`` 은 ISO 가 아니라 **KST 표시 문자열**(``"YYYY-MM-DD HH:MM"``)이다. 화면이 아무
    변환 없이 그대로 찍는다 — ISO naive 로 두면 시각 표시 함수가 그 값을 UTC 로 읽어
    9시간이 밀린다.

    Args:
        order: ERP 주문 ORM 인스턴스.
        actor_user_id: 표시한 사람의 사용자 id.
        actor_name: 표시한 사람의 이름(화면에 그대로 나간다).
        note: 메모 한 줄. 앞뒤 공백을 떼고 :data:`REPAY_EXPECTED_NOTE_MAX` 로 자른다.

    Returns:
        저장한 표시 dict 그대로.
    """
    mark = {
        "at": now_kst().strftime("%Y-%m-%d %H:%M"),
        "by": int(actor_user_id),
        "by_name": str(actor_name or ""),
        "note": str(note or "").strip()[:REPAY_EXPECTED_NOTE_MAX],
    }
    data = copy.deepcopy(order.structured_data or {})
    data[REPAY_EXPECTED_SD_KEY] = mark
    order.structured_data = data
    flag_modified(order, "structured_data")
    return mark


def clear_repay_expected(order) -> bool:
    """재결제 예정 표시를 지운다 — 지울 게 있었으면 ``True``.

    해제는 **키 삭제**다(빈 dict 를 남기지 않는다) — 화면과 라우트가 ``if sd.get(키)``
    한 비트로 읽는다.

    지울 게 없으면 **deepcopy 도 flag_modified 도 하지 않는다**: ``structured_data`` 는
    TOAST 에 사는 값이라 건드리는 것만으로 쓰기 비용이 든다. 자동 해제 지점이 부르는
    함수라 아무 일도 안 하는 호출이 압도적으로 많다.

    Args:
        order: ERP 주문 ORM 인스턴스.

    Returns:
        지웠으면 ``True``, 표시가 없었으면 ``False``(호출이 무해하다).
    """
    data = getattr(order, "structured_data", None)
    if not isinstance(data, dict) or REPAY_EXPECTED_SD_KEY not in data:
        return False
    new = copy.deepcopy(data)
    new.pop(REPAY_EXPECTED_SD_KEY, None)
    order.structured_data = new
    flag_modified(order, "structured_data")
    return True


def read_repay_settled(order) -> Optional[dict[str, Any]]:
    """손으로 끝낸 재결제 기록 — 있으면 ``{"at","by","by_name","note"}`` dict, 없으면 ``None``.

    :func:`read_repay_expected` 와 같은 규칙으로 **모르면 없는 것으로 읽는다** — 깨진 값이
    행을 띠에서 숨기면 되돌리는 길이 없어진다.

    Args:
        order: ERP 주문 ORM 인스턴스.

    Returns:
        기록 dict 또는 ``None``.
    """
    data = getattr(order, "structured_data", None)
    if not isinstance(data, dict):
        return None
    mark = data.get(REPAY_SETTLED_SD_KEY)
    return mark if isinstance(mark, dict) else None


def set_repay_settled(order, *, actor_user_id: int, actor_name: str = "",
                      note: str) -> dict[str, Any]:
    """재결제를 손으로 끝냈다고 기록한다 — 제자리 수정, **커밋은 호출자**.

    '재결제 예정' 표시는 **지우지 않는다** — 되돌리면 그 표시로 띠에 다시 서야 한다.
    ``at`` 은 :func:`set_repay_expected` 와 같은 KST 표시 문자열이다.

    Args:
        order: ERP 주문 ORM 인스턴스.
        actor_user_id: 끝낸 사람의 사용자 id.
        actor_name: 끝낸 사람의 이름(화면에 그대로 나간다).
        note: 메모 한 줄(예: 계좌 입금일·입금자). 앞뒤 공백을 떼고
            :data:`REPAY_EXPECTED_NOTE_MAX` 로 자른다. 비었는지는 호출자가 막는다.

    Returns:
        저장한 기록 dict 그대로.
    """
    mark = {
        "at": now_kst().strftime("%Y-%m-%d %H:%M"),
        "by": int(actor_user_id),
        "by_name": str(actor_name or ""),
        "note": str(note or "").strip()[:REPAY_EXPECTED_NOTE_MAX],
    }
    data = copy.deepcopy(order.structured_data or {})
    data[REPAY_SETTLED_SD_KEY] = mark
    order.structured_data = data
    flag_modified(order, "structured_data")
    return mark


def clear_repay_settled(order) -> bool:
    """손으로 끝낸 기록을 지운다 — 지울 게 있었으면 ``True``.

    :func:`clear_repay_expected` 와 같이 지울 게 없으면 ``structured_data`` 를 건드리지 않는다.

    Args:
        order: ERP 주문 ORM 인스턴스.

    Returns:
        지웠으면 ``True``, 기록이 없었으면 ``False``.
    """
    data = getattr(order, "structured_data", None)
    if not isinstance(data, dict) or REPAY_SETTLED_SD_KEY not in data:
        return False
    new = copy.deepcopy(data)
    new.pop(REPAY_SETTLED_SD_KEY, None)
    order.structured_data = new
    flag_modified(order, "structured_data")
    return True
