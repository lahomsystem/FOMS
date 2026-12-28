"""바뀐 칸을 사람이 읽는 글로 쓴다."""

import logging
import json
from typing import Any

from foms.areas.order_rules.service.status_constants import STATUS
from foms.services.audit_message_display import FIELD_LABELS

logger = logging.getLogger(__name__)

Shown = tuple[str, str]
NOTHING = '없음'


def _product_name(options: dict[str, Any]) -> str:
    """직접 적은 옵션을 대표하는 제품명."""
    return (options.get('details') or {}).get('product_name') or '옵션'


def _summary(options: dict[str, Any]) -> str:
    """온라인 옵션 글. 비었으면 제품명으로 대신한다."""
    return options.get('online_options_summary') or _product_name(options)


def _same_kind_words(kind: Any, old: dict[str, Any], new: dict[str, Any]) -> Shown | None:
    """옵션 종류가 그대로일 때의 앞뒤 글. 보이는 값이 같거나 모르는 종류면 None."""
    if kind == 'online':
        if old.get('online_options_summary') == new.get('online_options_summary'):
            return None
        return old.get('online_options_summary', '') or NOTHING, new.get('online_options_summary', '') or NOTHING
    if kind != 'direct':
        return None
    was, now = old.get('details', {}), new.get('details', {})
    if (was.get('product_name') or '') + (was.get('color') or '') == (now.get('product_name') or '') + (now.get('color') or ''):
        return None
    return was.get('product_name') or was.get('color') or '옵션', now.get('product_name') or now.get('color') or '옵션'


def _options_words(old_text: str, new_text: str) -> Shown | None:
    """옵션 글(JSON) 둘을 풀어 앞뒤 글로 만든다. 적을 것이 없으면 None."""
    old = json.loads(old_text) if old_text != NOTHING else None
    new = json.loads(new_text) if new_text != NOTHING else None
    if not old and not new:
        return None
    if not old or not new:
        return _summary(old) if old else NOTHING, _summary(new) if new else NOTHING
    old_kind, new_kind = old.get('option_type', ''), new.get('option_type', '')
    if old_kind == new_kind:
        return _same_kind_words(old_kind, old, new)
    return (
        _summary(old) if old_kind == 'online' else _product_name(old),
        _summary(new) if new_kind == 'online' else _product_name(new),
    )


def _field_words(field: str, old: Any, new: Any) -> Shown | None:
    """칸 하나의 앞뒤 글. 보이는 글이 같으면 None."""
    if field == 'options':
        try:
            return _options_words(old, new)
        except Exception:  # noqa: BLE001 — 옛 주문의 옵션은 JSON 이 아니거나 모양이 제각각이라, 못 풀면 적힌 글을 그대로 보인다
            logger.info("옵션 글을 풀지 못해 적힌 글을 그대로 보인다", exc_info=True)  # 옛 주문의 옵션은 JSON 이 아닌 글이 흔해 info 로만 적는다
            return None if old.strip() == new.strip() else (old, new)
    was, now = str(old).strip(), str(new).strip()
    if was == now:
        return None
    return (STATUS.get(was, was), STATUS.get(now, now)) if field == 'status' else (was, now)


def describe_order_changes(changes: dict[str, dict[str, Any]]) -> list[str]:
    """바뀐 칸을 사람이 읽는 글(`이름: 전 ⇒ 후`) 목록으로 만든다.

    Args:
        changes: 칸 이름 → {'old', 'new'} 딕셔너리.

    Returns:
        바뀐 내용 글 목록. 이름을 모르는 칸은 뺀다.
    """
    lines = []
    for field, values in changes.items():
        if field not in FIELD_LABELS:
            continue
        shown = _field_words(field, values.get('old', '') or NOTHING, values.get('new', '') or NOTHING)
        if shown:
            lines.append(f"{FIELD_LABELS[field]}: {shown[0]} ⇒ {shown[1]}")
    return lines
