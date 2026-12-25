"""옆 창 하나를 그리는 데 필요한 값을 모은다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.naver.service.claim_reasons import CANCEL_REASONS, RETURN_REASONS
from foms.areas.naver.service.household import links_of_group
from foms.areas.naver.service.reject_templates import (
    load_templates as load_reject_templates,
    templates_version as reject_templates_version,
)
from foms.areas.naver.service.return_reject import RETURN_REJECT_REASON_MAX
from foms.areas.naver_desk.service.household_counts import _household_has_claim
from foms.areas.naver_desk.service.members import _amount_summary, _coupon_summary, _member_rows
from foms.areas.naver_desk.service.pane_detail import pane_detail
from foms.areas.naver_desk.service.pane_views import (
    _ghost_discard_view,
    _order_trash_view,
    _origin_view,
    _selected_offlist,
)
from foms.areas.naver_desk.service.rows import _attach_row_view
from foms.areas.naver_desk.service.siblings import _claim_plan_view, _group_of_link
from foms.services.feature_flags import (
    is_naver_cancel_approve_enabled,
    is_naver_partial_claim_enabled,
    is_naver_return_approve_enabled,
    is_naver_return_reject_enabled,
)
from models import ExternalOrderLink


def pane_context(db: Any, link: Optional[ExternalOrderLink], *, visible: Optional[list[dict[str, Any]]],
                 user_id: Any, role: str, edit_url: str) -> dict[str, Any]:
    """옆 창 템플릿에 넘길 값. 화면 전체를 그릴 때와 옆 창만 다시 그릴 때 모두 이 함수를 쓴다.

    집은 처리할 목록이 아니라 :func:`_group_of_link` 로 찾는다. 목록에는 발주확인이 끝난 상품주문이 없는데 취소는 집 전체에
    나가므로, 목록에서 세면 확인 창이 실제보다 적은 건수를 말한다.

    Args:
        db: DB 세션.
        link: 옆 창에 열 연결 줄. None 이면 빈 옆 창이다.
        visible: 화면에 그린 집 목록. 옆 창만 다시 그릴 때는 None 이다(:func:`_selected_offlist`).
        user_id: 화면을 연 사람.
        role: 그 사람의 역할.
        edit_url: 붙은 주문을 고치는 화면의 주소.
    """
    household = _group_of_link(db, link) if link is not None else None
    if household is not None:
        # 목록의 줄과 같은 함수로 상태 글을 붙여 두 곳이 같은 말을 하게 한다.
        _attach_row_view([household])
    member_rows = _member_rows(db, household)
    return {
        "selected": (pane_detail(db, link, edit_url=edit_url, with_candidates=True)
                     if link is not None else None),
        "selected_group": household,
        **_claim_plans(db, link, user_id),
        # 발송은 되돌릴 수 없으니, 목록에서 빠진 상품주문의 취소까지 모두 본다.
        "selected_household_claimed": _household_has_claim(db, link),
        "member_rows": member_rows,
        "coupon_summary": _coupon_summary(member_rows),
        "amount_summary": _amount_summary(member_rows),
        # 네이버는 취소 사유와 반품 사유를 서로 다른 목록으로 받는다.
        "cancel_reasons": CANCEL_REASONS,
        "return_reasons": RETURN_REASONS,
        "selected_offlist": _selected_offlist(link, household, visible),
        "selected_origin": _origin_view(db, link, household),
        "ghost_discard": _ghost_discard_view(db, link, role=role),
        **_order_trash_view(db, link),
        **_claim_answer_values(db, role),
    }


def _claim_plans(db: Any, link: Optional[ExternalOrderLink], user_id: Any) -> dict[str, Any]:
    """일부만 골라 취소 · 반품할 때 처음 보일 계획. 그 기능이 꺼졌거나 연 집이 없으면 계획은 None 이다.

    집의 연결 줄은 한 번만 읽어 두 계획이 나눠 쓴다.
    """
    enabled = is_naver_partial_claim_enabled(user_id)
    if not enabled or link is None:
        return {"partial_claim_enabled": enabled, "cancel_plan": None, "return_plan": None}
    links = links_of_group(db, link.id)
    return {
        "partial_claim_enabled": enabled,
        "cancel_plan": _claim_plan_view(db, link, "cancel", None, links=links),
        "return_plan": _claim_plan_view(db, link, "return", None, links=links),
    }


def _claim_answer_values(db: Any, role: str) -> dict[str, Any]:
    """손님이 낸 취소 · 반품을 승인하거나 거부하는 칸의 값.

    기능을 켰는지와 역할은 실행하는 주소도 똑같이 본다. 여기만 넓히면 단추를 눌러도 403 이 난다.
    """
    return {
        "return_reject_enabled": is_naver_return_reject_enabled(),
        "cancel_approve_enabled": is_naver_cancel_approve_enabled(),
        "return_approve_enabled": is_naver_return_approve_enabled(),
        "claim_approve_can_act": role in ("ADMIN", "MANAGER"),
        # 자주 쓰는 거부 문장은 모두가 함께 쓴다. 저장한 것이 없으면 처음부터 있던 문장이 온다.
        "return_reject_fills": load_reject_templates(db),
        "return_reject_templates_version": reject_templates_version(db),
        "return_reject_can_manage": role == "ADMIN",
        # 화면이 서버보다 길게 받으면 잘린 문장이 손님에게 간다.
        "return_reject_reason_max": RETURN_REJECT_REASON_MAX,
    }
