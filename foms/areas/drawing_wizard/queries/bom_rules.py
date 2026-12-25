"""자재 셈 규칙에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session

from foms.services.datetime_kst import format_datetime_kst
from models import SecurityLog, User

#: 저장 감사 행의 action·target_type(:func:`update_bom_rules` 가 남기고 :func:`_last_change` 가 읽는다).
_AUDIT_ACTION = "DRAWING_WIZARD_BOM_RULES_UPDATE"
_AUDIT_TARGET = "system_setting"
_NO_CHANGE = {"changed_at": None, "changed_by": None}


def _last_change(session: Session) -> dict:
    """마지막 저장 감사 행 → ``{changed_at: 'YYYY-MM-DD HH:MM'(KST) | None, changed_by: 이름 | None}``.

    ``(target_type, target_id, timestamp)`` 인덱스를 타도록 target 조건을 함께 건다(감사 원장은 크다).
    사람이 지워졌거나 시스템이 저장했으면 이름은 None.
    """
    row = (
        session.query(SecurityLog.timestamp, User.name)
        .outerjoin(User, User.id == SecurityLog.user_id)
        .filter(
            SecurityLog.target_type == _AUDIT_TARGET,
            SecurityLog.target_id.is_(None),
            SecurityLog.action == _AUDIT_ACTION,
        )
        .order_by(SecurityLog.timestamp.desc(), SecurityLog.id.desc())
        .first()
    )
    if row is None:
        return dict(_NO_CHANGE)
    return {"changed_at": format_datetime_kst(row[0], "%Y-%m-%d %H:%M"), "changed_by": row[1] or None}
