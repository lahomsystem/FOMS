"""여러 상품주문의 클레임을 한 집의 한 가지 상태로 모은다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.claim_blocks import MONEY_BACK_CLAIM_KINDS
from foms.areas.naver.service.claim_phase import (
    CLAIM_PHASE_DONE,
    CLAIM_PHASE_PROGRESS,
    CLAIM_PHASE_REQUESTED,
    claim_kind,
)

#: 집계 코드의 화면 이름. 판단은 늘 코드로 하고 이 글자로 가르지 않는다.
CLAIM_CODE_LABELS = {
    "alive": "살아 있음",
    "partial": "일부 취소",
    "all_done": "전부 취소 완료",
    "all_pending": "전부 취소 요청 — 확정 전",
    "all_mixed": "전부 취소 — 확정 전 포함",
}

#: 같은 코드를 반품 집에서 부르는 이름. ``all_done`` 은 줄 이름과 같은 말('반품 완료')을 쓴다.
#: 두 화면이 다르게 부르면 다른 일로 읽힌다.
RETURN_CLAIM_CODE_LABELS = {
    "alive": "살아 있음",
    "partial": "일부 반품",
    "all_done": "반품 완료",
    "all_pending": "전부 반품 요청 — 확정 전",
    "all_mixed": "전부 반품 — 확정 전 포함",
}

#: 클레임 종류마다 쓰는 이름표. 돈이 되돌아가는 종류만 세므로 둘뿐이고, 모르는 종류는 취소 이름을 쓴다.
CLAIM_CODE_LABEL_SETS = {
    "CANCEL": CLAIM_CODE_LABELS,
    "RETURN": RETURN_CLAIM_CODE_LABELS,
}

#: ``(지금 집 코드, 후보 주문 코드)`` 마다 권할 관계.
#:
#: 지금 집은 집 열쇠로 묶은 집 하나이고, 후보 쪽은 그 주문에 붙은 네이버 줄 전체다. 재결제가
#: 이미 붙은 주문은 옛 집과 새 집이 섞여 ``partial`` 로 나온다.
#:
#: 여기 없는 쌍은 권하지 않는다. 일부만 취소됐거나 네이버가 아직 확정하지 않은 집은 사람이
#: 봐야 하고, 네이버 줄이 없는 주문(코드 ``""``)에 재결제를 권하면 고객 청구액이 바뀐다.
RELATION_BY_CLAIM_PAIR = {
    # 지금 집이 옛 결제다. 후보 쪽이 확정 전이면 정리 실행도 막히므로 권하지 않는다.
    ("all_done", "alive"): "REPAY",
    ("all_done", "all_done"): "REPAY",
    # 후보의 옛 결제가 취소됐다.
    ("alive", "all_done"): "REPAY",
    # 둘 다 살아 있으면 차액 결제다.
    ("alive", "alive"): "ADDON",
}


def recommended_relation(*, current_claim_code: str, candidate_claim_code: str) -> str:
    """후보 주문에 권할 관계(``REPAY`` · ``ADDON``). 권할 수 없으면 빈 글자.

    화면의 안내 글과 단추 강조가 모두 이 답을 쓴다.

    Args:
        current_claim_code: 붙이려는 집의 집계 코드.
        candidate_claim_code: 후보 주문에 붙은 네이버 줄 전체의 집계 코드. 붙은 줄이 없으면 빈 글자.
    """
    return RELATION_BY_CLAIM_PAIR.get(
        (str(current_claim_code or ""), str(candidate_claim_code or "")), "")


def claim_aggregate_code(*, done: int, pending: int, alive: int) -> str:
    """집 안의 상품주문 수를 코드 하나로 접는다. 집을 부르는 화면은 모두 이 함수를 쓴다.

    Args:
        done: 네이버가 확정한 취소 · 반품 수.
        pending: 요청했거나 처리 중인 수.
        alive: 클레임이 없거나 거부 · 철회돼 살아 있는 수.

    Returns:
        :data:`CLAIM_CODE_LABELS` 의 열쇠 하나.
    """
    if alive and (done or pending):
        return "partial"
    if not done and not pending:
        return "alive"
    if done and pending:
        return "all_mixed"
    if pending:
        return "all_pending"
    return "all_done"


def aggregate_claim(claims: list[dict[str, Any]]) -> dict[str, str]:
    """집 안의 클레임을 한 줄로 모은다.

    돈이 되돌아가는 종류(취소 · 반품)의 요청 · 처리 중 · 완료만 센다. 교환은 대체품을 보내야
    하는 살아 있는 주문이다.

    Args:
        claims: ``extract_claim`` 이 준 클레임 목록. ``phase`` 와 ``type`` 만 읽는다.

    Returns:
        ``{"claim_code", "claim_kind", "claim_label"}``. 취소와 반품이 섞이면 종류는 ``RETURN`` 이다.
        셀 것이 없으면 종류는 빈 글자, 코드는 ``alive`` 다.
    """

    done = pending = alive = 0
    kinds: set[str] = set()
    for claim in claims:
        phase = (claim or {}).get("phase") or ""
        kind = claim_kind(claim or {})
        counted = (phase in (CLAIM_PHASE_DONE, CLAIM_PHASE_REQUESTED, CLAIM_PHASE_PROGRESS)
                   and kind in MONEY_BACK_CLAIM_KINDS)
        if not counted:
            alive += 1
            continue
        kinds.add(kind)
        if phase == CLAIM_PHASE_DONE:
            done += 1
        else:
            pending += 1
    code = claim_aggregate_code(done=done, pending=pending, alive=alive)
    kind = "" if not kinds else ("RETURN" if "RETURN" in kinds else sorted(kinds)[0])
    labels = CLAIM_CODE_LABEL_SETS.get(kind, CLAIM_CODE_LABELS)
    return {"claim_code": code, "claim_kind": kind, "claim_label": labels[code]}
