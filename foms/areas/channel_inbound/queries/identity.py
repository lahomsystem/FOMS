"""채널톡 매니저 번호로 직원을 찾는다."""

from __future__ import annotations

import logging
from typing import Optional

from foms.core.db import db_session
from models import ChannelManagerLink, User

__all__ = [
    "get_user_by_manager_id",
]
logger = logging.getLogger("foms.services.channel_identity")


def get_user_by_manager_id(manager_id: str) -> Optional[User]:
    """
    ChannelTalk manager_id로 매핑된 **canonical active** FOMS User를 조회한다.

    매핑 부재(unmapped)·비활성 매핑(inactive mapping)·비활성 User(inactive user)·DB
    오류는 모두 ``None``(deny)을 반환한다. active mapping 만으로 통과시키지 않으며(비활성
    계정이 canonical User 로 resolve 되는 것을 막는다 — CHANNEL-AUTH-01), 실패는 삼키지
    않고 서버 로그에만 남긴다(호출자에게 raw exception 미노출).
    """
    if not manager_id:
        return None

    session = db_session()
    try:
        link = session.query(ChannelManagerLink).filter(
            ChannelManagerLink.channel_manager_id == manager_id,
            ChannelManagerLink.is_active == True,
        ).first()

        if link and link.user and link.user.is_active:
            return link.user
        return None
    except Exception as e:
        logger.error(f"[ChannelIdentity] Error fetching user for manager_id={manager_id}: {e}", exc_info=True)
        return None
    finally:
        session.close()
