"""AS 방에 함께 보낼 사진을 고른다."""

from __future__ import annotations

from typing import Any

from foms.areas.channel_push.service.policy import MAX_MANUAL_ATTACHMENTS
from foms.services.attachment_sort import attachment_sort_key
from foms.services.orders.as_log import current_as_round

__all__ = [
    "last_pushed_max_attachment_id",
    "select_as_push_attachments",
]


def _attachment_id(attachment: Any) -> int:
    """첨부 번호. 없거나 숫자가 아니면 0."""
    try:
        return int(getattr(attachment, "id", 0) or 0)
    except (TypeError, ValueError):
        return 0


def last_pushed_max_attachment_id(prev_push: Any) -> int:
    """지난번에 AS 방으로 보낸 첨부 번호 가운데 가장 큰 것.

    ``max_attachment_id`` 를 먼저 보고, 없으면 ``attachment_ids`` 에서 가장 큰 것을 찾는다.

    Args:
        prev_push: 지난번에 보낸 기록(``structured_data['channeltalk_push_as']``).

    Returns:
        가장 큰 첨부 번호. 보낸 기록이 없으면 0.
    """
    if not isinstance(prev_push, dict):
        return 0
    raw_max = prev_push.get("max_attachment_id")
    if isinstance(raw_max, int) and raw_max > 0:
        return raw_max
    ids = prev_push.get("attachment_ids")
    if isinstance(ids, list):
        numeric = [int(i) for i in ids if isinstance(i, int)]
        if numeric:
            return max(numeric)
    return 0


def _round_by_log_id(sd: Any) -> dict[str, int]:
    """AS 기록 번호마다 몇 회차인지 적은 표. 지운 기록은 빼고, 회차가 없는 옛 기록은 1회차로 본다."""
    entries = ((sd or {}).get("shipment") or {}).get("as_log")
    out: dict[str, int] = {}
    if not isinstance(entries, list):
        return out
    for entry in entries:
        if not isinstance(entry, dict) or entry.get("deleted") is True:
            continue
        log_id = str(entry.get("id") or "")
        if not log_id:
            continue
        raw_round = entry.get("round")
        out[log_id] = raw_round if isinstance(raw_round, int) and raw_round >= 1 else 1
    return out


def select_as_push_attachments(
    sd: Any,
    attachments: list[Any],
    prev_push: Any = None,
    *,
    limit: int = MAX_MANUAL_ATTACHMENTS,
) -> list[Any]:
    """AS 방으로 보낼 첨부를 고른다.

    이번 회차의 기록에 붙은 것을 고른다. 하나도 없으면 지난번에 보낸 뒤로 올린 것을 고르고,
    그것도 없으면 모두 고른다.

    Args:
        sd: 주문 structured_data.
        attachments: 그 주문의 AS 첨부. 차례는 아무래도 좋다.
        prev_push: 지난번에 보낸 기록(``structured_data['channeltalk_push_as']``).
        limit: 몇 개까지 고를지.

    Returns:
        화면에 늘어놓은 차례대로다. ``limit`` 을 넘으면 뒤쪽 것을 남긴다.
    """
    items = [a for a in attachments if getattr(a, "storage_key", None)]
    if not items:
        return []

    rounds = _round_by_log_id(sd)
    current_round = current_as_round(sd or {})
    picked = [
        a for a in items
        if rounds.get(str(getattr(a, "as_log_id", None) or "")) == current_round
    ]
    if not picked:
        last_id = last_pushed_max_attachment_id(prev_push)
        picked = [a for a in items if _attachment_id(a) > last_id]
    if not picked:
        picked = list(items)

    # 뒤쪽부터 세어 남기고 차례를 되돌린다. 앞에서부터 세면 방금 올린 사진이 잘려 나간다.
    picked.sort(key=attachment_sort_key, reverse=True)
    return sorted(picked[: max(0, limit)], key=attachment_sort_key)
