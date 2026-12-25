"""채널톡으로 글을 보내고, 채널톡에 쌓인 상담을 읽는 문."""

from __future__ import annotations

from typing import Any

import requests

from foms.core.old_place import look_up_each_time
from foms.services import channel_client, channel_memo, channel_send
from foms.services.channel_client import _OPEN_API_BASE as OPEN_API_BASE
from foms.services.channel_memo import WAM_NAMES, PrivateOptionMissing
from foms.services.channel_send import CHAT_ID

__all__ = [
    "CHAT_ID",
    "OPEN_API_BASE",
    "WAM_NAMES",
    "PrivateOptionMissing",
    "build_channel_bot_name",
    "is_configured",
    "label_user_chat",
    "open_api_get",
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


def open_api_get(url: str, **options: Any) -> requests.Response:
    """채널톡에서 상담이나 파일을 읽어 온다. ``timeout`` 을 비롯한 나머지 값은 ``requests.get`` 에 그대로 넘긴다.

    보내기와 같은 자리의 ``requests`` 를 쓴다. 시험이 그 자리 하나만 가짜로 바꾸면 읽기와 보내기가 함께 막힌다.
    """
    return channel_client.requests.get(url, **options)
