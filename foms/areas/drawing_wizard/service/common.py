"""도면 마법사의 읽기 · 저장이 함께 쓰는 규칙."""

import copy
import json
import logging

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.drawing_wizard.queries.common import _load_order
from foms.services.common.dashboard_cache import (
    DASHBOARD_FAMILY_DRAWING,
    DASHBOARD_FAMILY_ORDERS,
    invalidate_dashboard_families,
)
from foms.services.erp_policy import is_drawing_workbench_participant
from foms.services.orders.revision import execute_single_order_write, lock_order_row

logger = logging.getLogger(__name__)


def _load_structured_data(order) -> dict:
    """주문 문서를 고쳐도 되는 사본으로 준다. 글자로 저장돼 있으면 풀어서 주고, 못 풀면 빈 문서다."""
    raw = order.structured_data
    if isinstance(raw, dict):
        return copy.deepcopy(raw)
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return {}
    return {}


def _lock_active_order(db, order_id):
    """주문을 먼저 잠근 뒤, 잠근 최신 줄을 보고 살아 있는 ERP 주문인지 가린다. 아니면 None."""
    order = lock_order_row(db, order_id)
    if order is None:
        return None
    return _load_order(db, order_id)


def _write_structured(db, order_id: int, actor_user_id: int, policy_id: str, payload: dict,
                      sd: dict) -> None:
    """잠근 주문의 문서를 ``sd`` 로 바꾸고 주문 버전을 1 올린다. 커밋은 부르는 쪽이 한다."""
    def _write(locked):
        locked.structured_data = sd
        flag_modified(locked, 'structured_data')

    execute_single_order_write(
        db, order_id=int(order_id), actor_user_id=actor_user_id,
        policy_id=policy_id, payload=payload, write=_write,
    )


def _can_save_wizard(current_user, order) -> bool:
    """관리자와 도면 작업실 참여자만 저장할 수 있다."""
    return bool(
        current_user
        and (current_user.role == 'ADMIN' or is_drawing_workbench_participant(current_user, order))
    )


def _invalidate_after_auto_assign(assigned: dict | None) -> None:
    """담당을 자동으로 정해 저장했으면, 손으로 정할 때처럼 도면·주문 목록의 캐시를 비운다."""
    if not assigned:
        return
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    except Exception as err:  # 저장은 이미 끝났고, 캐시는 시간이 지나면 저절로 맞는다
        logger.warning("wizard auto-assign cache invalidate failed: %s", err, exc_info=True)
