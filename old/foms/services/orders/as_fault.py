"""AS 건 '시공 잘못' 표시 — 시공자 잘못으로 난 AS 면 본 시공자가 나가도 시공비가 없다(설계서 2026-12-15-as-main-installer-and-as-pay §2.6).

AS 건(``as_lifecycle.cycles[]``)마다 ``installer_fault`` = ``{"value": bool, "by": 사용자 id, "at": ISO 시각}``.
AS 탭(접수 창 · 회차 머리)과 시공비 정산 화면이 같은 값을 고친다. 정산은 :func:`is_fault` 로 읽는다.
"""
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
