"""전체 내역 탭에 보일 값을 모은다."""

from __future__ import annotations

from typing import Any

from flask import g, request

from foms.areas.naver_desk.queries.history_scope import _history_find_term
from foms.areas.naver_desk.routes.viewer import _viewer_is_freelancer
from foms.areas.naver_desk.schemas.labels import (
    PAGE_SIZE,
    VALID_STATUSES,
    _HISTORY_TEAM_CAPABLE_ROLES,
)
from foms.areas.naver_desk.service.history_counts import history_chip_counts
from foms.areas.naver_desk.service.link_rows import _link_rows
from foms.areas.naver_desk.service.rows import WORKBENCH_SORTS
from foms.services.orders.order_mutation_policy import normalize_team


def _history_mine_state() -> tuple[bool, bool, bool]:
    """'내 담당만' 단추를 보일지 · 지금 켜졌는지 · 처음에 켜 두는지를 답한다.

    맡은 주문이 있을 수 있는 관리자와 영업팀에게만 보인다. 회계팀은 맡은 주문이 없어 켜면 늘
    빈 목록이 된다. 영업팀은 제 손님의 결제를 보러 들어오므로 켜 두고, 관리자는 꺼 둔다.
    ``?mine=1`` · ``?mine=0`` 이 오면 그 값을 따르고, 다른 값은 무시한다.

    Returns:
        ``(보일지, 켜졌는지, 처음에 켜 두는지)``. 화면은 켜진 상태가 처음과 다를 때만 주소에
        ``mine`` 을 싣는다.
    """

    user = getattr(g, "current_user", None)
    if user is None:
        return (False, False, False)
    role = str(getattr(user, "role", "") or "").strip().upper()
    sales = (role in _HISTORY_TEAM_CAPABLE_ROLES
             and normalize_team(getattr(user, "team", None)) == "SALES")
    if role != "ADMIN" and not sales:
        return (False, False, False)
    raw = (request.args.get("mine") or "").strip()
    if raw in ("0", "1"):
        return (True, raw == "1", sales)
    return (True, sales, sales)


def _active_sort() -> str:
    """``?s=`` 에서 차례 이름(:data:`WORKBENCH_SORTS`)을 읽는다. 모르는 값은 ``new`` 다."""
    raw = (request.args.get("s") or "").strip().lower()
    return raw if raw in WORKBENCH_SORTS else "new"


def _history_filters() -> dict[str, Any]:
    """주소에서 상태 · 발주확인 · 발송처리 · 추가결제 거르기를 읽는다. 모르는 값은 거르지 않은 것으로 본다."""
    status = (request.args.get("status") or "").strip().upper()
    return {
        "status": status if status in VALID_STATUSES else "",
        "place_pending": (request.args.get("place") or "").strip().upper() == "PENDING",
        "dispatch_pending": (request.args.get("dispatch") or "").strip().upper() == "PENDING",
        "relation_filter": (request.args.get("rel") or "").strip().upper() == "ADDON_REPAY",
    }


def _history_page_number() -> int:
    """``?page=`` 의 쪽 번호. 숫자가 아니거나 1보다 작으면 1이다."""
    try:
        return max(1, int(request.args.get("page", 1)))
    except (TypeError, ValueError):
        return 1


def _history_view(db: Any) -> dict[str, Any]:
    """전체 내역 탭에 보일 목록 · 쪽 · 거르기 단추의 값을 모은다.

    찾기와 '내 담당만'은 쪽을 나누기 전에 DB 에서 건다. 화면에서 거르면 지금 쪽에 있는 집만
    찾게 된다. 목록과 단추 숫자는 모두 집 단위로 세고 같은 조건으로 좁힌다.

    취소 · 반품된 집도 빼지 않는다. 빼면 그 주문이 어디로 갔는지 찾을 수 없다. '네이버 기록
    없음'은 원본을 풀어 봐야 알 수 있어 DB 에서 거르지 못하므로, 단추 없이 줄의 배지로만 보인다.
    """
    filters = _history_filters()
    page = _history_page_number()
    find = _history_find_term(request.args.get("q"))
    mine_available, mine, mine_default = _history_mine_state()
    user = getattr(g, "current_user", None)
    mine_user_id = int(user.id) if mine and user is not None else None
    scope = {
        "find": find,
        "mine_user_id": mine_user_id,
        "mine_is_freelancer": mine_user_id is not None and _viewer_is_freelancer(),
    }
    rows, total = _link_rows(db, page=page, **{**filters, "status": filters["status"] or None}, **scope)
    return {
        "rows": rows,
        "total": total,
        "page": page,
        "page_size": PAGE_SIZE,
        "pages": ((total - 1) // PAGE_SIZE) + 1 if total else 1,
        "status": filters["status"],
        "find": find,
        "place_pending": filters["place_pending"],
        "dispatch_pending": filters["dispatch_pending"],
        "relation_filter": filters["relation_filter"],
        "mine_available": mine_available,
        "mine": mine,
        "mine_default": mine_default,
        **history_chip_counts(db, **scope),
    }
