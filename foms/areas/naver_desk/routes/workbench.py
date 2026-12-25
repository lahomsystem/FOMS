"""워크벤치 화면 한 벌을 그린다."""

from __future__ import annotations

import time
from typing import Any, Optional

from flask import abort, g, make_response, render_template, request, session, url_for

from foms.areas.naver.service.claim_phase import extract_claim, is_money_back_claim
from foms.areas.naver.service.claim_reasons import CANCEL_REASONS, RETURN_REASONS
from foms.areas.naver.service.claim_state import is_partial_canceled
from foms.areas.naver.service.constants import SELLER_CENTER_URL
from foms.areas.naver.service.detail import extract_shipping_memo, unwrap_detail
from foms.areas.naver.service.household import links_of_group
from foms.areas.naver.service.link_summary import summarize_link_household
from foms.areas.naver.service.order_candidates import find_order_candidates
from foms.areas.naver.service.order_fields import build_payment_info
from foms.areas.naver.service.reject_templates import (
    load_templates as load_reject_templates,
    templates_version as reject_templates_version,
)
from foms.areas.naver.service.repay_marks import DISCARDABLE_STATUSES
from foms.areas.naver.service.repay_reconcile import attach_reconcile_plans
from foms.areas.naver.service.return_reject import RETURN_REJECT_REASON_MAX
from foms.areas.naver.service.run_now_access import can_run_ingest_now
from foms.areas.naver.service.run_view import _backfill_defaults, _expiry_view, _watermark_view
from foms.areas.naver_desk.routes.history import _active_sort, _history_view
from foms.areas.naver_desk.routes.viewer import (
    _active_filter,
    _active_tab,
    _can_view_history,
    _is_ingest_admin,
    _request_role,
    _viewer_is_freelancer,
)
from foms.areas.naver_desk.service.axis_views import _dispatch_view, _place_view, _return_axis_view
from foms.areas.naver_desk.service.badge_count import get_triage_pending_count, remember_triage_pending_count
from foms.areas.naver_desk.service.claim_scope import _link_by_id
from foms.areas.naver_desk.service.failure_rows import _failure_rows
from foms.areas.naver_desk.service.household_counts import _household_has_claim
from foms.areas.naver_desk.service.members import _amount_summary, _coupon_summary, _member_rows
from foms.areas.naver_desk.service.pane_views import (
    _bulk_dispatch_view,
    _ghost_discard_view,
    _ghost_view,
    _order_trash_view,
    _origin_cleanup_view,
    _origin_view,
    _partial_claim_view,
    _refresh_all_view,
    _refresh_running_view,
    _selected_offlist,
)
from foms.areas.naver_desk.service.rows import (
    _actionable_count,
    _attach_row_view,
    _filter_counts,
    _group_matches_filter,
)
from foms.areas.naver_desk.service.siblings import _claim_plan_view, _group_of_link
from foms.areas.naver_desk.service.work_groups import _work_groups
from foms.core.auth import current_user, login_required, role_required
from foms.core.db import get_db
from foms.services.common.ept_b7_profile import apply_ept_b7_render_headers, phase
from foms.services.datetime_kst import format_datetime_kst
from foms.services.feature_flags import (
    is_naver_bulk_dispatch_enabled,
    is_naver_cancel_approve_enabled,
    is_naver_partial_claim_enabled,
    is_naver_return_approve_enabled,
    is_naver_return_reject_enabled,
)
from models import ExternalOrderLink, Order

__all__ = ["NEW_VIEWS"]


