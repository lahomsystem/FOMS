"""주문 문서의 값을 목록용 칸에 맞춰 적는다."""

import re
from typing import Any, Mapping, Optional

from foms.areas.order_rules.service.construction_type import normalize_regional_construction_type
from models import Order


def field_affects_totals(field: str) -> bool:
    """이 칸을 고치면 **합계 금액이 달라지는가**.

    ``totals`` 는 품목 가격(``items[].price``)과 결제(``payment.*``)로만 셈한다. 이 둘을 고치고 다시 셈하지
    않으면 옛 합계가 남아, 저장된 합계를 읽는 화면(휴대폰 요약 등)이 품목 금액을 넣었는데도
    **잔금 0원**으로 보인다.

    Args:
        field: 고치는 자리(예: ``items.0.price``, ``payment.deposit``).

    Returns:
        다시 셈해야 하면 True.
    """
    if field.startswith("payment."):
        return True
    parts = field.split(".")
    return len(parts) >= 3 and parts[0] == "items" and parts[2] == "price"


def find_denied_flag_paths(
    order: Order,
    payload: Mapping[str, Any],
    *,
    regional_locked: bool = True,
    factory2_locked: bool = True,
) -> list[str]:
    """무권한 요청이 실제로 바꾸려 한 플래그 칸만 골라낸다.

    폼은 저장할 때마다 세 값을 늘 함께 보낸다 — 값이 그대로인 요청까지 감사에 남기면
    무권한 사용자가 주문을 열어보기만 해도 ``ACCESS_DENIED`` 가 쌓인다.

    :param order: 대상 주문(현재 저장값 비교 기준).
    :param payload: 요청 JSON.
    :param regional_locked: 지방주문·시공 구분이 잠겼는지.
    :param factory2_locked: 2공장 칸이 잠겼는지.
    :return: 실제로 달라진 경로 목록(``is_regional``·``construction_type``·``flags.factory2``).
    """
    denied: list[str] = []
    incoming_regional = payload.get('is_regional')
    if regional_locked and incoming_regional is not None and bool(incoming_regional) != bool(getattr(order, 'is_regional', False)):
        denied.append('is_regional')
    incoming_ct = payload.get('construction_type')
    if regional_locked and incoming_ct is not None:
        normalized_ct = normalize_regional_construction_type(incoming_ct) or None
        if normalized_ct != (getattr(order, 'construction_type', None) or None):
            denied.append('construction_type')
    structured = payload.get('structured_data')
    incoming_flags = structured.get('flags') if isinstance(structured, dict) else None
    if factory2_locked and isinstance(incoming_flags, dict) and 'factory2' in incoming_flags:
        stored_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
        stored_flags = stored_sd.get('flags') if isinstance(stored_sd.get('flags'), dict) else {}
        if bool(incoming_flags.get('factory2')) != bool(stored_flags.get('factory2')):
            denied.append('flags.factory2')
    return denied


#: 비고 옆 드롭다운의 해피콜 상태. 비고(Order.notes)와 따로 둬서 실측·출고 화면에 안 섞이게 한다.
HAPPY_CALL_VALUES = frozenset({'부재', '콜백'})


def normalize_happy_call(flags: dict) -> None:
    """``flags.happy_call`` 을 허용값(부재·콜백)만 남긴다. 빈 값·낯선 값은 키째 뺀다."""
    value = flags.get('happy_call')
    value = value.strip() if isinstance(value, str) else ''
    if value in HAPPY_CALL_VALUES:
        flags['happy_call'] = value
    else:
        flags.pop('happy_call', None)


