"""변경 원장(order_field_changes)을 읽어 보안 로그를 좁히고, 거르는 칸의 후보를 뽑는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Query

from foms.areas.records.queries.logs import RECENT_ROWS, Db
from foms.services.audit_message_display import path_label
from models import OrderFieldChange, SecurityLog

__all__ = ["filter_by_change", "recent_change_fields"]

# 조건이 넓을 때 IN 목록이 끝없이 길어지지 않게 자르는 수. 새 것부터 채운다.
_CHANGE_SET_MATCH_LIMIT = 2000


def filter_by_change(db: Db, query: Query, filters: dict[str, Any]) -> Query:
    """어느 필드가 바뀌었는지, 어떤 값에서 또는 어떤 값으로 바뀌었는지로 보안 로그를 좁힌다.

    보안 로그에는 바뀐 필드가 따로 없다. 변경 원장에서 조건에 맞는 저장 묶음(``change_set``)을 찾아
    보안 로그에 적힌 묶음 번호와 맞춘다. 두 조건이 모두 비었으면 그대로 둔다.
    """
    field = (filters.get("changed_field") or "").strip()
    value = (filters.get("changed_value") or "").strip()
    if not field and not value:
        return query

    ledger = db.query(OrderFieldChange.change_set_id)
    if field:
        ledger = ledger.filter(OrderFieldChange.path_template == field)
    if value:
        pattern = f"%{value}%"
        ledger = ledger.filter(or_(
            OrderFieldChange.before_value.ilike(pattern),
            OrderFieldChange.after_value.ilike(pattern),
        ))
    change_sets = {
        row[0] for row in
        ledger.order_by(OrderFieldChange.id.desc()).limit(_CHANGE_SET_MATCH_LIMIT).all()
    }
    if not change_sets:
        # 맞는 변경이 없으면 한 줄도 보이지 않아야 한다. 조건을 무시하면 엉뚱한 목록이 나온다.
        return query.filter(SecurityLog.id < 0)
    # SQLite 와 PostgreSQL 에서 모두 되는 꼴이다. ``astext`` 는 PostgreSQL 에서만 된다.
    return query.filter(SecurityLog.detail["change_set"].as_string().in_(change_sets))


def recent_change_fields(db: Db) -> list[dict[str, str]]:
    """변경 필드 칸에 후보로 띄울 최근 경로와 그 이름. 이름 차례다.

    이름을 붙여 두지 않은 경로는 경로 그대로 보인다.
    """
    rows = (
        db.query(OrderFieldChange.path_template)
        .order_by(OrderFieldChange.id.desc())
        .limit(RECENT_ROWS)
        .all()
    )
    options = [
        {"value": value, "label": path_label(value)}
        for value in sorted({row[0] for row in rows if row[0]})
    ]
    return sorted(options, key=lambda option: option["label"])