def _triage_pane(db, link: ExternalOrderLink, *,
                 with_candidates: bool = True) -> dict[str, Any]:
    """한 건의 원본 ↔ FOMS 현재 값 대조 데이터를 만든다.

    옵션 원문을 크게 보여주는 것이 이 화면의 존재 이유다 — v1 은 규격을 파싱하지 않으므로
    사람이 이 문자열을 읽고 편집기에서 채운다.

    Args:
        db: 요청 스코프 DB 세션.
        link: 펼칠 링크.
        with_candidates: 붙일 만한 기존 주문 후보까지 찾는가. **읽기 전용 상세**
            (:func:`naver_ingest_triage_detail`)는 붙이기를 못 하므로 False 로 부른다 —
            그리지도 않을 값을 위해 후보 탐색과 정리 계획 조회를 돌리지 않는다.

    Returns:
        pane 컨텍스트 dict. ``with_candidates`` 가 False 면 ``candidates`` 는 빈 목록이다.
    """

    order = db.get(Order, int(link.order_id)) if link.order_id else None
    naver_order, product_order, shipping = unwrap_detail(link.raw_snapshot or {})
    # 후보마다 **정리 계획**(R-3)을 미리 실어 둔다 — 관계를 고를 때마다 왕복하지 않는다.
    candidates = find_order_candidates(db, link) if with_candidates else []
    if candidates:
        attach_reconcile_plans(db, candidates)
    household = summarize_link_household(db, link_id=int(link.id))
    return {
        "link_id": link.id,
        "external_id": link.external_id,
        "created_at": format_datetime_kst(link.created_at),
        "order_id": link.order_id,
        "sync_status": link.sync_status,
        "naver": {
            "product_name": product_order.get("productName"),
            "option": product_order.get("productOption"),
            "quantity": product_order.get("quantity"),
            "amount": product_order.get("totalPaymentAmount"),
            "seller_product_code": product_order.get("sellerProductCode"),
            "shipping_due_date": product_order.get("shippingDueDate"),
            "orderer_name": naver_order.get("ordererName"),
            "orderer_tel": naver_order.get("ordererTel"),
            "recipient_name": shipping.get("name"),
            "recipient_tel": shipping.get("tel1"),
            "address": " ".join(
                part for part in (shipping.get("baseAddress"), shipping.get("detailedAddress"))
                if part
            ).strip(),
            # 실위치는 productOrder.shippingMemo (mapping.extract_shipping_memo 참조).
            # 원본 스냅샷에서 읽으므로 과거 수집분도 재처리 없이 그대로 보인다.
            "shipping_memo": extract_shipping_memo(link.raw_snapshot or {}),
            "recipient_tel2": shipping.get("tel2"),
            "product_id": product_order.get("productId"),
            "inflow_path": product_order.get("inflowPath"),
        },
        # 발주확인·발송처리 처리 이력(멱등 기록). 값이 있으면 다시 부르지 않는다 — T16-G.
        "fulfillment": (link.triage_state or {}).get("fulfillment") or {},
        # 우리가 **일부 선택 취소**한 행인가(결정 5). pane 이 이 행 자신의 CANCEL_DONE 을
        # 집 잠금(`household_claimed`)으로 읽지 않게 — 어느 형제로 열었느냐에 따라
        # 발주확인·발송 버튼이 달라지면 안 된다(M-4).
        "partial_canceled": is_partial_canceled(link),
        # 주문 만들기 되돌리기(2026-11-12)가 사유를 물어야 하는가 — 접수 이후 단계.
        # 판정 정본은 :func:`promotion.undo_created_order`(같은 상수)이고 여기는 화면 안내뿐이다.
        "undo_needs_reason": bool(order is not None
                                  and str(order.status or "") not in DISCARDABLE_STATUSES),
        "edit_url": (url_for("order_edit.edit_order", order_id=int(link.order_id),
                             open="erp-order") if link.order_id else ""),
        # 취소·반품은 productOrderStatus 로는 안 보인다 — 별도 축으로 싣는다.
        # ``money_back`` 은 배지 색 축이다(2026-09-03): 끝난 취소도 빨강, 거부는 아니다(R-8).
        "claim": {**extract_claim(link.raw_snapshot or {}),
                  "money_back": is_money_back_claim(extract_claim(link.raw_snapshot or {}))},
        # 발송 결과(F-2) — 우리 기록과 네이버가 말하는 것을 나란히. 어긋나면 화면이 말한다.
        "dispatch": _dispatch_view(link),
        # 반품 진행(T8-S0) — 수거·환불·회수지. 배지가 말하지 않는 "그 다음"이 여기 있다.
        "return_axis": _return_axis_view(link),
        # 발주확인 여부(네이버 판매자센터 처리 상태). 표시 SSOT 는 컬럼이고(수집·스윕·우리
        # 발주확인이 갱신), 컬럼이 비면 원본 스냅샷으로 폴백한다 — T16-A/T16-G.
        "place": _place_view(link),
        # 이 수집분이 붙을 만한 기존 주문 후보 — 재결제·차액 결제 판별용(T16-C/D).
        # **자동으로 붙이지 않는다.** 근거와 함께 늘어놓고 사람이 고른다.
        "relation": link.relation,
        "candidates": candidates,
        # 정리 카드 1번 칸이 재진술할 **새 집** 숫자(집 단위 — 화면과 서버가 같은 값을 쓴다).
        "household": household,
        "seller_center_url": SELLER_CENTER_URL,
        "payment": build_payment_info(link.raw_snapshot or {}),
        "foms": {
            "customer_name": getattr(order, "customer_name", None),
            "phone": getattr(order, "phone", None),
            "address": getattr(order, "address", None),
            "product": getattr(order, "product", None),
            "options": getattr(order, "options", None),
            "payment_amount": getattr(order, "payment_amount", None),
            # 우리 담당자(2026-09-30). 네이버에는 없는 FOMS 전용 값이라 대조표 줄이 아니라
            # `주문 단위` 제목 줄 칩으로 낸다. 지정 안 된 주문은 칩을 내지 않는다.
            "manager_name": (getattr(order, "manager_name", None) or "").strip() or None,
        },
    }


