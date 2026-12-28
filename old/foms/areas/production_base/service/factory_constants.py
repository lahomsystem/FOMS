"""공장 번호와 이름, 생산팀 계정의 공장을 정하는 규칙."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.production_base.queries.part_constants import (
    team_can_hold_production_part,
)
from foms.areas.production_base.schemas.factory_constants import FACTORY_1

FACTORY_2 = 2

#: 공장 번호(화면 순서).
FACTORIES: tuple[int, ...] = (FACTORY_1, FACTORY_2)

#: 계정이나 도면에 공장이 비었을 때의 공장.
DEFAULT_FACTORY = FACTORY_1
FACTORY_LABELS: dict[int, str] = {FACTORY_1: "1공장", FACTORY_2: "2공장"}


def normalize_factory(raw: Any) -> Optional[int]:
    """받은 값(1 · 2 · "1" · "2")을 공장 번호로 바꾼다. 비었으면 None.

    Raises:
        ValueError: 비어 있지 않은데 1 · 2 가 아닐 때(불린 포함).
    """
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    if isinstance(raw, bool):
        raise ValueError("알 수 없는 공장이에요.")
    try:
        value = int(str(raw).strip())
    except ValueError:
        raise ValueError("알 수 없는 공장이에요.") from None
    if value not in FACTORIES:
        raise ValueError("알 수 없는 공장이에요.")
    return value


def production_factory_for_team(team: Optional[str], factory: Optional[int]) -> Optional[int]:
    """저장할 계정 공장. 생산팀이고 2공장이면 2, 그 밖은 None(1공장으로 읽는다)."""
    return FACTORY_2 if factory == FACTORY_2 and team_can_hold_production_part(team) else None


def stored_production_factory(user: Any) -> int:
    """계정에 적힌 공장(감사 기록용 — 팀은 보지 않는다). 비었거나 모르는 값은 1공장."""
    return FACTORY_2 if getattr(user, "production_factory", None) == FACTORY_2 else FACTORY_1


def account_production_factory(user: Any) -> Optional[int]:
    """생산팀 계정의 공장(1 · 2). 생산팀이 아니면 None. 관리자가 두 공장을 보는 규칙은 ``part_access`` 에 있다."""
    if user is None or not team_can_hold_production_part(getattr(user, "team", None)):
        return None
    return stored_production_factory(user)


def factory_label(factory: Any) -> str:
    """공장 번호를 "1공장" · "2공장" 으로. 모르는 값은 1공장."""
    return FACTORY_LABELS.get(factory, FACTORY_LABELS[DEFAULT_FACTORY])
