"""열린 엇갈림 — 항목에 대한 엇갈림이 열린 동안 그 항목은 '확인 필요'."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import and_, exists, func, or_, select
from sqlalchemy.orm import aliased
from sqlalchemy.sql.elements import ColumnElement

from foms.areas.knowledge.service.items.constants import STATUS_ACTIVE
from foms.areas.knowledge.service.items.store import in_force, is_current
from foms.persistence.brain.models import BrainLink, BrainObject
from foms.services.datetime_kst import get_today_kst

CONFLICT = "conflict"


def _about(conflict: Any, key_column: Any, today: datetime.date) -> ColumnElement[bool]:
    """엇갈림 줄이 그 키에 대한 것인가 — ``about`` 링크 또는 payload 칸 ``target``."""
    # 링크 표만 이 부분 질의의 것 — 엇갈림 줄 · 키 칸의 표는 바깥 질의에 묶는다(묶지 않으면 지식 표의 상관 부분 질의 안에서 키 칸이
    # 제 표를 새로 읽어 엇갈림 하나가 모든 줄을 '확인 필요'로 만들었다 — 점검 2차 w1-11).
    link = exists(select(BrainLink.id).where(BrainLink.kind == "about", BrainLink.from_key == conflict.item_key,
                                             BrainLink.to_key == key_column, is_current(BrainLink),
                                             in_force(BrainLink, today)).correlate_except(BrainLink))
    return or_(link, conflict.payload["target"].as_string() == key_column)


def open_conflict_clause(model: Any = BrainObject, today: Optional[datetime.date] = None) -> ColumnElement[bool]:
    """그 항목(``model`` — 항목 표 또는 별칭)에 열린 엇갈림이 있다(상관 부분 질의)."""
    day = today or get_today_kst()
    conflict = aliased(BrainObject)
    return exists(select(conflict.id).where(conflict.item_type == CONFLICT, is_current(conflict),
                                            conflict.status == STATUS_ACTIVE, in_force(conflict, day),
                                            _about(conflict, model.item_key, day)).correlate(model))


def open_conflict_counts(session: Any, keys: Iterable[str], today: Optional[datetime.date] = None) -> dict[str, int]:
    """키 → 열린 엇갈림 수(없으면 빠짐)."""
    wanted = sorted({k for k in keys if isinstance(k, str)})
    if not wanted:
        return {}
    day = today or get_today_kst()
    target = aliased(BrainObject)
    conflict = aliased(BrainObject)
    rows = session.execute(select(target.item_key, func.count(conflict.id))
                           .join(conflict, and_(conflict.item_type == CONFLICT, is_current(conflict),
                                                conflict.status == STATUS_ACTIVE, in_force(conflict, day),
                                                _about(conflict, target.item_key, day)))
                           .where(target.item_key.in_(wanted), is_current(target))
                           .group_by(target.item_key)).all()
    return {key: int(n) for key, n in rows if n}