def _pane_context(db, link: Optional[ExternalOrderLink],
                  *, visible: Optional[list[dict[str, Any]]] = None) -> dict[str, Any]:
    """상세 pane 컨텍스트 — 전체 렌더와 프래그먼트 응답이 **이 함수 하나**를 쓴다.

    계산 경로가 두 벌이 되면 모집단이 갈라진다. pane 의 집은 큐가 아니라
    :func:`_group_of_link`(주문번호 + 집 키 전체)로 만든다 — 큐 모집단은
    ``COLLECTED|LINKED`` + ``reviewed_at IS NULL`` 로 좁혀져 있는데 워커는 집 전체를
    처리한다. 그 차이가 모달 문장에 나오면 "상품주문 1건을 취소합니다"라고 읽고 2건이
    환불된다(2026-08-23 리뷰 F5/H).

    Args:
        db: 요청 스코프 DB 세션.
        link: pane 에 띄울 링크(None 이면 빈 pane).
        visible: 지금 화면에 그린 집 목록(전체 렌더만 넘긴다). 목록 밖 집을 열었을 때
            pane 이 그 사실을 말하게 하는 데만 쓴다(:func:`_selected_offlist`).

    Returns:
        ``selected``·``selected_group``·``selected_household_claimed``·``member_rows``·
        ``cancel_reasons``·``return_reasons``·``selected_offlist`` + 일부 선택
        (NVCLAIM-PARTIAL-01) ``partial_claim_enabled``·``cancel_plan``·``return_plan``
        (게이트 꺼짐이거나 링크 없으면 두 계획은 None).
    """

    household = _group_of_link(db, link) if link is not None else None
    # pane 도 목록 줄과 **같은 판정부**로 표시값을 얻는다 — 프래그먼트만 갈아 끼워도
    # 왼쪽 줄이 같은 말을 하게 하려면 두 화면이 한 함수를 봐야 한다.
    if household is not None:
        _attach_row_view([household])
    member_rows = _member_rows(db, household)
    # 일부 선택 모달의 기본 계획(NVCLAIM-PARTIAL-01). **선택 집 1개**만, 게이트가 켜진
    # 때만 계산한다 — 큐 묶음 전체에 붙이면 목록 렌더가 집 수만큼 커진다(성능 가드).
    # 집 행은 한 번 읽어 취소·반품 두 계획이 나눠 쓴다.
    partial_claim_enabled = is_naver_partial_claim_enabled(session.get("user_id"))
    plan_links = (links_of_group(db, link.id)
                  if (partial_claim_enabled and link is not None) else None)
    return {
        "selected": _triage_pane(db, link) if link is not None else None,
        "selected_group": household,
        "partial_claim_enabled": partial_claim_enabled,
        "cancel_plan": (_claim_plan_view(db, link, "cancel", None, links=plan_links)
                        if plan_links is not None else None),
        "return_plan": (_claim_plan_view(db, link, "return", None, links=plan_links)
                        if plan_links is not None else None),
        # 클레임 판정 모집단도 **형제 전부**다. 확인 완료돼 큐에서 빠진 형제의 취소를 큐
        # 묶음은 못 보는데, 발송처리는 되돌릴 수 없어 그 구멍이 그대로 사고가 된다.
        "selected_household_claimed": _household_has_claim(db, link),
        "member_rows": member_rows,
        # 집 단위 쿠폰 한 줄(2026-08-25) — 행 합계를 사람이 암산하지 않게 한다.
        "coupon_summary": _coupon_summary(member_rows),
        # 금액 합계(2026-09-02) — 행 금액만 있고 총액이 없어 사람이 암산했다.
        "amount_summary": _amount_summary(member_rows),
        # 취소 사유는 네이버 코드가 SSOT 다 — 화면이 따로 목록을 들면 둘이 갈린다.
        "cancel_reasons": CANCEL_REASONS,
        # 반품 사유는 **취소와 다른 목록**이다(T8-S1). 화이트리스트 밖 코드는 라우트가
        # 튕기고 서비스가 한 번 더 본다 — 화면 select 를 믿지 않는다.
        "return_reasons": RETURN_REASONS,
        # 목록 밖 집을 열었는지(리뷰 M-3). 버튼을 막지 않는다 — 사실만 말한다.
        "selected_offlist": _selected_offlist(link, household, visible),
        # 붙어 있는 주문의 **옛 네이버 주문** — 재결제 뒤 정리 대상(NVREPAY-01).
        "selected_origin": _origin_view(db, link, household),
        # 취소·반품이 끝난 ERP 주문을 접는 자리(2026-09-04). 전체 렌더와 조각 렌더가
        # 이 함수 하나를 쓰므로 두 경로의 버튼 조건이 자동으로 같다.
        "ghost_discard": _ghost_discard_view(db, link, role=_request_role()),
        # 머리줄 휴지통 배지(2026-09-07). 위 폐기 블록과 **다른 축**이라 따로 낸다 —
        # 그쪽은 클레임이 있어야 그려지는데 "휴지통에 넣었다"는 사실은 클레임과 무관하다.
        # 판정 축은 그대로다: 이 두 키를 읽는 버튼 조건은 하나도 없다.
        **_order_trash_view(db, link),
        # 반품 거부(T8-S3) 게이트. **꺼져 있으면 버튼 자체를 안 낸다** — 규격이 아직
        # 안 채워져서(설계서 §2) 눌러도 나가지 않는다. 라우트도 같은 게이트로 닫혀 있다:
        # 한쪽만 열면 열린 버튼이 403 을 받는다.
        "return_reject_enabled": is_naver_return_reject_enabled(),
        # 승인 게이트 2종(T9). **따로 판다** — 진짜 클레임 1건에서 취소 승인을 먼저 켜
        # 성공을 확인한 뒤 반품 승인을 켠다. 하나로 묶으면 첫 실호출이 두 배선의 동시
        # 검증이 되어, 실패했을 때 어느 쪽이 틀렸는지 안 갈린다.
        "cancel_approve_enabled": is_naver_cancel_approve_enabled(),
        "return_approve_enabled": is_naver_return_approve_enabled(),
        # 승인은 ADMIN·MANAGER 만(사용자 결정 2026-09-01). 라우트도 같은 조건이다 —
        # 한쪽만 좁히면 열린 버튼이 403 을 받는다.
        "claim_approve_can_act": _request_role() in ("ADMIN", "MANAGER"),
        # 자주 쓰는 거부 문장(채워 넣기 전용)과 우리 글자수 상한. 화면이 목록을 따로 들면
        # 서버 상한과 갈린다 — 잘려 나간 문장이 그대로 구매자에게 간다.
        # 목록은 **DB 가 정본**이다(전역 공유). 저장된 적이 없으면 코드 기본 5종이 온다.
        "return_reject_fills": load_reject_templates(db),
        "return_reject_templates_version": reject_templates_version(db),
        # 문장을 고치는 것은 ADMIN 만(거부 실행은 MANAGER 까지). 라우트도 같은 조건이다.
        "return_reject_can_manage": _request_role() == "ADMIN",
        "return_reject_reason_max": RETURN_REJECT_REASON_MAX,
    }


