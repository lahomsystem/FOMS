"""생산 첫 화면을 '내 주문만'으로 좁혀 볼 사람인지 정한다."""

from __future__ import annotations

from typing import Any

from foms.services.auth.freelancer_lists import is_list_freelancer


def production_home_mine_only(user: Any) -> bool:
    """프리랜서 설정이 켜진 사람이면 True. 회사 직원 · 설정이 꺼진 프리랜서 · None 은 False."""
    return is_list_freelancer(user)
