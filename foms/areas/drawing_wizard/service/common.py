"""도면 마법사의 규칙."""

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
    """order.structured_data를 dict로 정규화(deepcopy)한다. 문자열이면 json.loads, 실패 시 {}."""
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
    """첫 조회를 행 잠금으로(2a-1② 패턴) — 활성 ERP 주문 판정은 잠근 최신 행 위에서. 없으면 None."""
    order = lock_order_row(db, order_id)
    if order is None:
        return None
    return _load_order(db, order_id)


def _write_structured(db, order_id: int, actor_user_id: int, policy_id: str, payload: dict,
                      sd: dict) -> None:
    """잠근 주문에 ``sd`` 를 재대입·``flag_modified`` 하고 엔진이 버전을 1 올린다(커밋은 호출자)."""
    def _write(locked):
        locked.structured_data = sd
        flag_modified(locked, 'structured_data')

    execute_single_order_write(
        db, order_id=int(order_id), actor_user_id=actor_user_id,
        policy_id=policy_id, payload=payload, write=_write,
    )


def _can_save_wizard(current_user, order) -> bool:
    """ADMIN 또는 도면 작업실 참여자만 저장할 수 있다."""
    return bool(
        current_user
        and (current_user.role == 'ADMIN' or is_drawing_workbench_participant(current_user, order))
    )


def _invalidate_after_auto_assign(assigned: dict | None) -> None:
    """자동 지정이 커밋됐으면 수동 지정 API 와 같이 도면·주문 목록 캐시를 비운다(best-effort)."""
    if not assigned:
        return
    try:
        invalidate_dashboard_families(DASHBOARD_FAMILY_DRAWING, DASHBOARD_FAMILY_ORDERS)
    except Exception as err:  # fail-open: 캐시는 TTL 로 결국 맞춰진다
        logger.warning("wizard auto-assign cache invalidate failed: %s", err, exc_info=True)
