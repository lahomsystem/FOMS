"""채널톡으로 글을 보내는 문."""

from __future__ import annotations

from foms.core.old_place import look_up_each_time
from foms.services import channel_client, channel_memo, channel_send
from foms.services.channel_memo import WAM_NAMES, PrivateOptionMissing
from foms.services.channel_send import CHAT_ID

__all__ = [
    "CHAT_ID",
    "WAM_NAMES",
    "PrivateOptionMissing",
    "build_channel_bot_name",
    "is_configured",
    "label_user_chat",
    "open_api_headers",
    "send_group_message",
    "send_private_memo",
    "send_public_bot_message",
    "send_user_chat_buttons",
    "send_user_chat_message",
]

is_configured = look_up_each_time(channel_client, channel_client.is_configured)
build_channel_bot_name = look_up_each_time(channel_client, channel_client.build_channel_bot_name)
send_group_message = look_up_each_time(channel_client, channel_client.send_group_message)
send_user_chat_message = look_up_each_time(channel_client, channel_client.send_user_chat_message)
send_user_chat_buttons = look_up_each_time(channel_client, channel_client.send_user_chat_buttons)
label_user_chat = look_up_each_time(channel_client, channel_client.label_user_chat)
open_api_headers = look_up_each_time(channel_client, channel_client._open_api_headers)
send_public_bot_message = look_up_each_time(channel_send, channel_send.send_public_bot_message)
send_private_memo = look_up_each_time(channel_memo, channel_memo.send_private_memo)
