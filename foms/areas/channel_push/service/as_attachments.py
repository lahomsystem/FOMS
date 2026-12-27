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
    """첨부 id 를 int 로 읽는다(없거나 비정상이면 0)."""
    try:
        return int(getattr(attachment, "id", 0) or 0)
    except (TypeError, ValueError):
        return 0


def last_pushed_max_attachment_id(prev_push: Any) -> int:
    """직전 AS PUSH 에 실린 첨부 id 최대값. 이력이 없으면 0.

    ``max_attachment_id`` 가 정본이고, 그 값이 없는 구이력에서는 ``attachment_ids`` 로
    폴백한다(둘 다 AS-FRESH-01 T9 부터 기록된다).

    Args:
        prev_push: ``structured_data['channeltalk_push_as']`` (dict 가 아니면 무시).

    Returns:
        첨부 id 최대값(없으면 0).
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
    """as_log 항목 id → 소속 회차. 삭제 항목은 제외하고, round 없는 구항목은 1회차."""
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
    """AS PUSH 로 보낼 첨부를 고른다(모듈 docstring 의 3단 규칙).

    Args:
        sd: 주문 structured_data.
        attachments: 그 주문의 ``category='as'`` 첨부(순서 무관).
        prev_push: ``structured_data['channeltalk_push_as']`` 직전 이력.
        limit: 전송 상한(기본 = 채널톡 수동 push 정책 상한).

    Returns:
        선정된 첨부를 **sort_order 오름차순**(NULL 은 id 폴백)으로. 상한 초과 시
        남는 쪽은 **시퀀스 끝**(큰 sort_order / 큰 id)이다.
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

    # 시퀀스 끝(큰 sort_order / 큰 id)을 남긴 뒤 정방향으로 되돌린다 — 절단이
    # 방금 올린/맨 뒤 사진을 버리지 않게(AS-FRESH-01). explicit ids 경로는 이 함수를 안 탄다.
    picked.sort(key=attachment_sort_key, reverse=True)
    return sorted(picked[: max(0, limit)], key=attachment_sort_key)
