"""작업대 화면의 목록 · 띠 · 숫자를 모은다."""

from __future__ import annotations

from typing import Any

from foms.areas.naver.service.run_view import _expiry_view, _watermark_view
from foms.areas.naver_desk.service.badge_count import get_triage_pending_count, remember_triage_pending_count
from foms.areas.naver_desk.service.pane_views import (
    _bulk_dispatch_view,
    _ghost_view,
    _origin_cleanup_view,
    _partial_claim_view,
    _refresh_all_view,
    _refresh_running_view,
)
from foms.areas.naver_desk.service.rows import _actionable_count, _filter_counts, _group_matches_filter
from foms.areas.naver_desk.service.work_groups import _work_groups
from foms.services.common.ept_b7_profile import phase


def work_list(db: Any, sort: str) -> tuple[list[dict[str, Any]], bool, int]:
    """처리 탭의 집 목록 · 다 싣지 못하고 잘랐는지 · 손댈 수 있는 집 수.

    메뉴 배지는 기본 차례로 센다. 차례가 다르면 잘리는 집이 달라 수도 다를 수 있으니, 기본 차례일 때만 배지에 넣어 둔다.
    """
    with phase("wb_work_groups"):
        groups, truncated = _work_groups(db, sort=sort)
    actionable = _actionable_count(groups)
    if sort == "new":
        remember_triage_pending_count(actionable)
    return groups, truncated, actionable


def work_tab_count(db: Any, *, freelancer: bool) -> int:
    """전체 내역 탭에서 처리 탭 이름 옆에 적을 수.

    이 탭은 처리할 목록을 그리지 않으니 목록을 만들지 않고 배지 숫자를 쓴다. 프리랜서에게는 처리 탭이 없어 세지 않는다.
    """
    with phase("wb_tab_count"):
        return 0 if freelancer else int(get_triage_pending_count(db))


def ingest_status_view(db: Any) -> dict[str, Any]:
    """마지막 수집과 네이버 인증 만료일. 여기에 보이지 않으면 수집이 멈춰도 아무도 모른다."""
    return {"watermark": _watermark_view(db), "expiry": _expiry_view(db)}


def work_bands(db: Any, *, in_work: bool) -> dict[str, Any]:
    """목록 위의 할 일 띠 넷. 지난 일을 보는 전체 내역 탭에는 할 일을 띄우지 않으므로 읽지 않고 빈 값을 준다."""
    with phase("wb_ghosts"):
        ghosts = _ghost_view(db) if in_work else {"count": 0, "rows": []}
    with phase("wb_partial_claims"):
        partial_claims = _partial_claim_view(db) if in_work else {"count": 0, "rows": []}
    with phase("wb_origin_cleanup"):
        origin_cleanup = _origin_cleanup_view(db) if in_work else {"count": 0, "rows": [], "truncated": False}
    with phase("wb_bulk_dispatch"):
        bulk_dispatch = (_bulk_dispatch_view(db) if in_work
                         else {"date": "", "count": 0, "eligible": 0, "blocked": 0, "rows": []})
    return {"ghosts": ghosts, "partial_claims": partial_claims,
            "origin_cleanup": origin_cleanup, "bulk_dispatch": bulk_dispatch}


def refresh_values(db: Any, *, admin: bool) -> dict[str, Any]:
    """전체 다시 읽기 단추와 진행 표시. 관리자만 누를 수 있어 다른 사람에게는 세지 않는다."""
    with phase("wb_refresh"):
        return {"refresh_all": _refresh_all_view(db) if admin else {"count": 0},
                "refresh_running": _refresh_running_view(db) if admin else {"running": False}}


def count_values(groups: list[dict[str, Any]], actionable: int, *, in_work: bool) -> dict[str, Any]:
    """탭 · 거르기 단추 · 머리줄에 적을 수. 거르기를 눌러도 바뀌지 않게 거르기 전 목록에서 센다."""
    with phase("wb_counts"):
        return {
            "filter_counts": _filter_counts(groups),
            "group_count": len(groups),
            "actionable_count": actionable,
            # 전체 내역 탭은 목록이 비어 있어 빼면 음수가 된다.
            "locked_count": len(groups) - actionable if in_work else 0,
            # 집 수와 나란히 보이는 상품주문 수다. 잠긴 집을 뺀 같은 집들에서 세야 두 수가 맞는다.
            "pending_count": sum(int(group["count"]) for group in groups
                                 if not _group_matches_filter(group, "claim")),
        }
