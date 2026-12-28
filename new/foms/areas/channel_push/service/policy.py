"""어느 방으로 보낼지와 글 · 첨부의 꼴을 정한다."""

from __future__ import annotations

import html
import logging
from typing import Any, Dict, List

from foms.core.settings import env_text
from foms.platform.base_url import get_base_url

logger = logging.getLogger("foms.services.channel_policy")

__all__ = [
    "DEDUPE_WINDOWS",
    "build_message_blocks",
    "get_routing_group_id",
    "build_message_template",
    "apply_attachment_policy",
]

DEDUPE_WINDOWS = {
    "manual": 0,
}

# 더는 글을 보내지 않기로 한 방.
RETIRED_CHANNEL_GROUP_IDS = frozenset({"554075"})

# 채널톡 메시지 하나에 붙일 수 있는 파일 수.
MAX_MANUAL_ATTACHMENTS = 20


class ChannelGroupBlockedError(RuntimeError):
    """채널톡 방으로 보낼 수 없다. 닫은 방이거나 방 번호를 정해 두지 않았다. 부르는 쪽은 보내지 않고 기록만 남긴다."""


class ChannelGroupRetiredError(ChannelGroupBlockedError):
    """보내려는 방이 닫은 방이다."""

    def __init__(self, group_id: str) -> None:
        self.group_id = group_id
        super().__init__(f"ChannelTalk group {group_id} is retired")


class ChannelGroupUnconfiguredError(ChannelGroupBlockedError):
    """방 번호를 적은 환경변수가 없거나 비어 있다. 서버마다 방이 달라서 코드에는 방 번호를 적어 두지 않는다."""

    def __init__(self, env_name: str) -> None:
        self.env_name = env_name
        self.group_id = ""
        super().__init__(f"ChannelTalk group env {env_name} is not set")


def _group_from_env(env_name: str) -> str:
    """환경변수에 적어 둔 방 번호를 읽는다.

    Raises:
        ChannelGroupUnconfiguredError: 없거나 비어 있다.
    """
    value = env_text(env_name)
    if not value:
        raise ChannelGroupUnconfiguredError(env_name)
    return value


def is_retired_channel_group_id(group_id: Any) -> bool:
    """더는 글을 보내지 않기로 한 방인지 본다."""
    return str(group_id or "").strip() in RETIRED_CHANNEL_GROUP_IDS


def _build_order_detail_link(order_id: Any) -> str | None:
    """주문 보기 주소를 만든다. 서버 주소(FOMS_BASE_URL)를 모르면 ``None`` 이고, 부르는 쪽은 링크 줄을 뺀다."""
    erp_url = get_base_url()
    if not erp_url:
        logger.warning("[채널톡] FOMS_BASE_URL 없음 — 주문 보기 링크를 뺀다 order=%s", order_id)
        return None
    fallback = f"{erp_url}/edit/{order_id}?open=erp-order"
    try:
        return f"{erp_url}/erp/orders/{int(order_id)}/mobile"
    except (TypeError, ValueError):
        return fallback


# 채널톡은 비었거나 빈칸뿐인 줄을 그리지 않는다. 줄을 띄우려면 접히지 않는 빈칸(nbsp)을 보내야 한다.
_BLANK_LINE_VALUE = "\u00a0"


def _text_block(value: str) -> dict[str, str]:
    """채널톡 글 한 줄. 채널톡이 글자 그대로 보여 주므로 ``&lt;`` 같은 꼴로 바꾸지 않는다."""
    return {"type": "text", "value": value}


def _manual_push_body_lines(user_message: str, change_note: str | None = None) -> list[str]:
    """보낼 글을 줄 단위로 나눈다. 다시 보내는 글이면 맨 위에 바뀐 내용을 붙인다.

    Args:
        user_message: 보낼 글.
        change_note: 무엇이 바뀌었는지 적은 글. 있으면 ``[수정]`` 줄 아래에 붙인다.

    Returns:
        한 줄에 하나씩 든 목록.
    """
    text = str(user_message or "").strip()
    note = str(change_note or "").strip()
    lines: list[str] = []
    if note:
        lines.append("[수정]")
        lines.extend(note.splitlines())
        # 바뀐 내용과 본문 사이를 한 줄 띄운다.
        lines.append("")
    if text:
        lines.extend(text.splitlines())
    return lines


def _neutralize_markup(line: str) -> str:
    """꺾쇠를 모양이 비슷한 전각 글자로 바꾼다.

    채널톡은 줄의 글을 태그로 읽는다. ``W<1500`` 처럼 꺾쇠가 그대로 있으면 422 로 메시지 전체를 거절한다.
    ``&lt;`` 로 바꾸면 제대로 보이는지 확인되지 않았고, ``&`` 는 그대로 보내도 된다.
    """
    return line.replace("<", "＜").replace(">", "＞")