def _selected_link(db, visible: list[dict[str, Any]]) -> Optional[ExternalOrderLink]:
    """pane 에 띄울 링크 — 주소가 지정한 것 우선, 없으면 보이는 목록의 첫 집.

    기본 선택은 **지금 보이는 목록 안에서** 고른다. 전체에서 고르면 필터를 걸었는데
    목록에 없는 집이 오른쪽에 펼쳐진다(목록엔 없는데 상세만 뜬다).

    Args:
        db: 요청 스코프 DB 세션.
        visible: 현재 필터로 걸러진 집 목록.

    Returns:
        링크(목록이 비고 지정도 없으면 None).
    """
    link_id = request.args.get("link_id", type=int)
    if link_id:
        link = _link_by_id(db, link_id)
        if link is not None:
            return link
    return db.get(ExternalOrderLink, int(visible[0]["id"])) if visible else None


def _render_workbench(db) -> str:
    """워크벤치(게이트 ON) 렌더 — 목록 하나 + 필터 칩 + 상세 pane.

    탭은 처리/이력 둘이다. 예전 ``발주확인 전``·``취소·반품`` 탭은 같은 목록의 필터
    칩으로 내려왔다 — 한 집을 처리하려고 탭을 오가던 것이 이 개편의 출발점이다.
    대조 탭(GAP-01)은 2026-09-29 사용자 결정으로 완전 삭제했다(:data:`WORKBENCH_TABS`).

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        렌더된 HTML.
    """

    active_tab = _active_tab()
    active_filter = _active_filter()
    active_sort = _active_sort()
    if active_tab == "work":
        with phase("wb_work_groups"):
            groups, work_truncated = _work_groups(db, sort=active_sort)
        actionable = _actionable_count(groups)
        # 이 수는 nav 배지(`_workbench_group_count`)와 **같은 정의**다 — 배지는 기본 정렬로
        # 세므로 기본 정렬일 때만 넣는다(다른 정렬은 캡이 자르는 집이 달라 수가 다를 수 있다).
        # 이 화면을 연 직후 브라우저가 배지 숫자를 따로 물으면(`/triage/pending-count`)
        # 같은 계산을 처음부터 다시 돌던 것이 캐시 적중이 된다.
        if active_sort == "new":
            remember_triage_pending_count(actionable)
    else:
        # 이력 탭은 처리 목록·칩·pane 을 **그리지 않는다**(템플릿의 `active_tab == 'work'`
        # 블록 밖). 그런데도 처리 목록 전체를 계산해 이력 탭 render 의 대부분을 썼다
        # (2026-10-02 스테이징 실측 wb_work_groups 511~603ms, render 650~747ms).
        # 이 탭에서 처리 목록이 남기는 값은 탭 배지 `처리 N주문` 하나뿐이고, 그 수는 nav 배지와
        # 같은 정의라 배지 캐시(최대 30초)를 그대로 쓴다. 캐시가 비었으면 얇은 경로로 센다.
        groups, work_truncated = [], False
        with phase("wb_tab_count"):
            # 프리랜서는 처리 탭이 없어 그 배지 수도 세지 않는다.
            actionable = (0 if _viewer_is_freelancer()
                          else int(get_triage_pending_count(db)))
    # nav 뱃지(`inject_status_list` → `get_triage_pending_count`)는 **템플릿 렌더 중**
    # 돌면서 같은 `_work_groups` 를 한 번 더 계산한다. 30초 캐시가 콜드면 그 두 번째
    # 계산이 통째로 더해진다 — 스테이징 실측 콜드 render 1,387ms 중 nvbadge 가 428ms
    # (wb_work_groups 436ms 와 거의 같은 값 = 같은 일을 두 번 한 것).
    # 이 요청은 답을 이미 알고 있으므로 여기 남겨 배지가 재사용하게 한다. 요청 스코프라
    # 신선도 문제가 없고(같은 요청·같은 트랜잭션), `_work_groups` 자체는 순수하게 둔다.
    g.wb_actionable_count = actionable
    visible = [group for group in groups if _group_matches_filter(group, active_filter)]
    # 수집 상태(워터마크·인증 만료일)는 이력 탭에 함께 싣는다. 게이트가 켜지면 옛 수집
    # 화면이 리다이렉트로 닫히는데, 그 화면에만 있던 값이라 여기 없으면 수집이 조용히
    # 멈춰도 아무도 모른다. **ADMIN 전용은 그대로다** — 이력 열람이 회계팀·영업팀까지
    # 열린 뒤에도 이 카드(지금 수집·소급 수집·만료일 등록)는 ADMIN 손잡이다.
    # 2026-11-11: CS 팀도 카드를 받는다 — 단 "지금 수집" 칸만 그린다(``ingest_admin`` 이 False 면
    # 템플릿이 만료일 등록 · 소급 수집을 빼고, 그 라우트들도 ADMIN 전용 그대로다).
    ingest_admin = _is_ingest_admin()
    ingest_status = ({"watermark": _watermark_view(db), "expiry": _expiry_view(db)}
                     if active_tab == "all" and (ingest_admin or can_run_ingest_now(current_user())) else {})
    # 렌더 인자는 **먼저** 만든다 — 인자 식을 `render_template(...)` 괄호 안에 두면
    # 그 조회들이 전부 `wb_template` 으로 계상돼 "템플릿이 300ms" 라는 거짓 판정이 나온다
    # (2026-09-11 실측: 이력 탭 wb_template 173ms 인데 템플릿 안 마커 합은 6ms 였다).
    with phase("wb_history"):
        history_view = _history_view(db) if active_tab == "all" else {}
    naver_readonly = _viewer_is_freelancer()
    with phase("wb_failures"):
        # 실패 띠는 처리 손잡이(재시도 · 확인함)라 프리랜서에게는 싣지 않는다.
        failures_view = [] if naver_readonly else _failure_rows(db)
    with phase("wb_ghosts"):
        ghosts_view = _ghost_view(db) if active_tab == "work" else {"count": 0, "rows": []}
    with phase("wb_partial_claims"):
        partial_claims_view = (_partial_claim_view(db) if active_tab == "work"
                               else {"count": 0, "rows": []})
    with phase("wb_origin_cleanup"):
        origin_cleanup_view = (_origin_cleanup_view(db) if active_tab == "work"
                               else {"count": 0, "rows": [], "truncated": False})
    with phase("wb_bulk_dispatch"):
        bulk_dispatch_view = (_bulk_dispatch_view(db) if active_tab == "work"
                              else {"date": "", "count": 0, "eligible": 0,
                                    "blocked": 0, "rows": []})
    with phase("wb_refresh"):
        refresh_all_view = _refresh_all_view(db) if _is_ingest_admin() else {"count": 0}
        refresh_running_view = (_refresh_running_view(db) if _is_ingest_admin()
                                else {"running": False})
    with phase("wb_counts"):
        filter_counts_view = _filter_counts(groups)
        # 잠긴 집 수는 처리 목록이 있을 때만 뜻이 있다. 이력 탭은 목록을 안 만들었으므로
        # 0 으로 둔다(템플릿도 처리 탭에서만 그린다) — `0 - 배지 수` 로 음수를 싣지 않는다.
        locked_total = len(groups) - actionable if active_tab == "work" else 0
        # 머리줄 `상품주문 N건` 은 탭 배지(손댈 수 있는 집)의 **같은 모집단**을 건으로 센다
        # (결정 3 의 이중 표기 = 한 모집단의 두 단위). 예전에는 잠긴 집까지 더해서
        # "처리 216주문 · 상품주문 989건" 의 989 가 292주문 몫이었다(2026-09-28 스테이징) —
        # 216주문이 989건인 것처럼 읽혔다. 술어는 탭 배지와 같은 `claim` 칩 술어다.
        pending_total = sum(int(group["count"]) for group in groups
                            if not _group_matches_filter(group, "claim"))
    with phase("wb_pane_ctx"):
        # 상세 pane 도 처리 탭에만 있다. 이력 탭은 빈 pane 컨텍스트(키는 같고 선택 없음)를
        # 싣는다 — 그 탭이 읽는 것은 취소·반품 사유 목록(모달)뿐이고 그것은 상수다.
        pane_link = _selected_link(db, visible) if active_tab == "work" else None
        pane_context = _pane_context(db, pane_link, visible=visible)
    with phase("wb_template"):
        return render_template(
            "admin/naver_workbench.html",
            active_tab=active_tab,
            active_filter=active_filter,
            active_sort=active_sort,
            work_groups=visible,
            # 칩 숫자·스트립·탭 배지는 **필터 전 전체**에서 센다(칩을 눌러도 총량은 안 변한다).
            filter_counts=filter_counts_view,
            group_count=len(groups),
            # 스트립·탭 배지·nav 뱃지가 말하는 수 — 손댈 수 있는 집만(계약 §2.4).
            # 잠긴 집은 목록에는 남고 `locked_count` 로 따로 고지된다.
            actionable_count=actionable,
            locked_count=locked_total,
            # 탭 배지와 같은 모집단(손댈 수 있는 집)의 상품주문 건수.
            pending_count=pending_total,
            work_truncated=work_truncated,
            can_view_history=_can_view_history(),
            # 켜진 프리랜서 — 처리 탭 · 행의 '처리 탭으로' 링크를 그리지 않는다(이력 보기만).
            naver_readonly=naver_readonly,
            history=history_view,
            ingest_status=ingest_status,
            ingest_admin=ingest_admin,
            # 소급 수집 날짜 칸의 기본값. 기본 범위는 90일(사용자 결정 2026-09-01)이고
            # 끝은 **어제**다 — 오늘 구간은 정상 5분 스윕이 이미 맡고 있다.
            backfill_defaults=_backfill_defaults(),
            # 실패는 어느 탭에 있든 보여야 한다 — 탭을 옮겼다고 사고가 사라지지 않는다.
            failures=failures_view,
            # 유령 주문(R-2): 네이버 결제가 전부 취소됐는데 살아 있는 ERP 주문.
            # 처리 탭에서만 낸다 — 이력 탭은 지난 기록을 보는 자리라 할 일을 띄우지 않는다.
            ghosts=ghosts_view,
            # 부분 취소 띠(2026-09-21): 집 하나가 통째로 취소·반품됐는데 살아 있는 집이
            # 남아 유령 띠에서 **일부러** 빠진 주문. 유령 판정을 넓히지 않고 띠를 따로
            # 둔다 — 넓히면 "전부 취소"라는 그 띠의 약속이 거짓이 되고 휴지통 버튼의
            # 모집단이 흔들린다.
            partial_claims=partial_claims_view,
            # 재결제 뒤 정리 안 된 옛 네이버 주문(NVREPAY-02). 유령 띠와 같은 자리·같은 규율 —
            # 처리 탭에서만 낸다(이력 탭은 할 일을 띄우는 자리가 아니다).
            origin_cleanup=origin_cleanup_view,
            # 오늘 실측한 네이버 건(NAVER-BULKDISPATCH-01 T2). 처리 탭에서만 센다 — 이력 탭은
            # 지난 일을 보는 자리라 '오늘 5시에 나갈 것'이 낄 자리가 아니다.
            bulk_dispatch=bulk_dispatch_view,
            # 전역 킬스위치. 코호트가 아니다 — 코호트를 쓰면 그 밖의 실측 담당자에게 실행
            # 라우트가 403 이 되어 진입점 두 곳 중 하나가 조용히 죽는다.
            naver_bulk_dispatch_enabled=is_naver_bulk_dispatch_enabled(),
            # 전체 다시 읽기(NVREPAY-03) — 탭과 무관한 수집 전체 조작이라 두 탭 모두에서 낸다.
            # ADMIN 이 아니면 세지도 않는다(버튼이 없으므로 쿼리도 필요 없다). 이력을 보는
            # 회계팀·영업팀도 여기서는 빠진다 — 실행 라우트가 ADMIN 전용이다.
            refresh_all=refresh_all_view,
            # 남이 눌러 놓은 다시 읽기(NVREPAY-05 T1) — 돌고 있으면 버튼 대신 진행을 그린다.
            # 버튼과 같은 자리·같은 권한이라 같은 조건에서만 센다.
            refresh_running=refresh_running_view,
            **pane_context,
        )


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def naver_ingest_triage_pane() -> Any:
    """상세 pane 조각만 돌려준다 — 행을 눌러도 페이지를 통째로 다시 받지 않게.

    읽기 전용 GET 이다(mutation 이 아니라 write manifest 등재도 감사 라벨도 없다).
    컨텍스트는 전체 렌더와 **같은** :func:`_pane_context` 로 만든다 — 계산 경로를 두 벌로
    두면 모달이 재진술하는 건수와 서버가 처리할 건수가 갈린다.

    Query:
        ``link_id``: 열 링크 id(필수).

    Returns:
        pane 조각 HTML(레이아웃 없음). ``link_id`` 누락은 400, 없는 링크는 404.
    """
    link_id = request.args.get("link_id", type=int)
    if not link_id:
        abort(400)
    db = get_db()
    link = _link_by_id(db, link_id)
    if link is None:
        abort(404)
    # EPT-B7(원장 P3-2): 행을 누를 때마다 오는 조각인데 헤더가 없어 서버 시간을 못 읽었다.
    # 전체 렌더와 같은 구간 이름(wb_pane_ctx)으로 나란히 읽힌다.
    with phase("wb_pane_ctx"):
        pane_ctx = _pane_context(db, link)
    _t0 = time.perf_counter()
    response = make_response(render_template("admin/partials/naver_workbench_pane.html",
                                             **pane_ctx))
    apply_ept_b7_render_headers(response, route_id="naver_ingest_triage_pane",
                                render_ms=(time.perf_counter() - _t0) * 1000.0)
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_triage_pane": naver_ingest_triage_pane,
}
