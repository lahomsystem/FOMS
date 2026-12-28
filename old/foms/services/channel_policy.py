"""ChannelTalk routing and manual ERP push message policy."""

from __future__ import annotations

import html
import logging
import os
from typing import Any, Dict, List

from foms.platform.base_url import get_base_url

logger = logging.getLogger(__name__)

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

# Group 554075 was explicitly retired from outbound FOMS push on 2026-07-06.
RETIRED_CHANNEL_GROUP_IDS = frozenset({"554075"})

# ChannelTalk 1메시지당 최대 첨부 수. 채널톡이 10→20으로 상향(2026-06).
MAX_MANUAL_ATTACHMENTS = 20


class ChannelGroupBlockedError(RuntimeError):
    """채널톡 방으로 보낼 수 없을 때의 공통 부모(닫은 방 · 방 번호 미설정). 부르는 쪽은 '안 보냄 + 기록'으로 받는다."""


class ChannelGroupRetiredError(ChannelGroupBlockedError):
    """Raised when a ChannelTalk push targets a retired team-chat group."""

    def __init__(self, group_id: str) -> None:
        self.group_id = group_id
        super().__init__(f"ChannelTalk group {group_id} is retired")


class ChannelGroupUnconfiguredError(ChannelGroupBlockedError):
    """방 번호 환경변수가 없거나 비어 있다. 코드에 기본 방 번호를 두지 않는다(서비스마다 env 가 다르다)."""

    def __init__(self, env_name: str) -> None:
        self.env_name = env_name
        self.group_id = ""
        super().__init__(f"ChannelTalk group env {env_name} is not set")


def _group_from_env(env_name: str) -> str:
    """방 번호 환경변수를 읽는다. 없거나 비어 있으면 :class:`ChannelGroupUnconfiguredError`."""
    value = (os.environ.get(env_name) or "").strip()
    if not value:
        raise ChannelGroupUnconfiguredError(env_name)
    return value


def is_retired_channel_group_id(group_id: Any) -> bool:
    """Return whether outbound push to ``group_id`` has been retired."""
    return str(group_id or "").strip() in RETIRED_CHANNEL_GROUP_IDS


def _build_order_detail_link(order_id: Any) -> str | None:
    """주문 보기 주소. 서버 주소(FOMS_BASE_URL)가 없으면 ``None`` — 링크 줄을 빼고 보낸다."""
    erp_url = get_base_url()
    if not erp_url:
        logger.warning("[채널톡] FOMS_BASE_URL 없음 — 주문 보기 링크를 뺀다 order=%s", order_id)
        return None
    fallback = f"{erp_url}/edit/{order_id}?open=erp-order"
    try:
        return f"{erp_url}/erp/orders/{int(order_id)}/mobile"
    except (TypeError, ValueError):
        return fallback


# ChannelTalk가 빈/공백-only block value를 렌더 시 collapse(HTML 공백 접힘)하므로,
# 섹션 구분용 빈 줄은 non-breaking space로 보내야 실제 빈 줄로 그려진다.
_BLANK_LINE_VALUE = "\u00a0"


def _text_block(value: str) -> dict[str, str]:
    """ChannelTalk text blocks are plain text; do not HTML-escape body content."""
    return {"type": "text", "value": value}


def _manual_push_body_lines(user_message: str, change_note: str | None = None) -> list[str]:
    """Build the single-line list for a manual push (resend header + conversion body).

    Each element is one visual line. Multi-line inputs (note/body) are pre-split so the
    caller can map one line to one ChannelTalk block.

    Args:
        user_message: ERP conversion text (고객명 ~).
        change_note: Re-push note; when set, prepends ``[수정]`` and the note lines.

    Returns:
        Flat line list consumed by ``_paragraph_blocks``.
    """
    text = str(user_message or "").strip()
    note = str(change_note or "").strip()
    lines: list[str] = []
    if note:
        lines.append("[수정]")
        lines.extend(note.splitlines())
        # Blank line: separates the [수정] header from the body — a paragraph break for the
        # plainText fallback and a real empty line in the block builder (rendered via nbsp).
        lines.append("")
    if text:
        lines.extend(text.splitlines())
    return lines


