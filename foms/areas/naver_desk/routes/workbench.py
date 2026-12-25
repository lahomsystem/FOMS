"""작업대 화면 전체와 옆 창 조각을 그린다."""

from __future__ import annotations

import time
from typing import Any, Optional

from flask import abort, make_response, render_template, request, session, url_for

from foms.areas.naver.service.run_now_access import can_run_ingest_now
from foms.areas.naver.service.run_view import _backfill_defaults
from foms.areas.naver_desk.routes.history import _active_sort, _history_view
from foms.areas.naver_desk.routes.viewer import (
    _active_filter,
    _active_tab,
    _can_view_history,
    _is_ingest_admin,
    _request_role,
    _viewer_is_freelancer,
)
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.areas.naver_desk.service.failure_rows import _failure_rows
from foms.areas.naver_desk.service.page_view import (
    count_values,
    ingest_status_view,
    refresh_values,
    work_bands,
    work_list,
    work_tab_count,
)
from foms.areas.naver_desk.service.pane_context import pane_context
from foms.areas.naver_desk.service.pane_detail import pane_detail
from foms.areas.naver_desk.service.rows import _group_matches_filter
from foms.core.auth import current_user, login_required, role_required
from foms.core.db import get_db
from foms.core.memo import once_per_request
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, phase
from foms.services.feature_flags import is_naver_bulk_dispatch_enabled
from models import ExternalOrderLink

__all__ = ["NEW_VIEWS"]


def _edit_url(link: Optional[ExternalOrderLink]) -> str:
    """붙은 주문을 고치는 화면의 주소. 붙은 주문이 없으면 빈 문자열이다."""
    if link is None or not link.order_id:
        return ""
    return url_for("order_edit.edit_order", order_id=int(link.order_id), open="erp-order")


def _triage_pane(db, link: ExternalOrderLink, *,
                 with_candidates: bool = True) -> dict[str, Any]:
    """연결 줄 한 건의 네이버 원본과 우리 주문의 지금 값(:func:`pane_detail`)."""
    return pane_detail(db, link, edit_url=_edit_url(link), with_candidates=with_candidates)


