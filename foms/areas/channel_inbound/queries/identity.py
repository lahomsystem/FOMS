"""채널톡 매니저 번호로 직원을 찾는다."""

from __future__ import annotations

import logging

from foms.core.db import db_session
from models import ChannelManagerLink, User

__all__ = [
    "get_user_by_manager_id",
]
logger = logging.getLogger("foms.services.channel_identity")


def get_user_by_manager_id(manager_id: str) -> User | None:
    """채널톡 매니저 번호에 이어 둔 직원을 준다. 이어 두지 않았거나, 끊었거나, 그만둔 직원이거나, 읽지 못했으면 None 이다."""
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
