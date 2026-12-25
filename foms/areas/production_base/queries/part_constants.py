"""생산 파트를 가질 수 있는 팀인지 판정한다."""

from __future__ import annotations

from typing import Optional

from foms.areas.production_base.schemas.part_constants import PRODUCTION_PART_TEAMS
from foms.services.orders.order_mutation_policy import team_has_capability


def team_can_hold_production_part(team: Optional[str]) -> bool:
    """생산 파트를 가질 수 있는 팀(생산팀)인지."""
    return team_has_capability(team, PRODUCTION_PART_TEAMS)
