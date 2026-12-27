"""새 주문 초안과 등록 시험이 바꿔 끼우는 이름마다 옛 자리와 새 자리를 적은 표."""
from __future__ import annotations

from typing import Any

from tests.support.area_paths import AreaPaths

_NEW = "foms.areas.order_new"

_TABLE = AreaPaths("order_new", {}, {
    "get_or_create_identity": ("foms.services.orders.order_create:get_or_create_identity", f"{_NEW}.service.create:get_or_create_identity"),
    "apply_draft_fields": ("foms.services.order_draft_service:_apply_draft_fields", f"{_NEW}.service.drafts:_apply_draft_fields"),
    "get_draft": ("foms.services.order_draft_service:get_draft", f"{_NEW}.service.drafts:get_draft"),
    "upload_storage": ("foms.api.erp_order_draft:get_storage", f"{_NEW}.service.draft_save:get_storage"),
    "promote_storage": ("foms.services.order_draft_attachments:get_storage", f"{_NEW}.service.draft_attachments:get_storage"),
    "channel_is_configured": ("foms.api.erp_order_draft_send:channel_is_configured", f"{_NEW}.service.send:channel_is_configured"),
    "channel_status_is_configured": ("foms.api.erp_order_draft_send:channel_is_configured", f"{_NEW}.routes.send:channel_is_configured"),
}, {})

patch_target = _TABLE.patch_target


def __getattr__(name: str) -> Any:
    return _TABLE.get(name)
