"""상담 차례에 한 일을 감사 원장에 남긴다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.exc import SQLAlchemyError

from models import SecurityLog

__all__ = ["save_turn_audit"]


def save_turn_audit(session: Any, action: str, turn_id: int, user_id: Optional[int], detail: dict[str, Any]) -> bool:
    """감사 원장 한 줄을 남기고 커밋한다. 못 남기면 되돌리고 ``False`` — 하던 일은 그대로 두고 부르는 쪽이 기록만 남긴다.

    Args:
        session: DB 세션.
        action: 한 일의 코드.
        turn_id: 초안 차례 id.
        user_id: FOMS 직원 번호(짝이 없는 채널톡 상담원이면 ``None``).
        detail: 결과 코드(``code``)와 숫자. 상담 글이나 손님 정보는 넣지 않는다.
    """
    try:
        session.add(SecurityLog(user_id=user_id, action=action, target_type="cs_agent_turn", target_id=int(turn_id),
                                message=f"{action} turn={int(turn_id)} code={detail['code']}", detail=detail))
        session.commit()
    except SQLAlchemyError:
        session.rollback()
        return False
    return True
