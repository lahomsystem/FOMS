"""생산 파트를 가질 수 있는 팀."""

from __future__ import annotations

#: 파트를 가질 수 있는 팀의 능력 이름. 별칭 팀은 ``team_has_capability`` 가 함께 판정한다.
PRODUCTION_PART_TEAMS: tuple[str, ...] = ("PRODUCTION",)