def restore_locked_factory2(old_sd: Mapping[str, Any], structured_data: dict) -> None:
    """저장하기 바로 전에 ``flags.factory2`` 를 저장돼 있던 값으로 되돌린다.

    ``flags`` 는 화면이 보낸 값이 통째로 들어가는 자리라, 바꿀 권한이 없는 사람의 값은
    여기서 되돌린다. 칸이 없었으면 없는 채로 둔다. ``False`` 로 채우면 변경 내역에 하지 않은 일이 남는다.

    :param old_sd: 주문을 잠그고 읽은 저장값.
    :param structured_data: 이번에 저장할 문서(그 자리에서 고친다).
    """
    stored_flags = old_sd.get('flags') if isinstance(old_sd.get('flags'), dict) else {}
    if 'factory2' in stored_flags:
        structured_data['flags']['factory2'] = stored_flags['factory2']
    else:
        structured_data['flags'].pop('factory2', None)


#: 상차일 입력 형식(``<input type="date">`` 값).
ISO_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

#: 통째 저장이 바꾸는 주문 줄의 칸 → 변경 내역에 적을 이름.
#:
#: 칸 이름을 점 없이 그대로 쓴다. 점을 넣으면 되돌리기가 문서에 없던 칸을 만든다.
#: ``notes`` 만 다른 이름을 쓴다. 문서 안의 ``notes`` 는 네 칸짜리 묶음이라, 이름이 같으면
#: 서로 다른 두 칸의 내역이 하나로 섞인다.
_FLAT_LEDGER_PATHS: dict[str, str] = {
    'is_regional': 'is_regional',
    'construction_type': 'construction_type',
    'is_self_measurement': 'is_self_measurement',
    'received_date': 'received_date',
    'received_time': 'received_time',
    'notes': 'order_notes',
    # 협력사 지방주문 상차일. 지방 대시보드의 상차 예정일과 같은 칸이고, 바뀐 기록의 자리 이름도 같다.
    'shipping_scheduled_date': 'shipping_scheduled_date',
}

#: 불리언으로 비교할 평면 컬럼. ``None`` 과 ``False`` 는 같은 뜻이라 op 는 항상 ``set`` 이다.
_FLAT_BOOL_COLUMNS: frozenset[str] = frozenset({'is_regional', 'is_self_measurement'})


def _flat_text_value(value: Any) -> Optional[str]:
    """바뀌었는지 견줄 때 쓰는 칸 값. 빈값은 ``None`` 으로 맞춘다.

    칸마다 빈값이 ``None`` 이기도 하고 ``''`` 이기도 하다. 둘을 같게 봐야 빈칸을 그대로 저장했을 때
    바뀐 것으로 기록되지 않는다.

    :param value: 칸에서 읽은 값 그대로.
    :return: 글자 또는 ``None``(빈값).
    """
    if value is None:
        return None
    text_value = value if isinstance(value, str) else str(value)
    return text_value or None


def flat_flag_changes(order: Order, old_values: Mapping[str, Any]) -> list[dict[str, Any]]:
    """주문 줄에서 바뀐 칸을 변경 내역의 모양으로 만든다.

    자가실측 · 지방주문 · 시공구분 · 접수일 · 접수시간 · 주문비고는 문서 밖에 있어
    :func:`diff_structured` 가 보지 못한다. 값이 정말 달라진 칸만 싣는다. 저장만 눌러도
    줄이 쌓이면 진짜 바뀐 것이 묻힌다.

    :param order: 새 값을 모두 넣은 주문.
    :param old_values: 새 값을 넣기 전에 적어 둔 값(칸 이름 → 값).
    :return: ``{'path','before','after','op'}`` 목록(변경 없으면 빈 목록).
    """
    changes: list[dict[str, Any]] = []
    for column, path in _FLAT_LEDGER_PATHS.items():
        old_raw = old_values.get(column)
        new_raw = getattr(order, column, None)
        if column in _FLAT_BOOL_COLUMNS:
            before: Any = bool(old_raw)
            after: Any = bool(new_raw)
            if before == after:
                continue
            op = 'set'
        else:
            before = _flat_text_value(old_raw)
            after = _flat_text_value(new_raw)
            if before == after:
                continue
            op = 'add' if before is None else ('clear' if after is None else 'set')
        changes.append({'path': path, 'before': before, 'after': after, 'op': op})
    return changes
