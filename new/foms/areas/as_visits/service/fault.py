"""불량 표시를 읽고 쓴다."""

from __future__ import annotations

from typing import Any, Optional

FAULT_KEY = 'installer_fault'


def is_fault(cycle: Any) -> bool:
    """이 AS 건이 '시공 잘못'으로 표시됐나."""
    raw = cycle.get(FAULT_KEY) if isinstance(cycle, dict) else None
    return bool(raw.get('value')) if isinstance(raw, dict) else False


def set_fault(cycle: dict[str, Any], value: bool, *, by: Optional[int], at: str) -> bool:
    """표시를 적는다. 값이 바뀌었으면 True."""
    changed = is_fault(cycle) != bool(value)
    cycle[FAULT_KEY] = {'value': bool(value), 'by': by, 'at': at}
    return changed


__all__ = ['FAULT_KEY', 'is_fault', 'set_fault']
