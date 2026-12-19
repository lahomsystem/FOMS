"""제품 갈래 — 품목 이름(손으로 적은 글)을 큰 갈래로 묶는다(설계서 2026-12-17-production-materials §7-4, 사장님 12-19 답 "큰 갈래로 묶기").

자재 통계 화면(``/erp/production/materials/stats``)의 "제품별 1개당" 표 줄과 "평소보다 많이 쓴 주문"의 견줄 묶음이 이 갈래다.
품목 이름은 353가지로 제각각이라("몰딩 여닫이" · "몰딩여닫이") 띄어쓰기를 모두 빼고, 영문은 작은 글자로 바꾼 뒤 아래 차례표를 위에서부터
견준다. 먼저 맞는 갈래 하나로 정한다 — 차례가 곧 규칙이다(무몰딩 여닫이가 몰딩 여닫이보다, 몰딩 여닫이가 그냥 여닫이보다 앞).

쿼리 없음 · 순수 함수. 갈래 이름은 화면 글이라 영어 표(``lang_en/materials_stats.py``)에 같이 둔다.
"""

from __future__ import annotations

from typing import Any

#: 갈래를 못 정한 이름(차례표 어디에도 안 맞음).
FAMILY_OTHER = "그 밖"
#: 도면 장에 이은 품목이 없어 제품을 모르는 장(표 맨 아래 줄 · 많이 쓴 주문은 세지 않는다).
FAMILY_UNKNOWN = "제품 모름"

#: 갈래 차례표 — ``(갈래 이름, 맞춤 묶음들)``. 맞춤 묶음 하나는 **모두 들어 있어야** 맞는 낱말들이고, 묶음 가운데 하나만 맞으면 그 갈래다.
#: 낱말은 띄어쓰기를 뺀 꼴로 적는다(이름도 띄어쓰기를 빼고 견준다).
FAMILY_RULES: tuple[tuple[str, tuple[tuple[str, ...], ...]], ...] = (
    ("슬라이딩", (("슬라이딩",),)),
    ("무몰딩 여닫이", (("무몰딩", "여닫이"),)),
    ("몰딩 여닫이", (("몰딩", "여닫이"),)),
    ("여닫이 · 스윙", (("여닫이",), ("스윙",))),
    ("붙박이장", (("붙박이장",),)),
    ("부엌가구", (("부엌",), ("주방",), ("하부장",), ("상부장",), ("아일랜드",), ("홈바",))),
    ("신발장", (("신발장",), ("현관장",))),
    ("냉장고장", (("냉장고장",),)),
    ("수납장", (("수납장",),)),
    ("화장대 · 파우더장", (("화장대",), ("파우더장",))),
    ("월플렉스", (("월플렉스",),)),
    ("도어 교체", (("도어교체",), ("공틀도어",))),
)

#: 화면에 나올 수 있는 갈래 이름 전부(차례표 순서 + 그 밖 + 제품 모름).
FAMILY_NAMES: tuple[str, ...] = tuple(name for name, _groups in FAMILY_RULES) + (FAMILY_OTHER, FAMILY_UNKNOWN)


def squash(name: Any) -> str:
    """견줄 꼴 — 띄어쓰기(모든 빈칸 글자)를 빼고 영문은 작은 글자로."""
    return "".join(str(name or "").split()).lower()


def family_of(name: Any) -> str:
    """품목 이름 하나의 갈래.

    Args:
        name: 품목 이름(손으로 적은 글). 빈 글 · None 이면 제품 모름.

    Returns:
        :data:`FAMILY_NAMES` 가운데 하나.
    """
    key = squash(name)
    if not key:
        return FAMILY_UNKNOWN
    for family, groups in FAMILY_RULES:
        if any(all(word in key for word in group) for group in groups):
            return family
    return FAMILY_OTHER


__all__ = ["FAMILY_NAMES", "FAMILY_OTHER", "FAMILY_RULES", "FAMILY_UNKNOWN", "family_of", "squash"]