def _neutralize_markup(line: str) -> str:
    return line.replace("<", "＜").replace(">", "＞")


def _paragraph_blocks(lines: List[str]) -> list[dict[str, str]]:
    """Map each line to its own ChannelTalk text block, preserving blank lines.

    ChannelTalk renders every block on its own line but interprets the block ``value`` as
    HTML, so a raw ``\\n`` inside a single block collapses (HTML whitespace folding) instead
    of breaking. Line breaks must therefore be structural: one block per line.

    Blank lines (섹션 구분용 줄 띄움) would vanish for the same reason — an empty or
    whitespace-only value renders as zero-height HTML. They are emitted as a non-breaking
    space so ChannelTalk draws a real empty line, reproducing the ERP conversion text 그대로.
    """
    # ChannelTalk parses block values as markup: a bare "<" (e.g. "W<1500") makes the whole
    # push fail with 422 "block value not parsable". Swap angle brackets for fullwidth look-alikes
    # (entities like &lt; are not proven to render; raw "&" already works and is kept).
    return [
        _text_block(_neutralize_markup(line) if line.strip() else _BLANK_LINE_VALUE)
        for line in lines
    ]


def build_message_blocks(event_type: str, data: Dict[str, Any]) -> list[dict[str, str]]:
    """Render ChannelTalk rich blocks for manual ERP push."""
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
    """Return the ChannelTalk group id for a manual ERP push.

    Routing branches on ``push_kind``:
        - ``drawing`` (발주 PUSH): 도면 그룹(``CHANNEL_GROUP_DRAWING``).
        - ``estimate`` (견적서 PUSH): 견적서 그룹(``CHANNEL_GROUP_ESTIMATE``).
        - ``as`` (AS PUSH): AS 그룹(``CHANNEL_GROUP_AS``).
        - ``measure_room`` (실측 PUSH): 실측 그룹(``CHANNEL_GROUP_MEASURE_ROOM``).
        - ``drawing_room`` (도면방 PUSH): 도면방 그룹(``CHANNEL_GROUP_DRAWING_ROOM``).
        - ``urgent_measure`` (당일 실측 긴급 자동 알림): 긴급방(``CHANNEL_GROUP_URGENT_MEASURE``,
          없거나 비면 빈 문자열 = 채널톡 길 끔).
        - 그 외(영발 PUSH, 기본): 영발 그룹(``CHANNEL_GROUP_MEASUREMENT``).

    Args:
        event_type: 항상 ``manual``.
        order_info: ``push_kind`` 키를 포함할 수 있는 dispatch payload.

    Returns:
        ChannelTalk 그룹 id 문자열.

    각 방 번호는 환경변수에서만 읽는다(코드에 기본값 없음).

    Raises:
        ChannelGroupUnconfiguredError: 방 번호 환경변수가 없거나 비었다(긴급방 제외).
        ChannelGroupRetiredError: resolved group id is explicitly retired.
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
        # 긴급방만 '비워 두면 채널톡 길 끔'(부르는 쪽이 빈 값을 보고 건너뜀)이라 오류 대신 빈 문자열을 돌려준다.
        group_id = (os.environ.get("CHANNEL_GROUP_URGENT_MEASURE") or "").strip()
    else:
        group_id = _group_from_env("CHANNEL_GROUP_MEASUREMENT")

    if is_retired_channel_group_id(group_id):
        raise ChannelGroupRetiredError(str(group_id).strip())
    return group_id


def build_message_template(event_type: str, data: Dict[str, Any]) -> str:
    """Render plain-text body for manual ERP push."""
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
    """Apply a simple attachment cap for manual push."""
    return files[:MAX_MANUAL_ATTACHMENTS]
