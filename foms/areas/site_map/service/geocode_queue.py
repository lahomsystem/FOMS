"""좌표가 없는 주문을 좌표 찾기 대기열에 넣을지 정한다."""

from __future__ import annotations

import datetime
import logging
from typing import Any, Iterable

from foms.areas.site_map.service.order_fields import order_coords
from foms.core.db import db_session
from foms.core.jobs import enqueue_geocode_order_address
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.geocode_helpers import GEOCODE_OUTCOME_SKIPPED, apply_geocode_to_order, extract_address_from_order
from foms.services.geocode_retry import FAILED_RETRY_INTERVAL, should_retry_geocode
from models import Order

logger = logging.getLogger(__name__)


def _apply_mine_filter(orders, *, mine, current_user):
    """`mine`이 True이고 로그인 유저가 있으면 내 담당 주문만 남긴다.

    Args:
        orders: Order 리스트
        mine: 내 주문 필터 활성 여부
        current_user: 현재 로그인 유저(없으면 필터 미적용)
    Returns:
        필터링된 Order 리스트
    """
    if not (mine and current_user):
        return orders
    return [o for o in orders if is_order_related_to_user(o, current_user)]


#: ``geocode_status='failed'`` 주문을 다시 큐에 넣기까지 기다리는 최소 간격.
#:
#: 간격은 :mod:`foms.services.geocode_retry` 가 정한다.
FAILED_GEOCODE_REQUEUE_INTERVAL = FAILED_RETRY_INTERVAL


def _should_requeue_geocode(order: Any, *, now: datetime.datetime) -> bool:
    """좌표 없는 주문을 지금 지오코딩 큐에 다시 넣어야 하는지 판정한다.

    Args:
        order: 좌표가 없고 주소는 있는 Order.
        now: 백오프 판정 기준 시각(naive UTC — ``geocoded_at`` 저장 규약과 같은 축).

    Returns:
        :func:`foms.services.geocode_retry.should_retry_geocode` 판정 그대로.
        ``pending``(최근 예약)·``address_error``(주소가 조회되지 않는 건)는 False,
        ``failed`` 는 24시간 백오프를 지났을 때만 True.
    """
    return should_retry_geocode(order, now=now)


def _wants_geocode(order: Any, now: datetime.datetime) -> bool:
    """좌표는 없고 주소는 있어, 지금 좌표 찾기를 맡길 주문인지."""
    if order_coords(order):
        return False
    address = (extract_address_from_order(order) or '').strip()
    return bool(address) and address != '-' and _should_requeue_geocode(order, now=now)


def _enqueue_missing_measurement_geocodes(db, orders: Iterable[Any]) -> None:
    """좌표 없는 주문을 '찾는 중'으로 적고 대기열에 넣는다.

    맡긴 때도 함께 적는다. 적지 않으면 지도를 열 때마다 같은 주문이 다시 들어간다.
    """
    now = now_utc_naive()
    to_geocode = []
    for order in orders:
        if _wants_geocode(order, now):
            order.geocode_status = 'pending'
            order.geocoded_at = now
            to_geocode.append(order)
    for order in to_geocode:
        enqueue_geocode_order_address(order.id)
    if to_geocode:
        db.commit()


def _find_and_save(order_id: int) -> None:
    """주문 하나의 좌표를 찾아 바로 저장한다. 대기열 일꾼의 작업처럼 세션을 스스로 닫는다."""
    db = db_session()
    try:
        order = db.query(Order).filter(Order.id == int(order_id)).first()
        if order and apply_geocode_to_order(order) != GEOCODE_OUTCOME_SKIPPED:
            db.commit()
    except Exception as e:
        logger.error(f"[RQ] geocode_order_address error: {e}", exc_info=True)
        raise
    finally:
        db.close()
        db_session.remove()


def _geocode_now(order, log) -> bool:
    """대기열이 안 받을 때 그 자리에서 좌표를 찾는다. 실패하면 기록만 남기고 지도는 그대로 보여 준다."""
    try:
        _find_and_save(order.id)
    except Exception as e:  # noqa: BLE001 — 한 집의 좌표를 못 찾아도 나머지 지도는 보여야 한다
        log.warning(
            "map geocode fallback failed for order_id=%s: %s",
            order.id,
            e,
            exc_info=True,
        )
        return False
    return True


def _resolve_pending_geocodes(db, payload, reload_payload, *, log):
    """좌표를 찾을 주문을 대기열에 넣는다. 대기열이 안 받으면 바로 찾고 지도 자료를 다시 읽는다.

    Args:
        payload: `_build_map_payload` 의 답
        reload_payload: 지도 자료를 처음부터 다시 만드는 함수. 바로 찾은 좌표가 있을 때만 부른다
        log: 실패를 적을 기록기
    """
    queued = False
    found_now = False
    for order in payload['to_geocode']:
        if enqueue_geocode_order_address(order.id):
            order.geocode_status = 'pending'
            order.geocoded_at = now_utc_naive()
            queued = True
        elif _geocode_now(order, log):
            found_now = True
    if queued:
        db.commit()
    if not found_now:
        return payload
    db.expire_all()
    return reload_payload()


def _queue_geocodes(db: Any, payload: dict) -> dict:
    """좌표 없는 집을 지오코딩 큐에 넣는다(큐가 안 되면 넘어간다 — 다음 새로 고침 때 다시 넣는다)."""
    queued = False
    for order in payload.get("to_geocode") or []:
        if enqueue_geocode_order_address(order.id):
            order.geocode_status = "pending"
            order.geocoded_at = now_utc_naive()
            queued = True
    if queued:
        db.commit()
    return payload
