"""워크벤치 화면과 자세히 보기 주소."""

from __future__ import annotations

import time

from flask import abort, make_response, redirect, render_template, request, session, url_for

from foms.areas.naver_desk.routes.viewer import _can_view_history, _viewer_is_freelancer
from foms.areas.naver_desk.routes.workbench import _render_workbench, _triage_pane
from foms.areas.naver_desk.schemas.labels import VALID_STATUSES
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.areas.naver_desk.service.members import _amount_summary, _coupon_summary, _member_rows
from foms.areas.naver_desk.service.siblings import _group_of_link
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers
from foms.services.feature_flags import is_naver_workbench_enabled

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN"])
def naver_ingest_dashboard():
    """옛 목록 주소를 작업대의 전체 내역 탭으로 보낸다. 걸어 둔 상태 · 발주확인 · 쪽은 그대로 넘긴다."""
    status_arg = (request.args.get("status") or "").strip().upper()
    return redirect(url_for(
        "admin.naver_ingest_triage",
        tab="all",
        status=status_arg if status_arg in VALID_STATUSES else None,
        place="PENDING" if (request.args.get("place") or "").strip().upper() == "PENDING" else None,
        page=request.args.get("page", type=int) or None,
    ))


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_triage():
    """수집한 주문을 처리하는 작업대 화면.

    왼쪽에 확인할 집 목록, 오른쪽에 네이버 원본과 우리 주문의 지금 값을 나란히 놓는다. 규격은
    여기서 넣지 않고 주문 고치기 화면으로 보낸다. 폭이 출고가 · 시공비 계산과 묶여 있어 넣는 곳이
    둘이면 금액이 달라질 수 있다.

    직원이면 누구나 연다. 전체 내역 탭은 :func:`_can_view_history`, 지금 수집 단추는
    :func:`can_run_ingest_now`, 나머지 수집 관리는 :func:`_is_ingest_admin` 이 따로 가린다.
    """
    db = get_db()

    if _viewer_is_freelancer() and not (is_naver_workbench_enabled(session.get("user_id"))
                                        and _can_view_history()):
        # 프리랜서에게 여는 것은 워크벤치의 이력 탭뿐이다.
        abort(404)
    # 화면을 그리는 데 걸린 시간을 응답 헤더에 싣는다. 대시보드와 같은 방법이라 두 화면을 견줄 수 있다.
    _t0 = time.perf_counter()
    _body = _render_workbench(db)
    _render_ms = (time.perf_counter() - _t0) * 1000.0
    response = make_response(_body)
    apply_ept_b7_render_headers(response, route_id="naver_ingest_triage",
                                render_ms=_render_ms)
    return response


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_triage_detail() -> str:
    """전체 내역의 한 집을 읽기 전용으로 자세히 보여 주는 조각.

    주문이 만들어진 집은 처리 목록에서 빠진다. 옵션 원문 · 받는 사람 · 배송 메모 · 취소 사유 ·
    발송 결과는 네이버 원본에만 있고 주문 고치기 화면에는 없어서, 여기서 보여 준다.

    처리 단추는 하나도 두지 않는다. 이미 끝난 집에 발주확인 · 발송처리 · 취소가 다시 나가면
    되돌릴 수 없다. 처리 칸의 템플릿을 그대로 쓰면 단추가 따라오고 같은 id 가 한 화면에 둘이 되어
    다른 집이 처리될 수 있으므로, 단추 없는 템플릿을 따로 쓴다.

    값은 처리 칸과 같은 함수로 만들어 두 화면이 같은 집을 다르게 말하지 않게 한다. 붙이기가
    없으니 붙일 주문 후보는 찾지 않는다.

    Query:
        ``link_id``: 볼 연결 줄 id(필수).

    Returns:
        자세히 보기 조각 HTML. ``link_id`` 가 없으면 400, 그런 연결 줄이 없으면 404.
    """
    link_id = request.args.get("link_id", type=int)
    if not link_id:
        abort(400)
    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        abort(404)
    household = _group_of_link(db, link)
    member_rows = _member_rows(db, household)
    return render_template(
        "admin/partials/naver_workbench_detail.html",
        detail=_triage_pane(db, link, with_candidates=False),
        member_rows=member_rows,
        coupon_summary=_coupon_summary(member_rows),
        amount_summary=_amount_summary(member_rows),
    )


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_dashboard": naver_ingest_dashboard,
    "admin.naver_ingest_triage": naver_ingest_triage,
    "admin.naver_ingest_triage_detail": naver_ingest_triage_detail,
}
