"""채널톡 받기의 주소. 읽힐 때 받기와 명령에 꼭 있어야 하는 열쇠가 갖춰졌는지 살핀다."""

from __future__ import annotations

from foms.areas.channel_inbound.routes import functions, short_link, webhooks
from foms.areas.channel_inbound.service.function_keys import validate_function_config
from foms.areas.channel_inbound.service.startup import validate_webhook_config

__all__ = ["NEW_VIEWS"]

NEW_VIEWS = {
    "channel_webhooks.handle_webhook": webhooks.handle_webhook,
    "channel_functions.handle_function": functions.handle_function,
    "channel_shortlink.wam_retired": short_link.wam_retired,
    "channel_shortlink.redirect_short_wam_link": short_link.redirect_short_wam_link,
}

validate_function_config()
validate_webhook_config()
