"""알림톡 시험이 부르는 이름이 옛 코드와 새 코드 어디에 있는지 적은 표."""

from __future__ import annotations

from types import ModuleType
from typing import Any

from tests.support.area_paths import AreaPaths

_CODE: dict[str, tuple[str, str]] = {
    "PARTNER_ORDER_REASON": ("foms.services.kakao_alimtalk:PARTNER_ORDER_REASON", "foms.areas.alimtalk.service.send:PARTNER_ORDER_REASON"),
    "_already_sent": ("foms.services.kakao_alimtalk:_already_sent", "foms.areas.alimtalk.service.history:_already_sent"),
    "_ineligible_reason": ("foms.services.kakao_alimtalk:_ineligible_reason", "foms.areas.alimtalk.service.send:_ineligible_reason"),
    "_record_history": ("foms.services.kakao_alimtalk:_record_history", "foms.areas.alimtalk.service.history:_record_history"),
    "_solapi_lookup_channel": ("foms.services.kakao_alimtalk:_solapi_lookup_channel", "foms.areas.alimtalk.service.provider:_solapi_lookup_channel"),
    "_solapi_send": ("foms.services.kakao_alimtalk:_solapi_send", "foms.areas.alimtalk.service.provider:_solapi_send"),
    "_solapi_send_text": ("foms.services.kakao_alimtalk:_solapi_send_text", "foms.areas.alimtalk.service.provider:_solapi_send_text"),
    "brand_config": ("foms.services.kakao_alimtalk:brand_config", "foms.areas.alimtalk.service.provider:brand_config"),
    "build_dedupe_key": ("foms.services.kakao_alimtalk:build_dedupe_key", "foms.areas.alimtalk.schemas.template:build_dedupe_key"),
    "build_draft_dedupe_key": ("foms.services.kakao_alimtalk:build_draft_dedupe_key", "foms.areas.alimtalk.schemas.template:build_draft_dedupe_key"),
    "build_draft_history_entry": ("foms.services.kakao_alimtalk:build_draft_history_entry", "foms.areas.alimtalk.service.history:build_draft_history_entry"),
    "build_draft_schedule_signature": ("foms.services.kakao_alimtalk:build_draft_schedule_signature", "foms.areas.alimtalk.schemas.template:build_draft_schedule_signature"),
    "confirm_channel": ("foms.services.kakao_alimtalk:confirm_channel", "foms.areas.alimtalk.service.channel:confirm_channel"),
    "draft_ineligible_reason": ("foms.services.kakao_alimtalk:draft_ineligible_reason", "foms.areas.alimtalk.service.send:draft_ineligible_reason"),
    "extract_valid_phone": ("foms.services.kakao_alimtalk:extract_valid_phone", "foms.areas.alimtalk.schemas.template:extract_valid_phone"),
    "is_alimtalk_retryable_error": ("foms.services.kakao_alimtalk:is_alimtalk_retryable_error", "foms.areas.alimtalk.service.provider:is_alimtalk_retryable_error"),
    "is_configured": ("foms.services.kakao_alimtalk:is_configured", "foms.areas.alimtalk.service.provider:is_configured"),
    "is_text_channel": ("foms.services.kakao_alimtalk:is_text_channel", "foms.areas.alimtalk.service.channel:is_text_channel"),
    "maybe_send_measure_alimtalk": ("foms.services.kakao_alimtalk:maybe_send_measure_alimtalk", "foms.areas.alimtalk.service.send:maybe_send_measure_alimtalk"),
    "render_preview": ("foms.services.kakao_alimtalk:render_preview", "foms.areas.alimtalk.schemas.template:render_preview"),
    "resolve_brand": ("foms.services.kakao_alimtalk:resolve_brand", "foms.areas.alimtalk.service.provider:resolve_brand"),
    "send_alimtalk": ("foms.services.kakao_alimtalk:send_alimtalk", "foms.areas.alimtalk.service.send:send_alimtalk"),
    "send_alimtalk_for_sd": ("foms.services.kakao_alimtalk:send_alimtalk_for_sd", "foms.areas.alimtalk.service.send:send_alimtalk_for_sd"),
    "sender_phone": ("foms.services.kakao_alimtalk:sender_phone", "foms.areas.alimtalk.service.provider:sender_phone"),
}

#: 가짜는 만든 파일이 아니라 그 이름을 읽어 쓰는 파일에 끼운다.
_PATCHES: dict[str, tuple[str, str]] = {
    "_solapi_send": (
        "foms.services.kakao_alimtalk:_solapi_send",
        "foms.areas.alimtalk.service.send:_solapi_send",
    ),
    "_solapi_lookup_channel": (
        "foms.services.kakao_alimtalk:_solapi_lookup_channel",
        "foms.areas.alimtalk.service.channel:_solapi_lookup_channel",
    ),
    "enqueue_side_effect": (
        "foms.services.kakao_alimtalk:enqueue_side_effect",
        "foms.areas.alimtalk.service.send:enqueue_side_effect",
    ),
    "_dispatch": (
        "foms.services.kakao_alimtalk:_dispatch",
        "foms.areas.alimtalk.service.send:_dispatch",
    ),
    "_session_factory": (
        "foms.services.kakao_alimtalk:_session_factory",
        "foms.areas.alimtalk.service.send:_session_factory",
    ),
    "route_is_configured": (
        "foms.api.kakao:is_configured",
        "foms.areas.alimtalk.routes.api:is_configured",
    ),
    "route_send_alimtalk": (
        "foms.api.kakao:send_alimtalk",
        "foms.areas.alimtalk.routes.api:send_alimtalk",
    ),
    "route_confirm_channel": (
        "foms.api.kakao:confirm_channel",
        "foms.areas.alimtalk.routes.api:confirm_channel",
    ),
}

_FILES: dict[str, tuple[str, str]] = {
    "send_script": ("js/orders/erp-alimtalk-send.js", "dist/alimtalk-send.js"),
    "trace_script": ("js/orders/erp-alimtalk-trace.js", "dist/alimtalk-trace.js"),
}

_TABLE = AreaPaths("alimtalk", _CODE, _PATCHES, _FILES)


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)


def patch_target(name: str) -> tuple[ModuleType, str]:
    """시험이 바꿔치기할 (모듈, 속성 이름)을 준다."""
    return _TABLE.patch_target(name)
