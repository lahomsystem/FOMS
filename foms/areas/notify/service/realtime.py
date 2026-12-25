"""열려 있는 화면에 알림이 왔다고 바로 알린다."""

from __future__ import annotations

import logging
from typing import Any

from flask import current_app
from sqlalchemy.exc import InvalidRequestError, SQLAlchemyError

from foms.areas.notify.queries.choices import users_who_turned_off
from foms.areas.notify.schemas.choices import item_key_for_type
from foms.core.db import db_session
from foms.services.notifications.realtime_notifications import (
    PRODUCTION_FLOOR_ROOM,
    USER_ROOM_PREFIX,
)

logger = logging.getLogger("foms.services.notifications.realtime_notifications")
PRODUCTION_DRAWING_EVENT = "production_drawing_changed"


def user_room(user_id: Any) -> str:
    """개인 알림 방 이름."""
    return f"{USER_ROOM_PREFIX}{int(user_id)}"


def emit_erp_notification_to_users(user_ids: Any, payload: Any = None) -> int:
    """받는 사람마다 개인 방으로 알림 신호를 보내고 보낸 사람 수를 돌려준다."""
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


def emit_production_drawing_changed(order_id: Any) -> bool:
    """생산 · 시공 단계 주문의 확정 도면이 바뀌었다고 생산 화면을 보는 사람에게 알린다(주문 번호만 — 고객 정보 없음).

    열려 있는 태블릿 판이 이 신호를 받으면 바로 한 번 받아 와서 카드를 새 도면으로 바꾼다. 보내기에 실패해도(소켓 미초기화 ·
    Redis 끊김) 도면 전달은 이미 끝났으므로 절대 예외를 올리지 않는다 — 못 받은 태블릿은 30초 받아 오기가 맞춘다.

    Returns:
        보냈으면 True, 못 보냈으면 False.
    """
    try:
        payload = {"order_id": int(order_id)}
        socketio = current_app.config.get("_SOCKETIO_INSTANCE")
        if socketio is None:
            logger.info("[realtime] production_drawing_changed 미전송(소켓 없음) — 30초 받아 오기가 맞춘다 (order=%s)", order_id)
            return False
        socketio.emit(PRODUCTION_DRAWING_EVENT, payload, room=PRODUCTION_FLOOR_ROOM)
        return True
    except Exception:  # noqa: BLE001 — 보내기 실패가 도면 전달을 깨면 안 된다
        logger.warning("[realtime] production_drawing_changed 전송 실패 (order=%s)", order_id, exc_info=True)
        return False


def _drop_turned_off(user_ids: Any, notification_type: Any) -> list:
    """받는 사람에서 이 알림 줄을 꺼 둔 사람을 뺀다(choice_catalog).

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
