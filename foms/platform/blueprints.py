"""Blueprint registration helpers for the root app entrypoint.

Reads top-to-bottom: imports are grouped loosely by bounded-context lane for
navigation only; **registration order is the runtime contract** and must match
the historical root-app sequence (do not reorder calls below).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from flask import Flask


@dataclass(frozen=True)
class BlueprintBindings:
    """Runtime bindings the root `app` module must keep exporting.

    These are not blueprints: they are callables used during request handling
    and Socket.IO setup. Changing field names or meanings is a breaking change
    for `app.py` / `foms.platform.app_factory` consumers.
    """

    get_user_by_id: Callable[..., Any]
    register_realtime_socketio_handlers: Callable[..., Any]


def register_blueprints(app: Flask) -> BlueprintBindings:
    """Register all blueprints in the existing root-app order."""
    from foms.web.auth import auth_bp, get_user_by_id

    # --- Lane: Auth (also supplies get_user_by_id binding) ---
    app.register_blueprint(auth_bp)

    from foms.web.auth.team_menus import team_menus_bp  # 팀 기본 메뉴(관리자)
    app.register_blueprint(team_menus_bp)

    from foms.platform.erp_blueprint import erp_bp

    # --- Lane: ERP hub / shell ---
    app.register_blueprint(erp_bp)

    # --- Imports: ERP HTML pages + API surfaces (see register block for order) ---
    from foms.web.orders import (
        erp_dashboard_bp,
        erp_history_bp,
        order_edit_bp,
        order_pages_bp,
        order_trash_bp,
    )
    from foms.web.drawing import erp_drawing_workbench_bp
    from foms.web.measurement import dashboards_bp, erp_measurement_dashboard_bp
    from foms.web.shipment import erp_shipment_page_bp
    from foms.web.cs import (
        erp_as_page_bp,
        erp_completion_page_bp,
        erp_settlement_page_bp,
    )
    from foms.web.production import erp_production_page_bp
    from foms.web.construction import erp_construction_page_bp
    from foms.api.files import files_bp
    from foms.api.address import address_bp
    from foms.api.orders import orders_bp
    from foms.api.notifications import notifications_bp
    from foms.api.notifications.push import push_bp, push_state_bp
    from foms.api.shipment import erp_shipment_bp
    from foms.api.measurement import erp_measurement_bp
    from foms.api.erp_map import erp_map_bp
    from foms.api.drawing import (
        erp_orders_as_drawing_bp,
        erp_orders_as_drawing_files_bp,
        erp_orders_drawing_bp,
        erp_orders_drawing_remove_bp,
        erp_orders_draftsman_bp,
        erp_orders_item_cancel_bp,
        erp_orders_revision_bp,
        erp_orders_sheet_factory_bp,
        erp_orders_drawing_wizard_bp,
        erp_orders_drawing_fix_bp,
    )
    from foms.api.production import (erp_orders_as_done_bp, erp_orders_date_done_bp, erp_orders_drawing_request_bp,
                                      erp_orders_factory_done_bp, erp_orders_production_bp)
    from foms.api.construction import erp_orders_construction_bp
    from foms.api.cs import (
        erp_orders_as_bp,
        erp_orders_completion_bp,
        erp_orders_cs_bp,
        settlement_api_bp,
        settlement_channel_api_bp,
    )
    from foms.web.admin import storage_dashboard_bp
    from foms.api.wdcalculator import wdcalculator_bp
    from foms.web.admin import admin_bp, ops_ingest_bp
    from foms.api.attachments import attachments_bp
    from foms.api.tasks import tasks_bp
    from foms.api.events import events_bp
    from foms.api.quest import quest_bp
    from foms.api.erp_orders_blueprint import erp_orders_blueprint_bp
    from foms.api.erp_orders_structured import erp_orders_structured_bp
    from foms.api.erp_order_draft import erp_order_draft_bp
    from foms.api.erp_order_draft_send import erp_order_draft_send_bp
    from foms.api.channel import (
        channel_functions_bp,
        channel_integration_bp,
        channel_shortlink_bp,
        channel_wam_api_bp,
        channel_wam_bp,
        channel_webhooks_bp,
    )
    from foms.services.notifications.realtime_notifications import register_realtime_socketio_handlers
    from foms.api.kakao import kakao_bp
    from foms.api.share import regional_share_bp, share_api_bp, share_view_bp
    from foms.api.erp_estimates import erp_estimates_bp
    from foms.api.foms_rum import foms_rum_bp
    from foms.api.foms_search import foms_search_bp
    from foms.api.fragment import foms_fragment_bp
    from foms.api.ops_drift import ops_drift_bp
    from foms.api.ops_worker_heartbeat import ops_worker_heartbeat_bp
    # OPS-ROUTE-01: foms.api.debug.debug_bp 는 의도적으로 미등록(무인증 /debug-db 봉쇄).

    # --- Registration sequence (frozen): ERP page blueprints ---
    app.register_blueprint(erp_dashboard_bp)
    app.register_blueprint(erp_history_bp)
    app.register_blueprint(erp_drawing_workbench_bp)
    app.register_blueprint(erp_measurement_dashboard_bp)
    app.register_blueprint(erp_shipment_page_bp)
    app.register_blueprint(erp_as_page_bp)
    app.register_blueprint(erp_production_page_bp)
    app.register_blueprint(erp_construction_page_bp)
    app.register_blueprint(erp_completion_page_bp)
    # Core APIs: files / address / orders / notifications / shipment / measurement / map
    app.register_blueprint(files_bp)
    app.register_blueprint(address_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(push_bp)
    app.register_blueprint(push_state_bp)
    app.register_blueprint(erp_shipment_bp)
    app.register_blueprint(erp_measurement_bp)
    app.register_blueprint(erp_map_bp)
    app.register_blueprint(erp_orders_drawing_bp)
    app.register_blueprint(erp_orders_revision_bp)
    app.register_blueprint(erp_orders_draftsman_bp)
    app.register_blueprint(erp_orders_item_cancel_bp)
    app.register_blueprint(erp_orders_drawing_remove_bp)  # 컨펌 전 도면 한 장 빼기(설계서 2026-12-08, DRAWING_REMOVE_ONE)
    app.register_blueprint(erp_orders_sheet_factory_bp)  # 도면 장의 공장 지정(설계서 2026-11-23 §7, DRAWING_TEAM)
    app.register_blueprint(erp_orders_drawing_fix_bp)  # [수정 시작] · [수정 취소](설계서 2026-11-25 N1 · N2, DRAWING_TEAM)
    app.register_blueprint(erp_orders_as_drawing_bp)
    app.register_blueprint(erp_orders_as_drawing_files_bp)  # AS 도면 파일 올리기 · 빼기(설계서 2026-12-24 §3, DRAWING_TEAM)
    app.register_blueprint(erp_orders_drawing_wizard_bp)
    app.register_blueprint(erp_orders_production_bp)
    app.register_blueprint(erp_orders_factory_done_bp)  # 공장마다 제작 완료(설계서 2026-11-23 §7 factory-done, PRODUCTION_EDIT)
    app.register_blueprint(erp_orders_date_done_bp)  # 날짜별 제작 완료(설계서 2026-12-17 §9 date-done, PRODUCTION_EDIT)
    app.register_blueprint(erp_orders_as_done_bp)  # 생산 탭 AS 줄 [AS 생산 완료] · [취소](2026-12-22 as-done, PRODUCTION_EDIT)
    app.register_blueprint(erp_orders_drawing_request_bp)  # 공장 [도면 수정 요청] · 사진(설계서 2026-11-25 N3, PRODUCTION_EDIT)
    app.register_blueprint(erp_orders_construction_bp)
    app.register_blueprint(erp_orders_cs_bp)
    app.register_blueprint(erp_orders_as_bp)
    from foms.api.cs.as_installer_verdict import as_installer_board_bp
    app.register_blueprint(as_installer_board_bp)  # AS 담당 AS 탭 목록 /api/as/installer-board (ASINST-01)
    app.register_blueprint(erp_orders_completion_bp)
    # Storage UI, WD calculator (사내 채팅 chat · /chat 은 CHAT-DEL-01 2026-11-07 삭제)
    app.register_blueprint(storage_dashboard_bp)
    app.register_blueprint(wdcalculator_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(ops_ingest_bp)
    app.register_blueprint(dashboards_bp)
    # Auxiliary APIs: attachments / tasks / events / quest / structured order payloads
    app.register_blueprint(attachments_bp)
    app.register_blueprint(tasks_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(quest_bp)
    app.register_blueprint(erp_orders_blueprint_bp)
    app.register_blueprint(erp_orders_structured_bp)
    app.register_blueprint(erp_order_draft_bp)
    # 마법사 초안 발송(알림톡·실측 PUSH) — 초안 API 바로 뒤(같은 /api/erp/order-draft 계열)
    app.register_blueprint(erp_order_draft_send_bp)
    app.register_blueprint(order_pages_bp)
    app.register_blueprint(order_edit_bp)
    app.register_blueprint(order_trash_bp)
    # Channel: three modules, six registrations (channel_wam exports three blueprints)
    app.register_blueprint(channel_integration_bp)
    app.register_blueprint(channel_functions_bp)
    app.register_blueprint(channel_webhooks_bp)
    app.register_blueprint(channel_shortlink_bp)
    app.register_blueprint(channel_wam_bp)
    app.register_blueprint(channel_wam_api_bp)
    # Kakao: 알림톡 수동 발송(미리보기 + 발송) — 채널톡과 독립된 얇은 계층
    app.register_blueprint(kakao_bp)
    app.register_blueprint(share_view_bp)
    app.register_blueprint(share_api_bp)
    app.register_blueprint(regional_share_bp)  # 지방 주문 도면 자동 보내기 — 관리자 물음 응답(/api/regional-share/*)
    app.register_blueprint(erp_estimates_bp)
    app.register_blueprint(foms_rum_bp)
    app.register_blueprint(foms_search_bp)
    app.register_blueprint(foms_fragment_bp)
    # 정산 대시보드(SETTLE-DASH-01): 페이지 + 집계 API. 위 시퀀스는 런타임 계약이라
    # 재배열하지 않고 **뒤에만** 덧붙인다(경로가 고유해 shadowing 없음).
    app.register_blueprint(erp_settlement_page_bp)
    app.register_blueprint(settlement_api_bp)
    # SETTLE-CHANNEL-01: 채널(네이버) 정산 탭 API. /api/settlement/channel* 은 aggregates·rows 와 prefix 가 달라 겹치지 않는다.
    app.register_blueprint(settlement_channel_api_bp)
    # OPS-DRIFT-01: 드리프트 감사 2종의 admin 전용 조회로(GET 1개). 위 시퀀스와 경로가
    # 겹치지 않아(/api/foms/ops/*) shadowing 이 없고, 규약대로 **뒤에만** 덧붙인다.
    app.register_blueprint(ops_drift_bp)
    app.register_blueprint(ops_worker_heartbeat_bp)
    # OPS-ROUTE-01: debug_bp 미등록 → deployed 앱에 /debug-db 라우트 0.

    # --- Lane: 외부 협력사 화면(PARTNER-02) — /partner(HTML) · /api/partner(JSON). 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다. 협력사 세션은 문지기 허용 목록만 지난다.
    from foms.api.partner import (
        partner_api_bp, partner_as_bp, partner_channel_push_bp, partner_notice_bp, partner_order_delete_bp,
    )
    from foms.web.partner import partner_portal_bp

    app.register_blueprint(partner_api_bp)
    # 협력사 주문 화면 영발 · 발주 PUSH(2026-10-29) — /api/partner/orders/<id>/channel-push 하나뿐이라 겹치지 않는다.
    app.register_blueprint(partner_channel_push_bp)
    # 협력사 공지 확인(2026-11-02) — /api/partner/notices/<id>/ack 하나뿐이라 겹치지 않는다.
    app.register_blueprint(partner_notice_bp)
    # 협력사 주문 지우기(2026-11-04) — /api/partner/orders/<id>/delete 하나뿐이라 겹치지 않는다.
    app.register_blueprint(partner_order_delete_bp)
    # 협력사 AS 접수 · 수정 · AS방 PUSH(2026-11-13) — /api/partner/orders/<id>/as(…) 는 이 Blueprint 하나뿐이다.
    app.register_blueprint(partner_as_bp)
    app.register_blueprint(partner_portal_bp)

    # --- Lane: FOMS 공지사항(본사 · 협력사, 2026-11-02 설계서 2026-11-02-foms-notices). 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.notices import notices_admin_api_bp, notices_api_bp
    from foms.web.admin.notices import notices_admin_bp
    from foms.web.notices import notices_web_bp

    app.register_blueprint(notices_admin_api_bp)
    app.register_blueprint(notices_api_bp)
    app.register_blueprint(notices_admin_bp)
    app.register_blueprint(notices_web_bp)

    # --- Lane: AI 도면팀원 학습 요약(GET /api/drawing-agent/digest, 토큰 전용 · 읽기만). 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다. 설계서 docs/plans/2026-10-27-drawing-ai-teammate-spec.md
    from foms.api.drawing_agent import drawing_agent_bp

    app.register_blueprint(drawing_agent_bp)

    # --- Lane: AI 상담팀원 관리 패널 JSON(/api/admin/cs-agent/*, ADMIN 만 · 쓰기는 CSRF). 화면(/admin/cs-agent)은
    # admin_bp 에 붙는다. 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다. 설계서 2026-10-27-cs-ai-agent 16.1
    from foms.api.admin import cs_agent_admin_api_bp

    app.register_blueprint(cs_agent_admin_api_bp)

    # --- Lane: AI 상담팀원 PC 반복 비상 정지 읽기(GET /api/cs-agent/pc-switch, 머리값 열쇠 전용 · 읽기만). 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다. 토큰 읽기 길(drawing_agent digest)과 같은 꼴.
    from foms.api.cs_agent_pc import cs_agent_pc_bp

    app.register_blueprint(cs_agent_pc_bp)

    # --- Lane: AI 상담 초안 [보내기] · [수정하기](플랜 C10-3 · 설계서 17.2.1 링크 길) — 짧은 화면(/cs-agent/turns/<id>/send ·
    # edit, 로그인 · 상담 직원 · ADMIN) + JSON(/api/cs-agent/turns/<id>/*, 쓰기는 CSRF · 정책 CS_AGENT_SEND). 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.cs_agent_send import cs_agent_send_api_bp
    from foms.web.cs_agent_send import cs_agent_send_page_bp

    app.register_blueprint(cs_agent_send_page_bp)
    app.register_blueprint(cs_agent_send_api_bp)

    # --- Lane: AI 초안 채널톡 안 작은 창(WAM — 설계서 17.2.2) — 빈 틀 화면(/channel/wam/cs-draft, 로그인 없음 · 글 없음).
    # 글 · 보내기는 서명된 앱 함수(/api/channel/functions)로만. 옛 /channel/wam 블루프린트와 따로라 그 410 앞 검사를 타지
    # 않는다. 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.web.cs_draft_wam import cs_draft_wam_bp

    app.register_blueprint(cs_draft_wam_bp)

    # --- Lane: [수정하기] '왜 고쳤나요(자세히)' · 사진(설계서 17.6.1 · D94) — JSON(/api/cs-agent/turns/<id>/edit-detail ·
    # edit-photos, 쓰기는 CSRF · 정책 CS_AGENT_SEND) + 주간 고침 안 승인(/api/admin/cs-agent/fix-proposals, ADMIN 만 · 정책
    # ADMIN_OPS). 사진 원본 보기는 위 화면 블루프린트(/cs-agent/turns/<id>/photos/<seq>)다. 경로가 고유해 shadowing 이 없고
    # 규약대로 **뒤에만** 덧붙인다.
    from foms.api.cs_agent_edit_detail import cs_agent_edit_api_bp
    from foms.api.cs_agent_fix_proposals import cs_agent_fix_api_bp

    app.register_blueprint(cs_agent_edit_api_bp)
    app.register_blueprint(cs_agent_fix_api_bp)

    # --- Lane: 회사 지식(HAUD master brain 설계서 7.5 · ⑤-2) — 화면(/brain · /brain/items/<키>) + 읽기 JSON(/api/brain/*).
    # ADMIN · 층 승인자 팀 MANAGER 만(그 밖 404) · 모두 GET(쓰기 없음). 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만**
    # 덧붙인다.
    from foms.api.brain import brain_api_bp
    from foms.web.brain import brain_web_bp

    app.register_blueprint(brain_web_bp)
    app.register_blueprint(brain_api_bp)

    # --- Lane: 회사 지식 제안함 · 다시 확인 · 판 되돌리기(설계서 7.5 화면 4 · 5 · 6 · ⑤-3) — JSON(/api/brain/inbox · proposals ·
    # recheck · releases/<번호>/rollback · metrics). 쓰기는 CSRF · 정책 MANAGER_MUTATION(판 되돌리기 ADMIN_OPS), 실제 결정 판정은
    # 서비스(층 승인자 · 사장님 몫 — D101). 읽기 API 와 같은 접두지만 경로가 겹치지 않고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.brain_review import brain_review_api_bp

    app.register_blueprint(brain_review_api_bp)

    # --- Lane: 회사 지식 물어보기(직원 챗봇 — 설계서 10절 · D88 · D99 · ⑤-5) — JSON(/api/brain/chat/*). 여는 단계(admin → leads →
    # all)는 라우트가 다시 보고 그 밖 404 · 쓰기는 CSRF · 정책 BRAIN_ASK(설정 저장 ADMIN_OPS). 챗봇은 지식 정본을 쓰지 않는다.
    # 같은 접두 아래 고유 경로(/chat/…)라 겹치지 않고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.brain_chat import brain_chat_api_bp

    app.register_blueprint(brain_chat_api_bp)

    # --- Lane: 문장으로 고치기(설계서 2026-11-18-brain-sentence-change 11절) — JSON(/api/brain/change-requests …). 스위치
    # brain_change_request(사람별 · brain_ui 필요) · 관리자 또는 층 승인자만(그 밖 404) · 쓰기는 CSRF. 정본 쓰기는 지금 제안 →
    # 반영 길 그대로. 같은 접두 아래 고유 경로(/change-requests)라 겹치지 않고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.brain_change_requests import brain_change_api_bp

    app.register_blueprint(brain_change_api_bp)

    # --- Lane: 협력사 단가표(ADMIN 전용 JSON — /api/admin/partners/<id>/price-lists, 설계서 2026-11-03-partner-statement
    # §5.1). 화면은 admin_bp 의 /admin/partners/<id>/price-list. 쓰기는 CSRF · 정책 ADMIN_OPS. 경로가 고유해 shadowing 이
    # 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.partner_price_list import partner_price_list_api_bp

    app.register_blueprint(partner_price_list_api_bp)

    # --- Lane: 협력사 주문 옵션 직원 읽기(GET /api/orders/<id>/partner-options — 도면 전달 창, 설계서 2026-11-03-partner-statement
    # §5.3). 읽기 전용. 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.partner_options_staff import partner_options_staff_api_bp

    app.register_blueprint(partner_options_staff_api_bp)

    # --- Lane: 협력사 거래명세서 우리 CS(화면 /erp/partner-statements · JSON /api/partner-statements — 설계서
    # 2026-11-03-partner-statement §5.5). ADMIN 또는 CS 권한 팀만, 쓰기는 CSRF · 정책 PARTNER_STATEMENT. 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.partner_payments_staff import partner_payments_staff_api_bp
    from foms.api.partner_statements_staff import partner_statements_staff_api_bp
    from foms.web.cs.partner_statements import erp_partner_statements_page_bp

    app.register_blueprint(partner_statements_staff_api_bp)
    # 입금 장부(5단계 — /api/partner-payments): 명세서와 같은 권한 · 정책.
    app.register_blueprint(partner_payments_staff_api_bp)
    # 단가표 전 주문 옵션 채우기(결정 12 — /api/partner-statements/fill · /orders/<id>/options): 같은 권한 · 정책.
    from foms.api.partner_option_fill_staff import partner_option_fill_api_bp

    app.register_blueprint(partner_option_fill_api_bp)
    app.register_blueprint(erp_partner_statements_page_bp)

    # --- Lane: 협력사 거래명세서 협력사 쪽(화면 /partner/statements · JSON /api/partner/statements — 설계서
    # 2026-11-03-partner-statement §5.6). 협력사 계정만(partner_required · 문지기 허용 목록). 경로가 고유해 shadowing 이
    # 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.partner.statements import partner_statements_api_bp
    from foms.web.partner.statements import partner_statements_portal_bp

    app.register_blueprint(partner_statements_api_bp)
    app.register_blueprint(partner_statements_portal_bp)

    # --- Lane: Infra liveness (Railway healthcheck / keep-warm 프로브) ---
    from foms.api.health import health_bp

    app.register_blueprint(health_bp)

    # --- Lane: 프리랜서 영업 수수료 설정(JSON — /api/admin/sales-freelancers, 설계서 2026-11-06-freelancer-sales-commission
    # §2.3 · §9). 읽기 회계팀 · 관리자, 쓰기 ADMIN(CSRF · 정책 ADMIN_OPS). 화면(/admin/sales-freelancers)은 admin_bp 에 붙는다.
    # 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.admin import sales_freelancers_admin_api_bp

    app.register_blueprint(sales_freelancers_admin_api_bp)

    # --- Lane: 프리랜서 영업 수수료 탭(JSON — /api/sales-commission, 설계서 2026-11-06-freelancer-sales-commission §2.1 · §9).
    # 읽기 · 쓰기 모두 회계팀 · 관리자(is_accounting_or_admin), 쓰기는 CSRF · 정책 SALES_COMMISSION_WRITE. 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.sales_commission import sales_commission_api_bp

    app.register_blueprint(sales_commission_api_bp)

    # --- Lane: 설치 시공비(JSON — /api/installer-pay, 설계서 2026-12-09-installer-pay §5.3). 읽기 · 쓰기 모두
    # 회계팀 · 관리자(is_accounting_or_admin), 쓰기는 CSRF · 정책 INSTALLER_PAY_WRITE. 경로가 고유해 shadowing 이
    # 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.installer_pay import installer_pay_api_bp

    app.register_blueprint(installer_pay_api_bp)

    # --- Lane: 프리랜서 "내 수수료" 화면(HTML — /erp/my-commission, 설계서 2026-11-06-freelancer-sales-commission §2.2 · §9).
    # 켜진 프리랜서는 본인 것만, 회계팀 · 관리자는 ?user_id= 로 대신 보기. 템플릿 전역 함수(서랍 링크 · 발주사 선택지)도
    # 이 블루프린트가 붙인다. 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.web.sales_commission import sales_commission_web_bp

    app.register_blueprint(sales_commission_web_bp)

    # --- Lane: 생산 파트 표시 쓰기(JSON — /api/production/part-marks · /part-marks/basic, 설계서
    # 2026-11-09-tablet-production-ui §15.4). 파트 계정은 자기 파트만 · 관리자는 아무 파트나, 쓰기는 CSRF · 정책
    # PRODUCTION_PART_MARK. 같은 Blueprint 에 읽기 둘이 붙는다(GET /part-marks 30초 받아 오기 · GET /part-history 바뀐 기록
    # 목록 — 2026-11-23 §4-11, ``foms/api/production/__init__.py`` 가 모듈을 import). 경로가 고유해 shadowing 이 없고
    # 규약대로 **뒤에만** 덧붙인다.
    from foms.api.production import production_part_marks_bp

    app.register_blueprint(production_part_marks_bp)

    # --- Lane: 생산 현장 알람 다시 받기(JSON — GET /api/production/alarms/pending, 설계서 2026-11-28-production-floor-alarm §4-4 ·
    # 약속 7). 로그인한 계정의 안 누른 생산 알람만(긴급 72시간 · 띠 12시간), 스위치 FOMS_PRODUCTION_FLOOR_ALARM 이 꺼지면 빈 목록.
    # 읽기 전용이라 쓰기 정책 · CSRF 대상이 아니다. 이 모듈이 실릴 때 알람 모듈에 종 숫자 캐시 비우기를 꽂는다(WORKER 도 앱을
    # 만들 때 같이 실린다). 경로가 고유해 shadowing 이 없다.
    from foms.api.production import production_alarms_bp

    app.register_blueprint(production_alarms_bp)

    # --- Lane: 생산 도면 펜 기록(JSON — GET · PUT · DELETE /api/production/drawing-notes, 설계서 2026-11-28-production-pen-record
    # §8). 스위치 FOMS_PRODUCTION_PEN_RECORD 가 꺼지면 셋 다 404. 쓰기 둘은 CSRF · 정책 PRODUCTION_EDIT(핸들러가 '펜 기록 쓰기'
    # 칸을 더 본다). 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.production import production_drawing_notes_bp

    app.register_blueprint(production_drawing_notes_bp)

    # --- Lane: 접목판 승인 대기 — ERP 할 일 제안 JSON(/api/erp-actions/*, 설계서 2026-11-14-foms-graft 3.6). 여는 사람은
    # actions 스위치가 켜진 내부 직원(그 밖 404) · 쓰기 셋은 CSRF · 정책 STAFF_MUTATION(할 일의 정책은 처리기 안에서 다시 본다).
    # 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.erp_actions import erp_actions_api_bp

    app.register_blueprint(erp_actions_api_bp)

    # --- Lane: 접목판 AI 직원 — JSON(/api/ai-staff · /api/ai-staff/<열쇠> · POST /api/ai-staff/levels, 설계서
    # 2026-11-14-foms-graft 3.10). 여는 사람은 새 화면 스위치가 켜진 회사 지식 ADMIN · MANAGER(그 밖 404) · 수준 고치기는
    # CSRF · 정책 ADMIN_OPS(처리기 안에서 ADMIN 을 다시 본다). 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.ai_staff import ai_staff_api_bp

    app.register_blueprint(ai_staff_api_bp)

    # --- Lane: 생산 '불량' 탭 [처리했어요] · [처리 취소](JSON — POST /api/orders/<id>/production/defects/<defect_id>/resolve, 설계서
    # 2026-12-01-production-defect-board §4-1 ②). 스위치 FOMS_PRODUCTION_DEFECT_BOARD 가 꺼지면 404. 쓰기는 CSRF · 정책 PRODUCTION_EDIT
    # (처리기가 반장 · 관리자로 더 좁힌다). 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.production import erp_orders_production_defects_bp

    app.register_blueprint(erp_orders_production_defects_bp)

    # --- Lane: 생산 화면 언어 [한 | EN] 본인 저장(JSON — POST /api/production/lang, 설계서 2026-12-03-production-english §4-5).
    # 스위치 FOMS_PRODUCTION_LANG 이 꺼지면 404. 쓰기는 CSRF · 정책 ACCOUNT_SELF(로그인한 본인 — 처리기가 생산 화면을 볼 수 있는 계정으로
    # 더 좁히고 늘 자기 계정 행만 바꾼다). 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.production import production_lang_bp

    app.register_blueprint(production_lang_bp)

    # --- Lane: 펜 진단 로그 — ?pendebug=1 태블릿만(JSON — POST /api/production/pen-log, 2026-12-10). 검사만 하고 로그 한 줄, DB 에 쓰지 않는다.
    from foms.api.production import production_pen_log_bp

    app.register_blueprint(production_pen_log_bp)

    # --- Lane: 펜 점 단위 녹화 — 정해 둔 계정만(JSON — GET /api/production/pen-rec/state · POST /api/production/pen-rec, 2026-12-20). 검사하고 gz 를 R2 비공개에 둔다.
    from foms.api.production import production_pen_rec_bp

    app.register_blueprint(production_pen_rec_bp)

    # --- Lane: 생산 자재 입력 JSON API 여덟 길(설계서 2026-12-17-production-materials §4). 스위치 FOMS_PRODUCTION_MATERIALS 가 꺼지면 404.
    # 쓰기 다섯은 CSRF · 정책 PRODUCTION_EDIT(매니페스트 두 곳). 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.production import production_materials_bp

    app.register_blueprint(production_materials_bp)

    # --- Lane: 기사님 폰 명세서(HTML — /erp/my-installer-pay, 설계서 2026-12-09-installer-pay §5.3 · §5.6.4 ④).
    # GET 만, 시공비 설정에 계정이 붙은 기사님 본인의 마감한 달만(대신 보기 없음). 템플릿 전역 함수(서랍 '내 시공비'
    # 링크)도 이 블루프린트가 붙인다. 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.web.installer_pay import installer_pay_web_bp

    app.register_blueprint(installer_pay_web_bp)

    # --- Lane: 재시공(장 하나만 다시 만들기) JSON API(설계서 2026-12-16-remake-one-item §4). 스위치 FOMS_REMAKE_ENABLED 가
    # 꺼지면 모든 경로가 404 다. 경로가 고유해 shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.remake import remake_api_bp

    app.register_blueprint(remake_api_bp)

    # --- Lane: 시공팀 휴무 신청(JSON — 설계서 2026-12-17-installer-dayoff-and-notices §1). 기사님 폰 GET · POST
    # /api/construction/dayoff(+ /<id>/cancel) 와 출고 담당 GET /api/shipment/dayoff · POST /<id>/approve · /<id>/reject.
    # 쓰기는 CSRF · 정책 CONSTRUCTION_EDIT(신청 · 취소) · SHIPMENT_REFERENCE(받아 주기 · 안 됨) 뒤에 있다. 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.api.construction.dayoff import installer_dayoff_bp
    from foms.api.shipment.dayoff import shipment_dayoff_bp

    app.register_blueprint(installer_dayoff_bp)
    app.register_blueprint(shipment_dayoff_bp)

    # --- Lane: 알림 여는 길(HTML 넘김 — GET /erp/notifications/<번호>/open, 설계서 2026-12-17-notification-text-and-link §3-1).
    # 폰 알림 · 알림 창이 이 길만 가리키고, 받은 사람인지 본 뒤 읽음으로 적고 그 화면으로 넘긴다. 경로가 고유해
    # shadowing 이 없고 규약대로 **뒤에만** 덧붙인다.
    from foms.web.notification_open import notification_open_bp

    app.register_blueprint(notification_open_bp)

    # --- Lane: 도면팀 펜 최종 저장(GET · PUT /api/orders/<id>/final-pen, 스위치 FOMS_DRAWING_FINAL_PEN, 쓰기 CSRF · DRAWING_ASSIGNED)
    from foms.api.drawing.final_pen import erp_orders_final_pen_bp

    app.register_blueprint(erp_orders_final_pen_bp)

    # --- Lane: 도면팀 받은 요청 서랍(GET /erp/api/drawing-workbench/request-drawer, 스위치 FOMS_DRAWING_REQUEST_DRAWER)
    from foms.api.drawing.request_drawer import drawing_request_drawer_bp

    app.register_blueprint(drawing_request_drawer_bp)

    # --- Lane: 도면 작업실 보드 검색 — 끝난 주문 찾기(GET /erp/api/drawing-workbench/as-search, 읽기 전용 · 뒤에만 덧붙임)
    from foms.api.drawing.as_search import drawing_as_search_bp
    app.register_blueprint(drawing_as_search_bp)
    from foms.api.production import production_inspect_photos_bp  # 최종 검수 사진 JSON API(설계서 2026-12-23, 쓰기 CSRF · PRODUCTION_PART_MARK)
    app.register_blueprint(production_inspect_photos_bp)

    return BlueprintBindings(
        get_user_by_id=get_user_by_id,
        register_realtime_socketio_handlers=register_realtime_socketio_handlers,
    )
