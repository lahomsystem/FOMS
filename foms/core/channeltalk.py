"""채널톡으로 글을 보내는 문."""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from types import ModuleType
from typing import ParamSpec, TypeVar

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

P = ParamSpec("P")
R = TypeVar("R")


def _look_up_each_time(module: ModuleType, sender: Callable[P, R]) -> Callable[P, R]:
    """부를 때마다 모듈에서 함수를 다시 찾는다. 시험이 보내기를 가짜로 바꿔 끼우면 이 문으로도 진짜 글이 나가지 않는다."""
    name = sender.__name__

    @wraps(sender)
    def call(*args: P.args, **kwargs: P.kwargs) -> R:
        return getattr(module, name)(*args, **kwargs)

    return call


is_configured = _look_up_each_time(channel_client, channel_client.is_configured)
build_channel_bot_name = _look_up_each_time(channel_client, channel_client.build_channel_bot_name)
send_group_message = _look_up_each_time(channel_client, channel_client.send_group_message)
send_user_chat_message = _look_up_each_time(channel_client, channel_client.send_user_chat_message)
send_user_chat_buttons = _look_up_each_time(channel_client, channel_client.send_user_chat_buttons)
label_user_chat = _look_up_each_time(channel_client, channel_client.label_user_chat)
open_api_headers = _look_up_each_time(channel_client, channel_client._open_api_headers)
send_public_bot_message = _look_up_each_time(channel_send, channel_send.send_public_bot_message)
send_private_memo = _look_up_each_time(channel_memo, channel_memo.send_private_memo)