def _pane_context(db, link: Optional[ExternalOrderLink],
                  *, visible: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """보는 사람에 맞춘 옆 창의 값(:func:`pane_context`). ``visible`` 은 화면 전체를 그릴 때만 넘긴다."""
    return pane_context(db, link, visible=visible, user_id=session.get("user_id"),
                        role=_request_role(), edit_url=_edit_url(link))


def _selected_link(db, visible: list[dict[str, Any]]) -> Optional[ExternalOrderLink]:
    """옆 창에 열 연결 줄. 주소에 적힌 것을 먼저 보고, 없으면 화면에 보이는 목록의 첫 집을 연다.

    거르기 전 목록에서 고르면 왼쪽 목록에 없는 집이 옆 창에 열린다.

    Args:
        db: DB 세션.
        visible: 거르기를 건 집 목록.

    Returns:
        연결 줄. 주소에도 없고 목록도 비었으면 None.
    """
    link_id = request.args.get("link_id", type=int)
    if link_id:
        link = _link_by_id(db, link_id)
        if link is not None:
            return link
    return db.get(ExternalOrderLink, int(visible[0]["id"])) if visible else None


def _tab_list(db, active_tab: str, active_sort: str) -> tuple[list[dict[str, Any]], bool, int]:
    """탭에 그릴 집 목록 · 잘랐는지 · 손댈 수 있는 집 수. 전체 내역 탭에는 처리할 목록이 없다."""
    if active_tab == "work":
        return work_list(db, active_sort)
    return [], False, work_tab_count(db, freelancer=_viewer_is_freelancer())


def _ingest_values(db, active_tab: str) -> dict[str, Any]:
    """전체 내역 탭의 수집 상태 카드. 관리자와 지금 수집할 수 있는 사람에게만 싣는다.

    ``ingest_admin`` 이 거짓이면 화면은 지금 수집 단추만 그린다.
    """
    ingest_admin = _is_ingest_admin()
    shown = active_tab == "all" and (ingest_admin or can_run_ingest_now(current_user()))
    return {"ingest_admin": ingest_admin, "ingest_status": ingest_status_view(db) if shown else {}}


def _viewer_values(db, active_tab: str) -> dict[str, Any]:
    """보는 사람에 따라 달라지는 전체 내역과 실패 띠. 프리랜서는 보기만 하므로 실패 띠를 싣지 않는다."""
    with phase("wb_history"):
        history = _history_view(db) if active_tab == "all" else {}
    naver_readonly = _viewer_is_freelancer()
    with phase("wb_failures"):
        failures = [] if naver_readonly else _failure_rows(db)
    return {"history": history, "naver_readonly": naver_readonly, "failures": failures}


def _render_workbench(db) -> str:
    """작업대 화면 전체를 그린다. 탭은 처리와 전체 내역 둘이다.

    템플릿에 넘길 값은 템플릿을 부르기 전에 모두 만든다. 부르면서 만들면 DB 를 읽은 시간까지 템플릿이 쓴 시간으로 적힌다.
    """
    active_tab, active_filter, active_sort = _active_tab(), _active_filter(), _active_sort()
    in_work = active_tab == "work"
    groups, work_truncated, actionable = _tab_list(db, active_tab, active_sort)
    # 이 요청에서 배지가 같은 목록을 한 번 더 만들지 않게 이미 센 수를 남긴다.
    once_per_request("naver_desk.actionable_count", lambda: actionable)
    visible = [group for group in groups if _group_matches_filter(group, active_filter)]
    values = {
        **_ingest_values(db, active_tab),
        **_viewer_values(db, active_tab),
        **work_bands(db, in_work=in_work),
        **refresh_values(db, admin=_is_ingest_admin()),
        **count_values(groups, actionable, in_work=in_work),
    }
    with phase("wb_pane_ctx"):
        pane_link = _selected_link(db, visible) if in_work else None
        pane = _pane_context(db, pane_link, visible=visible)
    with phase("wb_template"):
        return render_template(
            "admin/naver_workbench.html",
            active_tab=active_tab,
            active_filter=active_filter,
            active_sort=active_sort,
            work_groups=visible,
            work_truncated=work_truncated,
            can_view_history=_can_view_history(),
            backfill_defaults=_backfill_defaults(),
            naver_bulk_dispatch_enabled=is_naver_bulk_dispatch_enabled(),
            **values,
            **pane,
        )


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_triage_pane() -> Any:
    """옆 창만 다시 그린 조각. 줄을 눌러도 화면 전체를 다시 받지 않게 한다.

    값은 화면 전체를 그릴 때와 같은 :func:`_pane_context` 로 만든다. 따로 만들면 확인 창이 말하는 건수와 실제로 처리할 건수가
    달라질 수 있다.

    Query:
        ``link_id``: 열 연결 줄 id(필수).

    Returns:
        옆 창 HTML. ``link_id`` 가 없으면 400, 그런 연결 줄이 없으면 404.
    """
    link_id = request.args.get("link_id", type=int)
    if not link_id:
        abort(400)
    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        abort(404)
    # 화면 전체를 그릴 때와 같은 이름으로 걸린 시간을 적어 둘을 견줄 수 있게 한다.
    with phase("wb_pane_ctx"):
        pane_ctx = _pane_context(db, link)
    _t0 = time.perf_counter()
    response = make_response(render_template("admin/partials/naver_workbench_pane.html",
                                             **pane_ctx))
    apply_ept_b7_render_headers(response, route_id="naver_ingest_triage_pane",
                                render_ms=(time.perf_counter() - _t0) * 1000.0)
    return response


#: 주소 이름과 그 주소에 답하는 함수.
NEW_VIEWS = {
    "admin.naver_ingest_triage_pane": naver_ingest_triage_pane,
}
