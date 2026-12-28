"""설치 시공비 — 제품 이름 · 높이로 분류 찾기 · 날짜에 맞는 단가 찾기(설계서 §5.1.3 · §5.2.2 · §5.10 '첫 분류표 초안').

분류 규칙은 '이름에 이 글자가 들어 있으면 이 분류'의 목록이고, 위에서부터 먼저 맞는 규칙이 이긴다. 견줄 때는 빈칸을 모두
빼고 영문은 소문자로 맞춘다('몰딩여닫이' · '몰딩 여닫이'가 같은 이름).

이름으로 찾은 분류에 높이 규칙(:data:`DEFAULT_HEIGHT_RULES`, 2026-12-10 사장님 "이름+높이도 추가")을 한 번 더 댄다 —
붙박이장인데 높이가 1500 이하면 하프장. 높이를 모르면 이름 결과 그대로('높이 조건 없음').

설정에 규칙이 없을 때 쓰는 처음 규칙은 :data:`DEFAULT_CATEGORY_RULES`(1-0 첫 분류표 초안 그대로, 사장님이 설정 창에서 고치신다).
'시공비 아님'(철거비 · 운임 · 배송비처럼 품목 칸에 적힌 비용 줄)은 0원으로 두고 확인 필요로 보낸다.
순수 함수만 둔다(DB · Flask 없음).
"""
from __future__ import annotations

import re
from typing import Any, Iterable, Mapping, Optional

__all__ = [
    "CATEGORY_NOT_INSTALL",
    "DEFAULT_CATEGORY_RULES",
    "DEFAULT_HEIGHT_RULES",
    "HEIGHT_MAX_MM",
    "find_category",
    "height_category",
    "is_cost_item",
    "match_key",
    "price_version",
    "unit_price",
]

#: '시공비 아님' 분류 — 0원 · 확인 필요(정본 §2 "0원, 확인 필요로").
CATEGORY_NOT_INSTALL = "시공비 아님"

#: 첫 분류표 초안(§5.10, 차례가 곧 먼저 맞는 차례). 하부장은 하프장이다(정본 §2 12-09 답).
DEFAULT_CATEGORY_RULES: tuple[dict[str, str], ...] = tuple(
    {"contains": contains, "category": category}
    for contains, category in (
        ("냉장고장리폼", "냉장고장 리폼"),
        ("공틀도어교체", "도어 교체"),   # 공틀 문짝만 바꾸는 일은 공틀도어 값이 아니다(12-14)
        ("공틀도어만", "도어 교체"),
        ("공틀", "공틀도어"),
        ("이전", "이전 시공"),
        ("철거", CATEGORY_NOT_INSTALL),
        ("운임", CATEGORY_NOT_INSTALL),
        ("배송비", CATEGORY_NOT_INSTALL),
        ("권역비", CATEGORY_NOT_INSTALL),
        ("실측비", CATEGORY_NOT_INSTALL),
        ("도어교체", "도어 교체"),
        ("도어만", "도어 교체"),
        ("워시타워", "주문가구"),
        ("냉장고", "냉장고장"),
        ("아일랜드", "아일랜드"),
        ("부엌", "부엌가구"),
        ("주방", "부엌가구"),
        ("싱크", "부엌가구"),
        ("하프", "하프장"),
        ("상부장", "상부장"),
        ("슬라이딩책장", "주문가구"),
        ("하부장", "하프장"),
        ("붙박이", "붙박이장"),
        ("여닫이", "붙박이장"),
        ("슬라이딩", "붙박이장"),
        ("ㄱ자", "붙박이장"),
        ("ㄷ자", "붙박이장"),
        ("책장", "붙박이장"),
        ("시스템", "붙박이장"),
        ("드레스", "붙박이장"),
        ("로라", "붙박이장"),
        ("아라", "붙박이장"),
        ("스와니", "붙박이장"),
        ("스윙", "붙박이장"),
        ("카이엔", "붙박이장"),
        ("적층", "주문가구"),
        ("월플렉스", "주문가구"),
        ("자녀방", "주문가구"),
        ("tv", "주문가구"),
        ("침대", "주문가구"),
        ("홈바", "주문가구"),
        ("홈카페", "주문가구"),
        ("벤치", "주문가구"),
        ("신발장", "주문가구"),
        ("현관장", "주문가구"),
        ("수납장", "주문가구"),
        ("베란다장", "주문가구"),
        ("화장대", "주문가구"),
        ("장", "주문가구"),
    )
)