def _paragraph_blocks(lines: List[str]) -> list[dict[str, str]]:
    """한 줄을 채널톡 글 덩어리 하나로 바꾼다.

    채널톡은 덩어리 안의 줄 바꿈을 빈칸으로 접는다. 그래서 줄마다 덩어리를 따로 만들고,
    빈 줄은 접히지 않는 빈칸으로 바꿔 띄어 놓은 모양을 지킨다.
    """
    return [
        _text_block(_neutralize_markup(line) if line.strip() else _BLANK_LINE_VALUE)
        for line in lines
    ]


def build_message_blocks(event_type: str, data: Dict[str, Any]) -> list[dict[str, str]]:
    """방에 보일 글을 채널톡 덩어리로 만든다. 서버 주소를 알면 맨 아래에 주문 보기 링크를 붙인다.

    Raises:
        ValueError: ``event_type`` 이 ``manual`` 이 아니다.
    """
    if event_type != "manual":
        raise ValueError(f"Unsupported ChannelTalk event_type for blocks: {event_type}")

    order_id = data.get("order_id", "?")
    detail_url = data.get("detail_url") or _build_order_detail_link(order_id)
    user_message = str(data.get("text", "")).strip()
    change_note = str(data.get("change_note") or "").strip() if data.get("is_retry") else ""
    lines = _manual_push_body_lines(user_message, change_note or None)
    blocks = _paragraph_blocks(lines)
    if detail_url:
        blocks.append(
            {
                "type": "text",
                "value": f"🔗 <link type=\"url\" value=\"{html.escape(detail_url, quote=True)}\">주문 보기</link>",
            }
        )
    return blocks


def get_routing_group_id(event_type: str, order_info: Dict[str, Any] = None) -> str:
    """보내기 종류(``push_kind``)에 맞는 방 번호를 준다.

    방 번호는 환경변수에서만 읽는다. 모르는 종류거나 종류를 적지 않았으면 영발방이다.

    Args:
        event_type: 늘 ``manual`` 이다.
        order_info: 보낼 내용. ``push_kind`` 만 본다.

    Returns:
        방 번호. 긴급방(``urgent_measure``)은 정해 두지 않았으면 빈 글이다.

    Raises:
        ChannelGroupUnconfiguredError: 긴급방이 아닌데 방 번호를 정해 두지 않았다.
        ChannelGroupRetiredError: 닫은 방이다.
    """
    _ = event_type
    push_kind = (order_info or {}).get("push_kind", "measurement")
    if push_kind == "drawing":
        group_id = _group_from_env("CHANNEL_GROUP_DRAWING")
    elif push_kind == "estimate":
        group_id = _group_from_env("CHANNEL_GROUP_ESTIMATE")
    elif push_kind == "as":
        group_id = _group_from_env("CHANNEL_GROUP_AS")
    elif push_kind == "measure_room":
        group_id = _group_from_env("CHANNEL_GROUP_MEASURE_ROOM")
    elif push_kind == "drawing_room":
        group_id = _group_from_env("CHANNEL_GROUP_DRAWING_ROOM")
    elif push_kind == "urgent_measure":
        # 긴급방은 비워 두면 채널톡으로 보내지 않겠다는 뜻이다. 부르는 쪽이 빈 글을 보고 건너뛴다.
        group_id = env_text("CHANNEL_GROUP_URGENT_MEASURE")
    else:
        group_id = _group_from_env("CHANNEL_GROUP_MEASUREMENT")

    if is_retired_channel_group_id(group_id):
        raise ChannelGroupRetiredError(str(group_id).strip())
    return group_id


def build_message_template(event_type: str, data: Dict[str, Any]) -> str:
    """같은 글을 덩어리로 나누지 않고 글자로만 만든다.

    빈 줄이 여러 번 이어져도 하나로 줄이고, 서버 주소를 알면 맨 아래에 주문 주소를 붙인다.

    Raises:
        ValueError: ``event_type`` 이 ``manual`` 이 아니다.
    """
    if event_type != "manual":
        raise ValueError(f"Unsupported ChannelTalk event_type for template: {event_type}")

    order_id = data.get("order_id", "?")
    detail_url = data.get("detail_url") or _build_order_detail_link(order_id)
    link_str = f"🔗 주문 상세 보기: {detail_url}" if detail_url else ""
    user_message = str(data.get("text", "")).strip()
    change_note = str(data.get("change_note") or "").strip() if data.get("is_retry") else ""
    body_lines = _manual_push_body_lines(user_message, change_note or None)
    paragraphs: list[str] = []
    paragraph: list[str] = []
    for line in body_lines:
        if line.strip():
            paragraph.append(line)
            continue
        if paragraph:
            paragraphs.append("\n".join(paragraph))
            paragraph = []
    if paragraph:
        paragraphs.append("\n".join(paragraph))
    body = "\n\n".join(paragraphs)
    return "\n\n".join(part for part in (body, link_str) if part)


def apply_attachment_policy(files: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """채널톡이 받는 개수까지만 파일을 남긴다."""
    return files[:MAX_MANUAL_ATTACHMENTS]
