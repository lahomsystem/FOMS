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
    """본진(``naver_ingest_triage``)의 '전체 이력' 탭으로 보낸다.

    걸어 둔 필터는 그대로 넘긴다(조건을 잃으면 사용자가 방금 좁힌 목록을 다시 만들어야 한다).
    """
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
    """수집 주문 트리아지 작업대 (스펙 §8.2).

    좌=확인 대기 큐, 우=네이버 원본 ↔ FOMS 현재 값 대조. **규격 입력은 여기서 하지 않는다** —
    ``spec_rows`` 는 폭(W)이 출고가·시공비와 결합돼 있어 두 번째 입력 UI 를 만들면 계산
    규칙이 갈라진다. 편집기가 규격 입력의 SSOT 로 남고 여기서는 링크만 건넨다.

    T14-A: 규격을 실제로 입력하는 사람이 CS 접수 담당이라 전 직원(STAFF 이상)에게
    개방한다. 수집 운영 화면(``naver_ingest_dashboard``)·"지금 수집"·raw 스냅샷은
    관리자 전용으로 남는다.

    2026-09-07: 전체 이력 탭은 ADMIN 외에 **회계팀·영업팀**도 연다
    (:func:`_can_view_history`). 운영 손잡이는 :func:`_is_ingest_admin` 이 계속 묶는다.
    2026-11-11: CS 팀도 이력 탭을 열고 "지금 수집" 하나만 누른다(:func:`can_run_ingest_now`).
    """
    db = get_db()

    if _viewer_is_freelancer() and not (is_naver_workbench_enabled(session.get("user_id"))
                                        and _can_view_history()):
        # 프리랜서에게 여는 것은 워크벤치의 이력 탭뿐이다.
        abort(404)
    # 서버 렌더 시간을 응답 헤더로 드러낸다(2026-09-11). 이 화면은 코드가 3주 만에
    # 12배로 커지는 동안 계측이 한 곳도 없어, "탭 왕복이 느리다"는 신고를 숫자로
    # 판정할 수 없었다. /erp/dashboard 와 **같은 배선**이라 두 화면을 나란히 잰다.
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
    """이력 행의 **읽기 전용 상세** 조각 — 큐에서 빠진 집도 그 자리에서 볼 수 있게.

    큐에서 빠진(주문이 생긴) 집은 처리 목록에 없어서, 지금까지 네이버 원본을 보려면
    ERP 주문 편집 화면을 새 탭으로 열어야 했다. 그런데 거기에는 **원본이 없다** —
    옵션 원문·수취인·배송메모·클레임 사유·발송 결과는 수집 스냅샷에만 있다.

    **버튼을 하나도 두지 않는다**(이력 표의 절대 규칙 3). 이력에서 되돌릴 수 없는 호출
    (발주확인·발송처리·취소)이 나갈 수 있으면, 이미 끝난 집을 다시 건드리는 사고가
    난다. 그래서 pane 을 재사용하지 않고 **읽기 전용 템플릿**을 따로 둔다 —
    pane 을 그대로 띄우면 버튼이 따라오고, 문서에 pane 의 id 가 두 벌 생겨
    "5번째 행의 취소가 1번째 집으로 나가는" 절대 규칙 1 위반이 된다.

    데이터는 pane 과 **같은 함수**(:func:`_triage_pane`·:func:`_member_rows`)로 만든다.
    같은 집을 두 화면이 다르게 말하면 안 된다. 다만 후보 탐색은 끄고 부른다(붙이기가
    없으므로 그릴 값이 아니다).

    읽기 전용 GET 이다 — mutation 이 아니라 write manifest 등재도 감사 라벨도 없다.

    Query:
        ``link_id``: 열 링크 id(필수).

    Returns:
        상세 조각 HTML(레이아웃 없음). ``link_id`` 누락은 400, 없는 링크는 404.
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
