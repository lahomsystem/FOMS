"""home_scope.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any

from foms.services.auth.freelancer_lists import is_list_freelancer


def production_home_mine_only(user: Any) -> bool:
    """생산 첫 화면을 '내 주문만'으로 읽을 사람인가 — 켜진 프리랜서면 True, 그 밖(회사 직원 · 꺼진 프리랜서 · None)은 False.

    쿼리 0(요청 안에서는 프리랜서 설정을 문지기가 이미 읽어 ``g`` 에 둔다).
    """
    return is_list_freelancer(user)
