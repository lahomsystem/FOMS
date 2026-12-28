"""고치기 전과 뒤를 견줘 바뀐 칸을 고른다."""

from typing import Any

from foms.areas.order_rules.service.diff_values import normalize_for_ledger
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from models import Order

#: 폼이 고치는 주문 칸 → 바뀐 칸 기록에 적는 이름.
#:
#: 고객명 · 전화 · 담당자 · 제품 · 주소 · 실측일과 시간 · 시공일은 일부러 뺐다. 주문 문서(structured_data)의
#: 바뀐 칸으로 이미 적히므로, 여기서 또 적으면 같은 일이 두 이름으로 남아 감사 화면에서 찾을 때 반만 나온다.
#:
#: ``status`` 는 문서의 단계(``workflow.stage``)와 뜻이 달라 제 이름으로 적는다. AS 로 바꿔도 단계는
#: 그대로 남으므로, 한 이름으로 합치면 틀린 기록이 된다.
_LEDGER_FLAT_PATHS: dict[str, str] = {
    'received_date': 'received_date',
    'received_time': 'received_time',
    'status': 'status',
    'options': 'options',
    # 주문의 비고 칸과 문서의 ``notes`` 는 서로 다른 값이라 이름을 달리 적는다.
    'notes': 'order_notes',
    'completion_date': 'completion_date',
    'as_received_date': 'as_received_date',
    'as_completed_date': 'as_completed_date',
    'shipping_scheduled_date': 'shipping_scheduled_date',
    'payment_amount': 'payment_amount',
    'is_cabinet': 'is_cabinet',
    # 아래 세 칸은 주문 화면에서 저장할 때와 같은 이름으로 적는다. 바꿀 권한이 없는 사람이 저장하면
    # 값이 그대로여서 기록도 생기지 않는다.
    'is_regional': 'is_regional',
    'construction_type': 'construction_type',
    'is_self_measurement': 'is_self_measurement',
}

#: 켜고 끄는 칸. 빈 값과 꺼짐을 같게 보아야 바뀌지 않은 것이 기록되지 않는다.
_LEDGER_BOOL_KEYS: frozenset[str] = frozenset({
    'is_cabinet', 'is_regional', 'is_self_measurement',
})

#: 금액 칸. 빈 칸이 0 으로 채워진 것은 바뀐 것으로 보지 않는다.
_LEDGER_NUMERIC_PATHS: frozenset[str] = frozenset({'payment_amount'})

#: 지방 주문의 확인 항목 여섯 칸. 이 차례로 저장한다.
REGIONAL_CHECKLIST_FIELDS: tuple[str, ...] = (
    'measurement_completed',
    'regional_sales_order_upload',
    'regional_blueprint_sent',
    'regional_order_upload',
    'regional_cargo_sent',
    'regional_construction_info_sent',
)


def _compare_value(value: Any) -> Any:
    """바뀌었는지 견줄 값. 빈 글자는 ``None`` 으로 본다.

    기록에는 긴 글을 120자에서 잘라 적지만, 견줄 때는 자르지 않는다. 자른 글로 견주면 뒤쪽만 바뀐 것을 놓친다.
    """
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return normalize_for_ledger(value, '')
    return str(value).strip() or None


def _is_ledger_unset(value: Any, *, numeric: bool) -> bool:
    """값을 정하지 않은 것과 같은지.

    체크하지 않은 칸(``False``)과 빈 금액 칸(``0``)이 기본값으로 채워지는 것까지 적으면 저장할 때마다
    쓸데없는 기록이 쌓인다.

    Args:
        value: 기록에 적을 꼴로 바꾼 값.
        numeric: 금액 칸이면 True. 이때만 ``"0"`` 도 정하지 않은 것으로 본다.
    """
    if value is None or value is False:
        return True
    return bool(numeric and value == "0")


def flat_change(path: str, before: Any, after: Any) -> dict[str, Any] | None:
    """칸 하나의 바뀐 기록을 만든다. 값은 문서의 바뀐 칸과 같은 꼴로 바꿔 적는다.

    Args:
        path: 기록에 적을 이름.
        before: 저장하기 전 값.
        after: 저장한 뒤 값.

    Returns:
        ``{'path', 'before', 'after', 'op'}``. 바뀌지 않았으면 None.
    """
    old_value = normalize_for_ledger(before, path)
    new_value = normalize_for_ledger(after, path)
    numeric = path in _LEDGER_NUMERIC_PATHS
    if (_is_ledger_unset(old_value, numeric=numeric)
            and _is_ledger_unset(new_value, numeric=numeric)):
        return None
    if _compare_value(before) == _compare_value(after):
        return None
    if old_value is None:
        op = 'add'
    elif new_value is None:
        op = 'clear'
    else:
        op = 'set'
    return {'path': path, 'before': old_value, 'after': new_value, 'op': op}


def flat_ledger_changes(changes: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """폼에서 모은 바뀐 칸 가운데 문서의 기록에 없는 것만 기록으로 만든다.

    Args:
        changes: ``{칸 이름: {'old', 'new'}}``.

    Returns:
        기록 목록. 차례는 `_LEDGER_FLAT_PATHS` 와 같다.
    """
    rows: list[dict[str, Any]] = []
    for field, path in _LEDGER_FLAT_PATHS.items():
        values = changes.get(field)
        if not values:
            continue
        before, after = values.get('old'), values.get('new')
        if field in _LEDGER_BOOL_KEYS:
            before, after = bool(before), bool(after)
        row = flat_change(path, before, after)
        if row:
            rows.append(row)
    return rows


def checklist_ledger_changes(order: Order, before: dict[str, bool]) -> list[dict[str, Any]]:
    """지방 주문의 확인 항목 여섯 칸에서 바뀐 것을 기록으로 만든다.

    Args:
        order: 확인 항목을 이미 고친 주문.
        before: 고치기 바로 전 값.

    Returns:
        기록 목록.
    """
    rows: list[dict[str, Any]] = []
    for field in REGIONAL_CHECKLIST_FIELDS:
        row = flat_change(field, before.get(field, False), bool(getattr(order, field, False)))
        if row:
            rows.append(row)
    return rows


def erp_sd_customer(order) -> dict:
    """ERP 주문의 문서에 적힌 고객 정보(``parties.customer``).

    ERP 주문이 아니거나 문서의 모양이 다르면 빈 dict 다. 그때는 부른 쪽이 주문 칸의 값을 쓴다.
    """
    if not is_erp_order_record(order):
        return {}
    sd = getattr(order, 'structured_data', None)
    if not isinstance(sd, dict):
        return {}
    parties = sd.get('parties')
    if not isinstance(parties, dict):
        return {}
    customer = parties.get('customer')
    return customer if isinstance(customer, dict) else {}
