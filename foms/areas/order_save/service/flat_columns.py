"""주문 문서의 값을 목록용 칸에 맞춰 적는다."""

import re
from typing import Any, Mapping, Optional

from foms.services.orders.construction_type import normalize_regional_construction_type
from models import Order


def _field_affects_totals(field: str) -> bool:
    """이 인라인 필드가 **금액 파생값을 바꾸는가**.

    ``totals`` 는 ``items[].price`` 와 ``payment.*`` 에서만 나온다
    (:func:`~foms.services.orders.structured_form_projection.recompute_totals`).
    그 두 곳을 고쳤는데 재계산을 안 하면 저장된 ``totals`` 가 옛 값으로 남아, 저장
    ``totals`` 를 먼저 읽는 표면(모바일 요약 등)이 **품목금액을 넣었는데도 잔금 0원**을
    계속 보여준다. 2026-08-26 CEO 지적(M-1): 품목금액 인라인 저장 버튼을 화면에 다는
    순간 돈이 사라지는 트립와이어였다.

    Args:
        field: 인라인 패치 경로(예: ``items.0.price``, ``payment.deposit``).

    Returns:
        재계산이 필요하면 True.
    """
    if field.startswith("payment."):
        return True
    parts = field.split(".")
    return len(parts) >= 3 and parts[0] == "items" and parts[2] == "price"


def _denied_flag_paths(
    order: Order,
    payload: Mapping[str, Any],
    *,
    regional_locked: bool = True,
    factory2_locked: bool = True,
) -> list[str]:
    """무권한 요청이 실제로 바꾸려 한 플래그 경로만 골라낸다 (ORDER-FLAG-01).

    폼은 저장할 때마다 세 값을 늘 함께 보낸다 — 값이 그대로인 요청까지 감사에 남기면
    무권한 사용자가 주문을 열어보기만 해도 ``ACCESS_DENIED`` 가 쌓인다.

    :param order: 대상 주문(현재 저장값 비교 기준).
    :param payload: 요청 JSON.
    :param regional_locked: 지방주문·시공 구분이 잠겼는지.
    :param factory2_locked: 라홈시스템이 잠겼는지.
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


def _normalize_happy_call(flags: dict) -> None:
    """``flags.happy_call`` 을 허용값(부재·콜백)만 남긴다. 빈 값·낯선 값은 키째 뺀다."""
    value = flags.get('happy_call')
    value = value.strip() if isinstance(value, str) else ''
    if value in HAPPY_CALL_VALUES:
        flags['happy_call'] = value
    else:
        flags.pop('happy_call', None)


def _restore_locked_factory2(old_sd: Mapping[str, Any], structured_data: dict) -> None:
    """저장 직전에 ``flags.factory2`` 를 기존값으로 되돌린다 (ORDER-FLAG-01).

    ``flags`` 는 서버 보존 대상이 아니라 클라이언트가 통째로 덮는 자리다
    (``_preserve_operational_structured_state`` 의 deep-merge 목록에 없다). 그래서
    무권한 요청은 payload 를 고쳐 놓는 것 말고는 막을 자리가 없다. 키가 없었으면
    없는 채로 되돌린다 — 없던 키를 ``False`` 로 채우면 원장에 없는 변경이 생긴다.

    :param old_sd: 락 아래에서 읽은 저장값.
    :param structured_data: 이번 요청의 payload(제자리 수정).
    """
    stored_flags = old_sd.get('flags') if isinstance(old_sd.get('flags'), dict) else {}
    if 'factory2' in stored_flags:
        structured_data['flags']['factory2'] = stored_flags['factory2']
    else:
        structured_data['flags'].pop('factory2', None)


#: 상차일 입력 형식(``<input type="date">`` 값).
_ISO_DATE_RE = re.compile(r'^\d{4}-\d{2}-\d{2}$')

#: PUT 이 setattr 하는 평면 컬럼 → 원장 ``path`` (ORDER-FLAG-01 · AUDIT-GAP-01).
#:
#: 경로는 점 없는 컬럼명을 그대로 쓴다 — 점 경로로 적으면 되돌리기가 없는
#: ``structured_data`` 키를 만들어 두 벌 진실이 된다. ``notes`` 만 이름이 다른데,
#: ``sd['notes']`` 는 phone/address/measurement/construction 4칸짜리 **객체**라 같은 path 를
#: 쓰면 서로 다른 두 필드가 한 이력으로 합쳐지기 때문이다.
_FLAT_LEDGER_PATHS: dict[str, str] = {
    'is_regional': 'is_regional',
    'construction_type': 'construction_type',
    'is_self_measurement': 'is_self_measurement',
    'received_date': 'received_date',
    'received_time': 'received_time',
    'notes': 'order_notes',
    # 협력사 지방주문 상차일 — 지방 대시보드 상차 예정일 칸과 같은 컬럼·같은 원장 경로
    # (orders/field_update.py ``_LEDGER_FLAT_PATHS``).
    'shipping_scheduled_date': 'shipping_scheduled_date',
}

#: 불리언으로 비교할 평면 컬럼. ``None`` 과 ``False`` 는 같은 뜻이라 op 는 항상 ``set`` 이다.
_FLAT_BOOL_COLUMNS: frozenset[str] = frozenset({'is_regional', 'is_self_measurement'})


def _flat_text_value(value: Any) -> Optional[str]:
    """평면 텍스트 컬럼의 원장 비교값.

    컬럼마다 빈값이 ``None`` 이기도 하고 ``''`` 이기도 하다(경로에 따라 다르게 쓰였다).
    둘을 같은 뜻으로 접어야 빈값→빈값 저장이 가짜 변경으로 기록되지 않는다.

    :param value: 컬럼에서 읽은 원시 값.
    :return: 문자열 또는 ``None``(빈값).
    """
    if value is None:
        return None
    text_value = value if isinstance(value, str) else str(value)
    return text_value or None


def _flat_flag_changes(order: Order, old_values: Mapping[str, Any]) -> list[dict[str, Any]]:
    """평면 컬럼 변경을 원장 change dict 로 옮긴다 (ORDER-FLAG-01 · AUDIT-GAP-01).

    자가실측·지방주문·시공구분·접수일·접수시간·주문비고는 ``structured_data`` 밖이라
    :func:`diff_structured` 가 못 본다. 값이 실제로 달라진 컬럼만 싣는다 — 저장 버튼만 눌러도
    행이 쌓이면 진짜 변경이 묻힌다.

    :param order: setattr 이 모두 끝난 주문(현재값 출처).
    :param old_values: setattr **전에** 떠 둔 저장값 스냅샷(컬럼명 → 값).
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
