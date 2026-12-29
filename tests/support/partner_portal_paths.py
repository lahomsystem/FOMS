"""협력사 화면 구역 시험이 쓰는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from types import ModuleType
from typing import Any

import pytest

from tests.support.area_paths import AreaPaths

_OLD = "foms.services.partners"
_API = "foms.api.partner"
_AS_API = "foms.api.partner.as_intake"
_WEB = "foms.web.partner"

_NEW = "foms.areas.partner_portal.service"
_NEW_QUERIES = "foms.areas.partner_portal.queries"
_NEW_ROUTES = "foms.areas.partner_portal.routes"

_CODE = {
    # 주문 넣기 · 담당 바꾸기 · 실측 요청
    "ATTRIBUTE_KEYS": (f"{_OLD}.orders:ATTRIBUTE_KEYS", f"{_NEW}.orders:ATTRIBUTE_KEYS"),
    "DIM_LIMIT": (f"{_OLD}.orders:DIM_LIMIT", f"{_NEW}.orders:DIM_LIMIT"),
    "MAX_SPEC_ROWS": (f"{_OLD}.orders:MAX_SPEC_ROWS", f"{_NEW}.orders:MAX_SPEC_ROWS"),
    "change_partner_order_manager": (f"{_OLD}.manager:change_partner_order_manager", f"{_NEW}.manager:change_partner_order_manager"),
    "create_partner_order": (f"{_OLD}.orders:create_partner_order", f"{_NEW}.orders:create_partner_order"),
    "drawing_request_missing": (f"{_OLD}.measure_ready:drawing_request_missing", f"{_NEW}.measure_ready:drawing_request_missing"),
    "set_partner_user_phone": (f"{_OLD}.manager:set_partner_user_phone", f"{_NEW}.manager:set_partner_user_phone"),
    # 주문 목록과 상세
    "REVISION_WORK": (f"{_OLD}.order_list:REVISION_WORK", f"{_NEW}.order_list:REVISION_WORK"),
    "build_partner_order_view": (f"{_OLD}.view:build_partner_order_view", f"{_NEW}.view:build_partner_order_view"),
    "date_cell": (f"{_OLD}.list_view:date_cell", f"{_NEW}.list_view:date_cell"),
    "event_lines": (f"{_OLD}.history:_event_lines", f"{_NEW}.history:_event_lines"),
    "partner_list_filters": (f"{_OLD}.order_list:partner_list_filters", f"{_NEW}.order_list:partner_list_filters"),
    "partner_order_board": (f"{_OLD}.order_list:partner_order_board", f"{_NEW}.order_list:partner_order_board"),
    "partner_order_history": (f"{_OLD}.history:partner_order_history", f"{_NEW}.history:partner_order_history"),
    "partner_turn_count": (f"{_OLD}.order_list:partner_turn_count", f"{_NEW_QUERIES}.order_list:partner_turn_count"),
    "pick_sort": (f"{_OLD}.list_view:pick_sort", f"{_NEW}.list_view:pick_sort"),
    # 제품 옵션
    "ItemOptionsError": (f"{_OLD}.item_options:ItemOptionsError", "foms.areas.partner_portal.schemas.item_options:ItemOptionsError"),
    "clean_item_options": (f"{_OLD}.item_options:clean_item_options", f"{_NEW}.item_options:clean_item_options"),
    "confirm_partner_options": (f"{_OLD}.item_options:confirm_partner_options", f"{_NEW}.item_options:confirm_partner_options"),
    "diff_options": (f"{_OLD}.item_options:diff_options", f"{_NEW}.item_options:diff_options"),
    "options_summary": (f"{_OLD}.item_options:options_summary", f"{_NEW}.item_options:options_summary"),
    "pick_lists": (f"{_OLD}.item_options:pick_lists", f"{_NEW}.item_options:pick_lists"),
    # 도면
    "build_partner_drawing_tab": (f"{_OLD}.drawing_tab:build_partner_drawing_tab", f"{_NEW}.drawing_tab:build_partner_drawing_tab"),
    "partner_drawing_turn": (f"{_OLD}.notify:partner_drawing_turn", f"{_NEW}.notify:partner_drawing_turn"),
    "request_partner_revision": (f"{_OLD}.revision:request_partner_revision", f"{_NEW}.revision:request_partner_revision"),
    "saved_drawing_thumbs": (f"{_OLD}.drawing_list_thumbs:saved_drawing_thumbs", f"{_NEW}.drawing_list_thumbs:saved_drawing_thumbs"),
    # 시공 희망일 · 시공 달력 · 출고
    "partner_construction_calendar": (f"{_OLD}.construction_calendar:partner_construction_calendar",
                                      f"{_NEW}.construction_calendar:partner_construction_calendar"),
    "partner_shipment_board": (f"{_OLD}.shipment_board:partner_shipment_board", f"{_NEW}.shipment_board:partner_shipment_board"),
    "pending_request": (f"{_OLD}.schedule_request:pending_request", f"{_NEW}.schedule_request:pending_request"),
    "pending_request_counts": (f"{_OLD}.schedule_request:pending_request_counts", f"{_NEW}.schedule_request:pending_request_counts"),
    "pending_request_ids_by_date": (f"{_OLD}.schedule_request:pending_request_ids_by_date",
                                    f"{_NEW}.schedule_request:pending_request_ids_by_date"),
    "pending_request_texts": (f"{_OLD}.schedule_request:pending_request_texts", f"{_NEW}.schedule_request:pending_request_texts"),
    "recent_partner_schedule_changes": (f"{_OLD}.schedule_request:recent_partner_schedule_changes",
                                        f"{_NEW}.schedule_request:recent_partner_schedule_changes"),
    "request_text": (f"{_OLD}.schedule_request:request_text", f"{_NEW}.schedule_request:request_text"),
    "shipment_board_module": (f"{_OLD}.shipment_board", f"{_NEW}.shipment_board"),
    "shipment_pending_requests": (f"{_OLD}.schedule_request:shipment_pending_requests",
                                  f"{_NEW}.schedule_request:shipment_pending_requests"),
    # AS 접수 · 완공 사진
    "DEFAULT_RESEND_NOTE": (f"{_OLD}.as_intake:DEFAULT_RESEND_NOTE", f"{_NEW}.as_intake:DEFAULT_RESEND_NOTE"),
    "MODE_NEW": (f"{_OLD}.as_intake:MODE_NEW", f"{_NEW}.as_intake:MODE_NEW"),
    "as_mode": (f"{_OLD}.as_intake:as_mode", f"{_NEW}.as_intake:as_mode"),
    "as_progress_for_partner": (f"{_OLD}.completion:as_progress_for_partner", f"{_NEW}.completion:as_progress_for_partner"),
    "completion_context": (f"{_WEB}:_completion_context", f"{_NEW_ROUTES}.pages:_completion_context"),
    "photos_with_urls": (f"{_WEB}:_with_urls", f"{_NEW_ROUTES}.pages:_with_urls"),
    "push_change_note": (f"{_OLD}.as_intake:push_change_note", f"{_NEW}.as_intake:push_change_note"),
    "stage_allows_as": (f"{_OLD}.as_intake:stage_allows_as", f"{_NEW}.as_intake:stage_allows_as"),
    # 빠진 영발 챙겨 보내기
    "catch_up_measure_pushes": (f"{_API}.channel_push:catch_up_measure_pushes", f"{_NEW_ROUTES}.channel_push:catch_up_measure_pushes"),
    "measure_catch_up_on": (f"{_OLD}.channel_push:measure_catch_up_on", f"{_NEW}.channel_push:measure_catch_up_on"),
    # 협력사에 보내는 알림과 공지
    "create_partner_notice": (f"{_OLD}.notices:create_partner_notice", f"{_NEW_QUERIES}.notices:create_partner_notice"),
    "notify_partner_construction_done": (f"{_OLD}.notify:notify_partner_construction_done",
                                         f"{_NEW}.notify:notify_partner_construction_done"),
    "notify_partner_staff": (f"{_OLD}.notify:notify_partner_staff", f"{_NEW}.notify:notify_partner_staff"),
    "pending_partner_notices": (f"{_OLD}.notices:pending_partner_notices", f"{_NEW_QUERIES}.notices:pending_partner_notices"),
}

# 옛 파일 하나가 새 코드에서 여러 파일로 갈라졌거나, 스위치를 켜도 옛 함수를 부르는 쪽이 남아 있으면
# "이름@읽는 곳" 으로 줄을 나눠 적는다. patch_all 은 이름이 같은 줄을 모두 바꾼다.
_PATCHES = {
    # 파일 저장소
    "get_storage@orders": (f"{_API}:get_storage", f"{_NEW_ROUTES}.orders:get_storage"),
    "get_storage@drawing": (f"{_API}:get_storage", f"{_NEW_ROUTES}.drawing:get_storage"),
    "get_storage@as_intake": (f"{_AS_API}:get_storage", f"{_NEW_ROUTES}.as_intake:get_storage"),
    "schedule_order_attachment_thumbnail_generation@orders": (
        f"{_API}:schedule_order_attachment_thumbnail_generation",
        f"{_NEW_ROUTES}.orders:schedule_order_attachment_thumbnail_generation"),
    "schedule_order_attachment_thumbnail_generation@as_intake": (
        f"{_AS_API}:schedule_order_attachment_thumbnail_generation",
        f"{_NEW_ROUTES}.as_intake:schedule_order_attachment_thumbnail_generation"),
    # 도면 수정 요청이 직원에게 보내는 푸시
    "revision_push": (f"{_API}:enqueue_push_for_notification", f"{_NEW_ROUTES}.drawing:enqueue_push_for_notification"),
    # 협력사에 가는 푸시. 도면 · 시공 · 주문 화면은 새 코드를 켜도 옛 notify 를 부르고, 시공일이 바뀔 때 도는 훅도 옛 것 하나다.
    "partner_push@portal": (f"{_OLD}.notify:enqueue_push_for_notification", f"{_NEW}.notify:enqueue_push_for_notification"),
    "partner_push@staff_screens": (f"{_OLD}.notify:enqueue_push_for_notification", f"{_OLD}.notify:enqueue_push_for_notification"),
    "partner_push@date_hook": (f"{_OLD}.notify_listeners:enqueue_push_for_notification",
                               f"{_OLD}.notify_listeners:enqueue_push_for_notification"),
    # 영발 · 발주방에 보낼 글
    "channel_push_text": (f"{_API}.channel_push:build_partner_push_text", f"{_NEW_ROUTES}.channel_push:build_partner_push_text"),
    # AS 접수
    "as_channel_push": (f"{_AS_API}:run_manual_push", f"{_NEW_ROUTES}.as_intake:run_manual_push"),
    "as_construction_photos": (f"{_AS_API}:construction_photos_for_partner", f"{_NEW_ROUTES}.as_intake:construction_photos_for_partner"),
    "as_form_view": (f"{_OLD}.as_intake:form_view", f"{_NEW}.as_intake:form_view"),
    # 주문 지우기가 채널톡에 남기는 글
    "delete_channel_group": (f"{_OLD}.order_delete:get_routing_group_id", f"{_NEW}.order_delete:get_routing_group_id"),
    "delete_channel_ready": (f"{_OLD}.order_delete:is_configured", f"{_NEW}.order_delete:is_configured"),
    "delete_channel_send": (f"{_OLD}.order_delete:send_group_message", f"{_NEW}.order_delete:send_group_message"),
    # 그 밖
    "calendar_today": (f"{_OLD}.construction_calendar:get_today_kst", f"{_NEW}.construction_calendar:get_today_kst"),
    "load_products": (f"{_WEB}:load_products", f"{_NEW_ROUTES}.pages:load_products"),
    "revision_can_read": (f"{_OLD}.revision:partner_can_read_order", f"{_NEW}.revision:partner_can_read_order"),
    "revision_files": (f"{_OLD}.revision:normalize_revision_files", f"{_NEW}.revision:normalize_revision_files"),
}

_FILES = {
    # 협력사가 올린 파일의 바이트를 서버가 직접 받는 코드
    "UPLOAD_SOURCES": (("foms/api/partner/__init__.py",),
                       ("foms/areas/partner_portal/routes/orders.py", "foms/areas/partner_portal/routes/drawing.py")),
    # 화면이 싣는 스크립트와 CSS 의 이름
    "CALENDAR_SCRIPT": ("js/partner/partner-calendar.js", "dist/partner-portal-home.js"),
    "ITEMS_SCRIPT": ("js/partner/partner-items.js", "dist/partner-portal-order.js"),
    "ORDER_PHOTO_SCRIPT": ("js/partner/partner-photo-stage.js", "dist/partner-portal-order.js"),
    "NOTICE_SCRIPT": ("js/partner/partner-notice.js", "dist/partner-portal-shell.js"),
    "PUSH_SCRIPT": ("js/partner/partner-push.js", "dist/partner-portal-shell.js"),
    "SHIPMENT_CSS": ("css/contexts/partner/partner-shipment.css", "dist/partner-portal-shipment.css"),
}

_TABLE = AreaPaths("partner_portal", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)


def patch_all(monkeypatch: pytest.MonkeyPatch, name: str, value: Any) -> None:
    """`name` 을 읽어 쓰는 자리를 모두 `value` 로 바꾼다.

    Raises:
        KeyError: 표에 없는 이름이다.
    """
    keys = [key for key in _PATCHES if key.partition("@")[0] == name]
    if not keys:
        raise KeyError(name)
    for key in keys:
        monkeypatch.setattr(*patch_target(key), value)
