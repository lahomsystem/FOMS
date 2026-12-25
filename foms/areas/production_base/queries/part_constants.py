"""part_constants.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Optional

from foms.areas.production_base.schemas.part_constants import PRODUCTION_PART_TEAMS
from foms.services.orders.order_mutation_policy import team_has_capability


def team_can_hold_production_part(team: Optional[str]) -> bool:
    """팀이 생산 파트를 가질 수 있는지(생산팀).

    Args:
        team: 사용자 팀 글.

    Returns:
        생산팀(능력 PRODUCTION)이면 True.
    """
    return team_has_capability(team, PRODUCTION_PART_TEAMS)
