"""자재표 계산 규칙을 누가 언제 고쳤는지 DB 에서 읽고 남긴다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.services.datetime_kst import format_datetime_kst
from models import SecurityLog, User

#: 규칙을 저장할 때 보안 기록에 남기는 이름. 마지막으로 고친 사람을 찾을 때도 이 이름으로 읽는다.
_AUDIT_ACTION = "DRAWING_WIZARD_BOM_RULES_UPDATE"
_AUDIT_TARGET = "system_setting"
_NO_CHANGE = {"changed_at": None, "changed_by": None}


def _last_change(session: Session) -> dict:
    """마지막으로 저장한 때와 사람 → ``{changed_at: 'YYYY-MM-DD HH:MM'(한국 시간) | None, changed_by: 이름 | None}``.

    보안 기록은 줄이 많아 ``(target_type, target_id, timestamp)`` 색인을 타도록 대상 조건을 함께 건다.
    사람이 지워졌거나 프로그램이 저장했으면 이름은 None 이다.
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


def add_change(session: Session, user_id: Optional[int], message: str, detail: dict[str, Any]) -> None:
    """규칙을 고쳤다는 보안 기록 한 줄을 더한다. 커밋은 부르는 쪽이 한다."""
    session.add(SecurityLog(
        user_id=user_id, message=message, action=_AUDIT_ACTION, target_type=_AUDIT_TARGET, detail=detail,
    ))
