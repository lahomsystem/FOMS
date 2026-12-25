"""코드에 박혀 있던 규칙 값 넷을 설정으로."""

from __future__ import annotations

import logging
from typing import Any, Mapping, Optional

from foms.areas.assistant.service.image.rules import WALL_SIDE_MM
from foms.areas.assistant.service.quote.rules import HINGE_HALF_MM, HINGE_MIN_MM, QuoteLimits, SLIDE_MIN_MM
from foms.areas.assistant.service.settings import check_value
from foms.areas.assistant.service.settings_field import Field, KIND_INT
from models import SystemSetting  # noqa: FOMS1 — 늘 새로 읽고 값이 dict 가 아니면 경고해야 하는데 core 함수는 그것을 빈 dict 로 바꾼다

logger = logging.getLogger("foms.services.cs_agent.rule_settings")

__all__ = [
    "DIMENSION_FIELDS", "DIMENSION_RULES_KEY", "KNOWN_FIELDS", "QUOTE_FIELDS", "QUOTE_RULES_KEY", "limits_from",
    "quote_limits", "rule_values", "wall_side_from", "wall_side_mm",
]
QUOTE_RULES_KEY, DIMENSION_RULES_KEY = "cs_quote_rules", "drawing_dimension_rules"
_GROUP_QUOTE, _GROUP_DRAWING = "견적 규칙(라홈 규격)", "그림 읽기 치수"  # noqa: FOMS1 — 설정 화면에 보이는 묶음 이름

QUOTE_FIELDS: tuple[Field, ...] = (
    Field("hinge_min_mm", "여닫이 최소 가로", KIND_INT, HINGE_MIN_MM, _GROUP_QUOTE, low=300, high=10_000, unit="mm"),
    Field("slide_min_mm", "슬라이딩 최소 가로", KIND_INT, SLIDE_MIN_MM, _GROUP_QUOTE, low=300, high=10_000, unit="mm"),
    Field("hinge_half_mm", "여닫이 반통 기준", KIND_INT, HINGE_HALF_MM, _GROUP_QUOTE, low=100, high=10_000, unit="mm"),
)

DIMENSION_FIELDS: tuple[Field, ...] = (
    Field("wall_side_mm", "벽 쪽마다 빼는 값", KIND_INT, WALL_SIDE_MM, _GROUP_DRAWING, low=0, high=1_000, unit="mm"),
)

#: 설정 키 → 칸 이름 → 처음 값. 줄이 없어도 처음 값이 있는 칸이라 brain 의 ``setting:<키>#<칸>`` 가리킴은 실재로 본다
#: (:mod:`foms.services.brain.external`).
KNOWN_FIELDS: dict[str, dict[str, Any]] = {
    QUOTE_RULES_KEY: {f.name: f.default for f in QUOTE_FIELDS},
    DIMENSION_RULES_KEY: {f.name: f.default for f in DIMENSION_FIELDS},
}


def rule_values(stored: Any, fields: tuple[Field, ...]) -> tuple[dict[str, Any], list[str]]:
    """저장 값 → (칸마다 쓰는 값, 처음 값으로 둔 칸 가운데 값이 있었는데 틀린 칸). 줄이 없으면(``None``) 모두 처음 값(틀림 0).

    순수 함수 — 칸 검사는 관리 패널과 같은 :func:`.settings.check_value`."""
    source = stored if isinstance(stored, Mapping) else {}
    broken = stored is not None and not isinstance(stored, Mapping)
    values, wrong = {}, []
    for field in fields:
        present = field.name in source
        ok, value = check_value(field, source[field.name]) if present else (False, None)
        values[field.name] = value if ok else field.default
        if (present and not ok) or broken:
            wrong.append(field.name)
    return values, wrong


def limits_from(stored: Any) -> QuoteLimits:
    """``cs_quote_rules`` 저장 값 → :class:`quote.rules.QuoteLimits`(순수). 반통 기준이 여닫이 최소보다 작지 않으면 둘 다 처음 값
    (1.5통 구간이 뒤집히지 않게)."""
    values, _wrong = rule_values(stored, QUOTE_FIELDS)
    if values["hinge_half_mm"] >= values["hinge_min_mm"]:
        values.update(hinge_half_mm=HINGE_HALF_MM, hinge_min_mm=HINGE_MIN_MM)
    return QuoteLimits(**values)


def wall_side_from(stored: Any) -> int:
    """``drawing_dimension_rules`` 저장 값 → 벽 쪽마다 빼는 값(순수)."""
    return int(rule_values(stored, DIMENSION_FIELDS)[0]["wall_side_mm"])


def _stored(session: Any, key: str) -> Optional[Any]:
    """설정 줄 값(없으면 ``None``) — 틀린 칸은 칸 이름만 경고."""
    row = session.get(SystemSetting, key, populate_existing=True)  # 매번 DB 에서 새로(저장하면 다음 차례부터)
    if row is None:
        return None
    fields = QUOTE_FIELDS if key == QUOTE_RULES_KEY else DIMENSION_FIELDS
    _values, wrong = rule_values(row.setting_value, fields)
    if wrong:
        logger.warning("[규칙 설정] 칸이 틀려 처음 값으로 둔다 key=%s fields=%s", key, ",".join(wrong))
    return row.setting_value


def quote_limits(session: Any) -> QuoteLimits:
    """견적 최소 길이 · 반통 기준(설정 → 없으면 코드 상수)."""
    return limits_from(_stored(session, QUOTE_RULES_KEY))


def wall_side_mm(session: Any) -> int:
    """그림 읽기 벽 쪽 값(설정 → 없으면 코드 상수)."""
    return wall_side_from(_stored(session, DIMENSION_RULES_KEY))
