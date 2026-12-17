"""Socket.IO helpers for ERP realtime notifications (notifications context package).

연결 · 끊김 핸들러(:func:`register_realtime_socketio_handlers`)도 여기 둔다 — 연결 때 서버가 본인 개인 방
``user_<id>`` 에 넣고, ERP 알림(:func:`emit_erp_notification_to_users`)이 그 방으로 간다. 사내 채팅을 지우며
(CHAT-DEL-01, 2026-11-07) 채팅 핸들러에서 떼어 왔다. 시험: tests/security/test_realtime_socket_connect.py
"""

from __future__ import annotations

import logging
from typing import Any

from flask import current_app, session
from sqlalchemy.exc import InvalidRequestError, SQLAlchemyError

from db import db_session, get_db
from foms.services.auth.partner_scope import is_partner_user
from foms.services.notifications.choice_catalog import item_key_for_type, users_who_turned_off
from foms.services.notifications.muted_teams import is_notification_muted
from models import User

__all__ = ["emit_erp_notification_to_users", "register_realtime_socketio_handlers", "user_room"]

USER_ROOM_PREFIX = "user_"


def user_room(user_id: Any) -> str:
    """개인 알림 방 이름."""
    return f"{USER_ROOM_PREFIX}{int(user_id)}"

logger = logging.getLogger(__name__)


def emit_erp_notification_to_users(user_ids: Any, payload: Any = None) -> int:
    """Emit an ERP notification event to each valid user room."""
    if not user_ids:
        return 0

    socketio = current_app.config.get("_SOCKETIO_INSTANCE")
    if socketio is None:
        logger.warning(
            "[realtime] _SOCKETIO_INSTANCE is None. 실시간 알림 미전송. "
            "DB에는 저장되므로 새로고침/배지 폴링으로 확인 가능. "
            "원인: Socket.IO 미초기화 또는 REDIS_URL 미설정(다중 워커 시 필수)"
        )
        return 0

    data = dict(payload or {})
    data.setdefault("kind", "erp_notification")
    targets = _drop_turned_off(user_ids, data.get("notification_type"))

    sent = 0
    for user_id in targets:
        try:
            room = user_room(user_id)
        except (TypeError, ValueError):
            continue
        socketio.emit("erp_notification", data, room=room)
        sent += 1

    logger.info("[realtime] erp_notification emit 완료: %d명 (urgent=%s)", sent, data.get("urgent"))
    return sent


def _drop_turned_off(user_ids: Any, notification_type: Any) -> list:
    """받는 사람에서 이 알림 줄을 꺼 둔 사람을 뺀다(choice_catalog — 설계서 2026-12-18 §6-4).

    payload 의 ``notification_type`` 으로 거른다. 종류를 못 읽거나(닫기 신호 등) 어느 줄에도 없으면 거르지 않는다.
    조회가 실패해도 거르지 않고 보낸다(화면 창이 안 뜨는 쪽보다 낫다).
    """
    ids = list(user_ids)
    if item_key_for_type(notification_type) is None:
        return ids
    wanted = [uid for uid in ids if _int_or_none(uid) is not None]
    try:
        off = users_who_turned_off(db_session, wanted, notification_type)
    except InvalidRequestError:
        # 커밋 뒤 훅 안에서는 세션이 SQL 을 못 보낸다. 따로 연결을 열면 시험 DB(연결 하나를 같이 씀)의 열린 트랜잭션을
        # 되돌려 버려서 열지 않는다 — 이런 길은 받는 사람을 상태 줄에서 뽑아 이미 걸러져 있다(recipients.ensure_user_states).
        return ids
    except SQLAlchemyError:
        logger.warning("[realtime] 끈 알림 조회 실패 — 거르지 않고 보낸다", exc_info=True)
        return ids
    return [uid for uid in ids if _int_or_none(uid) not in off] if off else ids


def _int_or_none(value: Any) -> Any:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def register_realtime_socketio_handlers(socketio: Any) -> None:
    """실시간 알림 연결 핸들러(연결 · 끊김) 등록.

    Socket.IO 는 Flask ``before_request`` 문지기를 거치지 않으므로 여기서 따로 막는다 — 로그인 안 함 ·
    없거나 비활성 계정(INACTIVE-SESSION-01) · 협력사 계정(PARTNER-01)은 연결을 받지 않는다.
    """
    from flask_socketio import emit, join_room

    @socketio.on("connect")
    def handle_connect():
        user_id = session.get("user_id")
        if not user_id:
            return False
        user = get_db().query(User).filter(User.id == user_id).first()
        if user is None or not user.is_active or is_partner_user(user):
            return False
        if not is_notification_muted(user):  # 시공팀은 개인 알림 방에 넣지 않는다(muted_teams)
            join_room(user_room(user_id))
        emit("connected", {"user_id": user_id, "message": "연결되었습니다."})
        return None

    @socketio.on("disconnect")
    def handle_disconnect():
        return None
