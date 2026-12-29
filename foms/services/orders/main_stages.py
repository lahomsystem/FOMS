"""주문이 지나가는 여덟 단계의 코드와 차례.

단계를 읽는 파일이 모두 쓰므로, 여기서는 단계 이름표 말고 다른 파일을 가져다 쓰지 않는다.
"""

from __future__ import annotations

from typing import Any, Optional

from foms.services.orders.erp_policy_constants import STAGE_NAME_TO_CODE

__all__ = ["MAIN_PIPELINE_CODES", "STAGE_FORWARD_RANK", "normalize_main_stage"]

# 메인 파이프라인만 (AS_*/DELETED/레거시 제외). structured PUT 가드와 동일.
STAGE_FORWARD_RANK: dict[str, int] = {
    "RECEIVED": 0,
    "주문접수": 0,
    "MEASURE": 1,
    "실측": 1,
    "DRAWING": 2,
    "도면": 2,
    "CONFIRM": 3,
    "고객컨펌": 3,
    "PRODUCTION": 4,
    "생산": 4,
    "CONSTRUCTION": 5,
    "시공": 5,
    "CS": 6,
    "COMPLETED": 7,
    "완료": 7,
}

MAIN_PIPELINE_CODES: tuple[str, ...] = (
    "RECEIVED",
    "MEASURE",
    "DRAWING",
    "CONFIRM",
    "PRODUCTION",
    "CONSTRUCTION",
    "CS",
    "COMPLETED",
)


def normalize_main_stage(raw: Any) -> Optional[str]:
    """메인 파이프라인 코드로 정규화. 불가하면 None."""
    text = str(raw or "").strip()
    if not text:
        return None
    if text in MAIN_PIPELINE_CODES:
        return text
    mapped = STAGE_NAME_TO_CODE.get(text)
    if mapped in MAIN_PIPELINE_CODES:
        return mapped
    if text in STAGE_FORWARD_RANK:
        # 한글 라벨 키 → 코드
        for code in MAIN_PIPELINE_CODES:
            if STAGE_FORWARD_RANK.get(code) == STAGE_FORWARD_RANK[text]:
                return code
    return None