#: 높이 규칙 처음 값 — 이름으로 ``from`` 분류가 나왔는데 높이(mm)가 ``max_height`` 이하면 ``to`` 분류로 센다.
#: 단가가 아니라 분류를 가르는 기준이라 코드에 둔다(설정 ``height_rules`` 가 있으면 그것을 쓴다).
DEFAULT_HEIGHT_RULES: tuple[dict[str, Any], ...] = ({"from": "붙박이장", "to": "하프장", "max_height": 1500},)
#: 높이 규칙 기준으로 받는 가장 큰 값(mm).
HEIGHT_MAX_MM = 5000

# 단가 숫자는 코드에 두지 않는다(저장소 공개, §5.2.1). 단가는 늘 설정의 ``price_versions[].rates`` 에서 읽는다.

_SPACE_RE = re.compile(r"[\s()\[\]]+")


def match_key(text: Any) -> str:
    """견줄 열쇠 — 빈칸 · 괄호를 모두 빼고 소문자로('냉장고장 (리폼)' = '냉장고장리폼', 12-14)."""
    return _SPACE_RE.sub("", str(text or "")).lower()


def find_category(name: Any, rules: Optional[Iterable[Mapping[str, Any]]] = None) -> Optional[str]:
    """제품 이름에 맞는 분류(위 규칙이 먼저). 맞는 규칙이 없으면 None.

    ``rules`` 를 안 넘기면(None) 처음 규칙표를 쓴다. 빈 목록을 넘기면 아무것도 맞지 않는다.
    """
    key = match_key(name)
    if not key:
        return None
    for rule in DEFAULT_CATEGORY_RULES if rules is None else rules:
        if not isinstance(rule, Mapping):
            continue
        needle = match_key(rule.get("contains"))
        category = str(rule.get("category") or "").strip()
        if needle and category and needle in key:
            return category
    return None


def is_cost_item(name: Any, rules: Optional[Iterable[Mapping[str, Any]]] = None) -> bool:
    """운임 · 배송비 · 철거비처럼 시공이 아니라 비용을 적은 품목인가."""
    return find_category(name, rules) == CATEGORY_NOT_INSTALL


def height_category(category: Optional[str], height_mm: Optional[int],
                    rules: Optional[Iterable[Mapping[str, Any]]] = None) -> Optional[str]:
    """이름으로 찾은 분류에 높이 규칙을 댄다. ``from`` 이 같고 높이가 ``max_height`` 이하인 첫 규칙의 ``to``.

    높이를 모르면(None · 0 이하) 분류 그대로다. ``rules`` 를 안 넘기면(None) 처음 규칙을 쓰고, 빈 목록이면 아무것도 안 바꾼다.
    """
    if not category or height_mm is None or height_mm <= 0:
        return category
    for rule in DEFAULT_HEIGHT_RULES if rules is None else rules:
        if not isinstance(rule, Mapping) or str(rule.get("from") or "").strip() != category:
            continue
        limit, to = rule.get("max_height"), str(rule.get("to") or "").strip()
        if to and isinstance(limit, int) and not isinstance(limit, bool) and height_mm <= limit:
            return to
    return category


def price_version(config: Optional[Mapping[str, Any]], day: str) -> dict[str, Any]:
    """그날에 쓰는 단가 묶음 — 적용 시작일이 그날보다 늦지 않은 것 가운데 가장 늦은 것.

    맞는 버전이 없으면(설정이 비었거나 모든 버전이 그날보다 늦음) 빈 사전. 날짜는 'YYYY-MM-DD' 글로 견준다.
    """
    versions = config.get("price_versions") if isinstance(config, Mapping) else None
    best: Optional[Mapping[str, Any]] = None
    for version in versions if isinstance(versions, list) else []:
        if not isinstance(version, Mapping):
            continue
        start = str(version.get("effective_date") or "")[:10]
        if start and start <= day and (best is None or start >= str(best.get("effective_date"))[:10]):
            best = version
    return dict(best) if best is not None else {}


def unit_price(config: Optional[Mapping[str, Any]], category: Optional[str], day: str) -> Optional[int]:
    """그날 그 분류의 1자 단가(원). 분류가 없거나 단가표에 없으면 None."""
    if not category:
        return None
    rates = price_version(config, day).get("rates")
    if not isinstance(rates, Mapping) or rates.get(category) is None:
        return None
    return int(rates[category])
