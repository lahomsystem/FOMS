"""패킹 권한에 쓰는 팀 이름과 거절 글."""

from __future__ import annotations

#: 두 공장 줄을 모두 체크하는 팀.
PACKING_WRITE_TEAMS: tuple[str, ...] = ("CONSTRUCTION",)

#: 목록을 볼 수 있는 팀.
PACKING_VIEW_TEAMS: tuple[str, ...] = ("CS", "SALES", "SHIPMENT", "CONSTRUCTION")

#: 자기 공장 줄만 체크하는 팀.
PRODUCTION_TEAMS: tuple[str, ...] = ("PRODUCTION",)

#: 목록을 열 수 없는 사람에게 보이는 글.
PACKING_DENIED_MESSAGE = "출고 패킹 수정 권한이 없습니다."
