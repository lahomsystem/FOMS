"""완료 목록의 주소."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from flask import Response, jsonify, request

from foms.areas.completion import queries
from foms.areas.completion.schemas import CompletionAsk
from foms.areas.completion.service import feed
from foms.areas.completion.service.rows import as_visit_rows, completion_rows, work_day_rows
from foms.areas.completion.service.search import load_completion_orders
from foms.core.auth import current_user, login_required
from foms.core.clock import get_today_kst
from foms.core.db import get_db
from foms.services.common.erp_mine_filter import erp_mine_only_for_construction
from foms.services.common.partner_order_filter import partner_filter_value
from foms.services.error_logging import log_handled_exception
from foms.services.request_utils import get_search_query_arg

if TYPE_CHECKING:
    from models import User

__all__ = ["NEW_VIEWS"]


def _words(name: str) -> str:
    return (request.args.get(name) or "").strip()


def _read_ask(user: User) -> CompletionAsk:
    """주소에 적힌 값을 읽는다. 시공팀과 영업은 무엇을 적어 보내도 자기 것만 본다."""
    today = get_today_kst()
    view = feed.completion_view_for(user)
    picks_people = view == feed.VIEW_BOSS
    return CompletionAsk(
        view=view,
        today=today,
        words=get_search_query_arg("q", "search"),
        focus_order_id=request.args.get("focus_order", type=int),
        mine_only=feed.view_forces_mine(view) or erp_mine_only_for_construction(request, user),
        partner_org=partner_filter_value(request),
        period=_words("period").lower(),
        worker=_words("worker") if picks_people else "",
        manager=_words("manager") if picks_people else "",
    )


def _answer(user: User, ask: CompletionAsk) -> dict[str, Any]:
    db = get_db()
    orders = load_completion_orders(
        db, search_q=ask.words, focus_order_id=ask.focus_order_id, current_user=user, mine_only=ask.mine_only,
        partner_org=ask.partner_org, period=ask.period, today=ask.today,
    )
    rows = completion_rows(db, orders, ask.today)
    # 이름을 고른 뒤에도 다른 사람을 고를 수 있게, 거르기 전의 줄에서 이름을 모은다.
    options = feed.people_options(rows) if ask.view == feed.VIEW_BOSS else {"workers": [], "managers": []}
    seen = queries.orders_of_people(db, user, mine_only=ask.mine_only, partner_org=ask.partner_org)
    week = feed.week_summary(seen, ask.today, worker=ask.worker, manager=ask.manager)
    return {
        "success": True,
        "orders": feed.filter_by_people(rows, worker=ask.worker, manager=ask.manager),
        "as_visits": as_visit_rows(db, user, ask),
        "work_days": work_day_rows(db, user, ask),
        "data": {"view": ask.view, "today": ask.today.isoformat(), "week": week, "options": options},
    }


@login_required
def completion_list() -> Response | tuple[Response, int]:
    """완료된 주문과 AS 다녀온 날, 이번 주에 한 일을 보는 사람에 맞춰 답한다."""
    try:
        user = current_user()
        return jsonify(_answer(user, _read_ask(user)))
    except Exception:  # noqa: BLE001 — 어떤 오류든 화면이 읽을 수 있는 답으로 바꾼다.
        log_handled_exception()
        return jsonify({"success": False, "message": "완료 목록을 불러오지 못했습니다. 잠시 뒤 다시 해 주세요."}), 500


#: endpoint 이름 → 새 view.
NEW_VIEWS = {"erp_orders_completion.api_orders_completion": completion_list}
