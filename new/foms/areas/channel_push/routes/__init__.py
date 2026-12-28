"""채널톡 보내기의 주소."""

from __future__ import annotations

from foms.areas.channel_push.routes import health, preview, push, quote_image

__all__ = ["NEW_VIEWS"]

NEW_VIEWS = {
    "channel_integration.api_channel_push_manual": push.api_channel_push_manual,
    "channel_integration.api_channel_push_preview": preview.api_channel_push_preview,
    "channel_integration.api_channel_push_estimate": quote_image.api_channel_push_estimate,
    "channel_integration.api_channel_health": health.api_channel_health,
    "channel_integration.api_channel_admin_delivery_status": health.api_channel_admin_delivery_status,
}
