"""작업판 보드의 주소."""

from __future__ import annotations

from typing import Any, Mapping

from flask import url_for

from foms.areas.drawing_workbench.queries.read_model import fetch_board_production_rows
from foms.areas.drawing_workbench.service.board import build_board_b4, production_window, remake_chip, wants_board_b4
from foms.services.datetime_kst import get_today_kst
from foms.services.feature_flags import is_drawing_board_b4_enabled

#: 옛 목록으로 가는 주소 인자 — ``?list=1``.
LIST_ARG = "list"


def board_b4_for_request(
    req: Any,
    user: Any,
    rows: list[Mapping[str, Any]],
    orders: list[Any],
    *,
    production_count: int,
    orders_query: Any = None,
) -> dict[str, Any] | None:
    """스위치가 켜진 사람의 PC 첫 화면이면 새 판 값, 아니면 None(지금 화면 그대로).

    ``orders_query``(라우트와 같은 스코프)가 오면 '생산 넘어감' 칸 줄을 SQL 한 번으로 더 읽는다(판이 켜진 요청에서만).
    """
    if not is_drawing_board_b4_enabled(getattr(user, "id", None) if user else None):
        return None
    if not wants_board_b4(req, user):
        return None

    endpoint = "erp_drawing_workbench.erp_drawing_workbench_dashboard"
    marker = 987654321
    urls = {
        "detail": url_for("erp_drawing_workbench.erp_drawing_workbench_detail", order_id=marker).replace(
            str(marker), "{id}"),
        "production": url_for(endpoint, status="PRODUCTION"),
        "list": url_for(endpoint, **{LIST_ARG: 1}),
    }
    today = get_today_kst()
    production_rows: list[dict[str, Any]] = []
    if orders_query is not None:
        start, end = production_window(today)
        production_rows = fetch_board_production_rows(
            orders_query, today=today.isoformat(), start=start.isoformat(), end=end.isoformat())
    board = build_board_b4(rows, orders, user=user, today=today, production_count=production_count, urls=urls,
                           production_rows=production_rows)
    board["remake"] = remake_chip(orders_query, urls["detail"])
    return board
