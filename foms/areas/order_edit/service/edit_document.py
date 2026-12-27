"""폼으로 고친 값을 주문 문서(structured_data)에도 맞춰 적는다."""

import copy
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.diff import diff_structured
from foms.areas.order_rules.service.display_utils import ensure_dict
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.sync_columns import sync_as_axis_column, sync_erp_flat_columns
from foms.services.order_geocode import apply_erp_order_site_address_to_sd
from models import Order


def _write_schedule(order: Order, sd: dict[str, Any], measurement_date: str, measurement_time: str, scheduled_date: str) -> None:
    """실측일 · 실측 시간과 시공일을 적는다. AS 주문이면 시공일은 그대로 둔다."""
    schedule = sd.setdefault('schedule', {})
    measurement = schedule.setdefault('measurement', {})
    measurement['date'] = measurement_date or ''
    measurement['time'] = measurement_time or ''
    if getattr(order, 'status', None) not in ('AS_RECEIVED', 'AS_COMPLETED'):
        schedule.setdefault('construction', {})['date'] = scheduled_date or ''


def _dict_at(parent: dict[str, Any], key: str) -> dict[str, Any]:
    """그 자리의 dict. 없거나 dict 가 아니면 빈 것으로 바꿔 놓는다."""
    if not isinstance(parent.get(key), dict):
        parent[key] = {}
    return parent[key]


def _write_customer(sd: dict[str, Any], customer_name: str, phone: str) -> None:
    """고객명과 전화를 적는다. 빈 칸으로 들어온 값은 있던 값을 지우지 않는다."""
    customer = _dict_at(_dict_at(sd, 'parties'), 'customer')
    if customer_name:
        customer['name'] = customer_name
    if phone:
        customer['phone'] = phone


def apply_edit_to_structured_data(
    order: Order, measurement_date: str, measurement_time: str, scheduled_date: str, customer_name: str, phone: str,
) -> tuple[bool, list[dict[str, Any]]]:
    """ERP 주문이면 폼 값을 문서에 맞추고, 아니면 AS 칸만 맞춘다.

    바뀐 것은 주문 화면에서 저장할 때와 같은 자리 이름(schedule.measurement.date 등)으로 돌려준다.
    그래야 감사 화면이 두 길로 저장한 것을 함께 찾는다.

    Args:
        order: 주문 ORM 인스턴스.
        measurement_date: 실측일.
        measurement_time: 실측 시간.
        scheduled_date: 시공 예정일.
        customer_name: 고객명.
        phone: 전화번호.

    Returns:
        (문서의 현장 주소가 바뀌었는지, 기록에 남길 문서의 바뀐 칸 목록) 묶음.
    """
    document = getattr(order, 'structured_data', None)
    # 문서가 비어 있어도({}) 일정과 주소는 적어야 하므로 None 인지만 본다.
    if not is_erp_order_record(order) or document is None:
        # AS 칸은 ERP 주문이 아니어도 맞춘다. 빠뜨리면 AS 로 바꾼 주문이 AS 화면에 안 나온다.
        sync_as_axis_column(order, document if isinstance(document, dict) else {})
        return False, []
    sd = ensure_dict(document)
    if not isinstance(sd, dict):
        return False, []
    before = copy.deepcopy(sd)
    _write_schedule(order, sd, measurement_date, measurement_time, scheduled_date)
    _write_customer(sd, customer_name, phone)
    site_changed = apply_erp_order_site_address_to_sd(sd, (getattr(order, 'address', None) or '').strip())
    order.structured_data = copy.deepcopy(sd)
    flag_modified(order, 'structured_data')
    sync_erp_flat_columns(order, sd)
    # 기록에는 개수 제한 없이 모두 남긴다.
    return site_changed, diff_structured(before, sd, max_changes=-1).changes
