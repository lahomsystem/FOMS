"""좌표가 없는 주문을 좌표 찾기 대기열에 넣을지 정한다."""

from __future__ import annotations

import datetime
import logging
from typing import Any, Iterable

from foms.areas.site_map.service.order_fields import order_coords
from foms.core.address import geocode_order_address
from foms.core.jobs import enqueue_geocode_order_address
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.geocode_helpers import extract_address_from_order
from foms.services.geocode_retry import FAILED_RETRY_INTERVAL, should_retry_geocode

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


#: 좌표를 찾지 못한(``failed``) 주문을 다시 맡기기까지 기다리는 시간.
#: 값은 :mod:`foms.services.geocode_retry` 에서 정한다.
FAILED_GEOCODE_REQUEUE_INTERVAL = FAILED_RETRY_INTERVAL


def _should_requeue_geocode(order: Any, *, now: datetime.datetime) -> bool:
    """좌표 없는 주문의 좌표 찾기를 지금 다시 맡겨야 하는지 정한다.

    Args:
        order: 좌표가 없고 주소는 있는 Order.
        now: 기다린 시간을 잴 기준 시각(시간대 표시가 없는 UTC. ``geocoded_at`` 과 같은 꼴).

    Returns:
        :func:`foms.services.geocode_retry.should_retry_geocode` 의 답 그대로.
        조금 전에 맡긴 주문(``pending``)과 지도에서 찾지 못하는 주소(``address_error``)는 False,
        찾지 못한 주문(``failed``)은 24시간이 지났을 때만 True.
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


def _geocode_now(order, log) -> bool:
    """대기열이 안 받을 때 그 자리에서 좌표를 찾는다. 실패하면 기록만 남기고 지도는 그대로 보여 준다."""
    try:
        geocode_order_address(order.id)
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
