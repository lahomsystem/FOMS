"""기록 창과 카드 펼침 조각의 주소."""

from flask import abort, g, render_template, request

from foms.areas.as_board.queries.attachments import _as_attachments_by_log_id
from foms.areas.as_board.queries.expr import erp_as_scope_condition
from foms.areas.as_board.service.round_chart import build_as_round_chart_view
from foms.areas.as_board.service.rows import apply_as_dashboard_row_display_fields
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.erp_permissions import can_edit_erp
from models import Order


@login_required
def erp_as_card_detail(order_id: int):
    """AS 모바일 카드 상세(시공자 + AS 타임라인) lazy 렌더 파셜 (D1c).

    닫힌 <details>가 열릴 때 as-dashboard.js가 fetch하는 경량 endpoint.
    PC 확장 fragment와 동일한 매크로(render_as_timeline·시공자)를 단건 렌더하므로
    quick-add·영업/전달 토글 배선 계약이 두 표면에서 동일하다.

    Args:
        order_id: 대상 주문 PK.

    Returns:
        카드 상세 파셜 HTML(text/html). AS 상태가 아니거나 없으면 404.
    """
    db = get_db()
    order = (
        db.query(Order)
        .filter(Order.active_filter())
        .filter(erp_as_scope_condition())
        .filter(Order.id == order_id)
        .first()
    )
    if order is None:
        abort(404)
    current_user = getattr(g, 'current_user', None)
    # 대시보드와 동일한 표시필드 보강(시공자·AS 내용 HTML·영업택배). 썸네일은 상세에 없어 게이트 off.
    apply_as_dashboard_row_display_fields([order], db, mobile_v2_active=False, viewer=current_user)
    # T15c: 상세 타임라인 표면은 ver7 회차 차트로 교체 — 단건 lazy 라우트에서만 조립한다
    # (목록 hot path 는 기존 as_timeline_view 셀 요약 그대로).
    order.as_round_chart_view = build_as_round_chart_view(
        order.structured_data,
        attachments_by_log_id=_as_attachments_by_log_id(db, order.id),
    )
    return render_template(
        'cs/partials/as_card_detail_partial.html',
        r=order,
        can_edit_erp=can_edit_erp(current_user),
    )


@login_required
def erp_as_timeline(order_id: int):
    """AS 확장용 회차 차트 fragment lazy 렌더(모바일 card-detail 패턴 복제).

    ``?readonly=1`` 이면 편집 권한과 무관하게 읽기 전용으로 렌더한다 — 지도 카드
    인라인 확장(T15d)은 열람 표면이라 quick-add·판정·수정 버튼을 내지 않는다
    (쓰기 자체는 API 권한이 소유하므로 이 파라미터는 보안 경계가 아니라 UI 계약).

    Args:
        order_id: 대상 주문 PK.

    Returns:
        회차 차트 파셜 HTML(text/html). AS 상태가 아니거나 없으면 404.
    """
    db = get_db()
    order = (
        db.query(Order)
        .filter(Order.active_filter())
        .filter(erp_as_scope_condition())
        .filter(Order.id == order_id)
        .first()
    )
    if order is None:
        abort(404)
    current_user = getattr(g, 'current_user', None)
    apply_as_dashboard_row_display_fields([order], db, mobile_v2_active=False, viewer=current_user)
    # T15c: PC 확장 표면 = ver7 회차 차트. 구 '더보기'(?full=1)는 표면과 함께 퇴역 —
    # 차트는 회차별 전량을 내되 회차당 상한(_ROUND_ENTRY_LIMIT)이 fragment 폭증을 막는다.
    order.as_round_chart_view = build_as_round_chart_view(
        order.structured_data,
        attachments_by_log_id=_as_attachments_by_log_id(db, order.id),
    )
    readonly = request.args.get('readonly') == '1'
    return render_template(
        'cs/partials/as_timeline_partial.html',
        r=order,
        can_edit_erp=False if readonly else can_edit_erp(current_user),
    )
