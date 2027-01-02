"""주문 문서의 값을 목록용 칸에 맞춘다."""

from foms.areas.order_rules.service.display_fields import erp_deposit_amount_from_structured
from foms.areas.order_rules.service.display_names import (
    normalize_date_to_yyyymmdd,
    clean_dict_like_name,
    manager_display_name,
)
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.state_axes import derive_as_axis_status
from foms.services.datetime_kst import to_utc_naive
from foms.services.phone_search import normalize_phone_digits


def is_placeholder_phone(phone: str) -> bool:
    """진짜 연락처가 아니라 자리만 채운 전화인지 본다.

    줄표가 있기도 하고 자릿수가 다르기도 해서 숫자만 남긴 뒤에 본다. 못 걸러 내면 칸을 맞출 때 진짜 번호를
    덮는다.

    :param phone: 주문 문서에 있는 전화.
    :return: 모두 0 이거나 숫자가 모자라면 True.

    >>> is_placeholder_phone('000000000')
    True
    >>> is_placeholder_phone('01000000001')
    False
    """
    digits = normalize_phone_digits(phone or '') or ''
    if not digits:
        return True
    if set(digits) == {'0'}:
        return True
    # 시내번호(02-xxx-xxxx)까지 살리려면 9자리가 하한이다.
    return len(digits) < 9


def sync_identity_phone_column(order, structured_data: dict) -> None:
    """``phone`` 칸을 주문 문서의 고객 전화에 맞춘다.

    문서의 전화가 비었거나 자리만 채운 값이면 있던 값을 덮지 않는다. 저장할 때도, 옛 주문을 한꺼번에 맞출 때도 이
    함수를 쓴다.

    :param order: 주문.
    :param structured_data: 주문 문서.
    """
    parties = structured_data.get('parties') if isinstance(structured_data, dict) else None
    customer = (parties or {}).get('customer') if isinstance(parties, dict) else None
    if not isinstance(customer, dict):
        return
    cust_phone = str(customer.get('phone') or '').strip()
    if cust_phone and not is_placeholder_phone(cust_phone):
        order.phone = cust_phone


def _parse_stage_updated_at(value):
    return to_utc_naive(value)


def sync_as_axis_column(order, structured_data: dict) -> None:
    """AS 상태 칸(``orders.as_axis_status``)을 주문 문서에 맞춘다.

    ERP 주문이 아니어도 맞춘다. 탭은 이 칸을 보고 배지는 ``status`` 를 보므로, 빠뜨리면 AS 를 끝낸 주문이
    'AS완료' 배지를 단 채 미완료 목록에 남는다.

    값이 나오면 고치고, 안 나오면 있던 값을 지우지 않는다. ``as_lifecycle`` 이 없는 옛 AS 주문은 근거가
    ``status`` 뿐이라, ``status`` 가 COMPLETED 로 덮이면 AS 를 했다는 기록까지 사라진다.

    :param order: 주문. ``as_axis_status`` 를 바로 고친다.
    :param structured_data: 커밋하기 전의 최신 문서.
    """

    derived_as_axis = derive_as_axis_status(order, structured_data)
    if derived_as_axis is not None:
        order.as_axis_status = derived_as_axis


def sync_as_axis_after_status_write(order) -> None:
    """``order.status`` 를 바로 쓴 뒤 AS 상태 칸을 맞춘다.

    AS 로 바꿀 때는 본 단계를 건드리지 않아 주문 문서가 그대로다. 문서가 바뀔 때만 칸을 맞추면 이 칸이 비어
    AS 탭에서 빠진다.

    :param order: 상태를 막 바꾼 주문.
    """
    document = getattr(order, 'structured_data', None)
    sync_as_axis_column(order, document if isinstance(document, dict) else {})


def sync_erp_flat_columns(order, structured_data: dict) -> None:
    """커밋하기 전에 주문의 여러 칸을 주문 문서에 맞춘다."""
    # AS 상태는 ERP 주문이 아니어도 맞추므로 먼저 한다.
    sync_as_axis_column(order, structured_data)

    if not is_erp_order_record(order):
        return

    parties = (structured_data.get('parties') or {})
    manager_name = clean_dict_like_name(manager_display_name(parties))
    order.manager_name = manager_name or ''

    schedule = (structured_data.get('schedule') or {})
    meas_raw = (schedule.get('measurement') or {}).get('date')
    cons_raw = (schedule.get('construction') or {}).get('date')

    order.erp_measurement_date = normalize_date_to_yyyymmdd(meas_raw)
    order.erp_construction_date = normalize_date_to_yyyymmdd(cons_raw)
    order.measurement_date = order.erp_measurement_date or ""
    order.scheduled_date = order.erp_construction_date or ""

    workflow = (structured_data.get('workflow') or {})
    stage = workflow.get('stage')
    order.erp_stage_code = stage if isinstance(stage, str) else None

    flags = (structured_data.get('flags') or {})
    order.erp_urgent = str(flags.get('urgent')).lower() == 'true' or flags.get('urgent') is True

    stage_updated_at = workflow.get('stage_updated_at')
    parsed_date = _parse_stage_updated_at(stage_updated_at)
    order.erp_drawing_updated_at = parsed_date
    order.erp_stage_updated_at = parsed_date

    assignments = (structured_data.get('assignments') or {})
    owner_team = assignments.get('owner_team')
    order.erp_owner_team_code = owner_team if isinstance(owner_team, str) else None

    customer = (parties.get('customer') or {}) if isinstance(parties.get('customer'), dict) else {}
    phone_raw = customer.get('phone') or getattr(order, 'phone', None)
    order.erp_phone_digits = normalize_phone_digits(phone_raw)

    pa = erp_deposit_amount_from_structured(structured_data)
    if pa is not None:
        order.payment_amount = pa
