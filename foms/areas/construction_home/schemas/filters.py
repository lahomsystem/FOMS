"""시공 화면 주소에 붙은 거르는 값을 읽는다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from foms.services.common.erp_mine_filter import erp_mine_only_for_construction
from foms.services.request_utils import get_search_query_arg


@dataclass(frozen=True)
class ConstructionDashboardFilters:
    """시공 화면이 쓰는 거르는 값 묶음. 주소에서 읽어 다듬은 뒤다."""

    stage: str
    q: str
    focus_order_id: Optional[int]
    is_construction: object  # 로그인한 사람이 없으면 None, 있으면 시공팀인지(True · False)
    mine_only: bool
    # 머리 칸을 눌러 고른 정렬(실측일 · 시공일). 비면 접수 최신순이다.
    sort: str = ''
    sort_dir: str = 'asc'


def parse_construction_dashboard_filters(request, user) -> ConstructionDashboardFilters:
    """주소에 붙은 단계 · 검색어 · 정렬 따위를 읽어 다듬는다.

    Args:
        request: Flask 요청.
        user: 로그인한 사람(없을 수 있다). 시공팀인지 · 내 것만 볼지를 정할 때 본다.
    """
    f_stage = (request.args.get("stage") or "").strip()
    f_q = get_search_query_arg("q", "search")
    focus_order_id = request.args.get("focus_order", type=int)
    is_construction = user and getattr(user, "team", None) == "CONSTRUCTION"
    mine_only = erp_mine_only_for_construction(request, user)

    # 정해 둔 두 이름이 아니면 기본 정렬로 되돌린다.
    f_sort = (request.args.get("sort") or "").strip()
    if f_sort not in ("measure_date", "construction_date"):
        f_sort = ""
    f_sort_dir = (request.args.get("dir") or "asc").strip().lower()
    if f_sort_dir not in ("asc", "desc"):
        f_sort_dir = "asc"

    return ConstructionDashboardFilters(
        stage=f_stage,
        q=f_q,
        focus_order_id=focus_order_id,
        is_construction=is_construction,
        mine_only=mine_only,
        sort=f_sort,
        sort_dir=f_sort_dir,
    )
