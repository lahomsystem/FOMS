"""고치기 전과 뒤를 견줘 바뀐 칸을 고른다."""

from typing import Any

from foms.services.erp_order_flags import is_erp_order_record
from foms.services.orders.structured_diff import normalize_for_ledger
from models import Order

#: AUDIT-GAP-01: 이 폼이 쓰는 평면 컬럼 → 변경 원장 경로(점 없는 컬럼명 = ORDER-FLAG-01 규약).
#:
#: **빠진 것은 일부러 뺐다.** ``customer_name``·``phone``·``manager_name``·``product``·
#: ``address``·``measurement_date``·``measurement_time``·``scheduled_date`` 는
#: ``structured_data`` 쌍둥이(``parties.customer.name``·``schedule.measurement.date``·
#: ``site.address_full`` …)가 아래 sd diff 로 이미 원장에 실린다 — 평면으로 또 넣으면 같은
#: 사실이 경로 2벌이 되어 감사 화면의 ``path_template`` 필터가 반쪽만 잡는다.
#:
#: ``status`` 는 **자기 path 로** 남긴다(``workflow.stage`` 로 매핑하지 않는다). 두 축은 어휘가
#: 달라서(AS 판정은 status, stage 는 MEASURE 로 남는다 — 2026-08-14 사고 축) 합치면 거짓 이력이 된다.
_LEDGER_FLAT_PATHS: dict[str, str] = {
    'received_date': 'received_date',
    'received_time': 'received_time',
    'status': 'status',
    'options': 'options',
    # Order.notes 컬럼(주문 비고)은 sd 의 ``notes`` 와 **다른 값**이다(sync 대상도 아니다).
    # 같은 path 를 쓰면 서로 다른 두 필드가 한 이력으로 합쳐진다.
    'notes': 'order_notes',
    'completion_date': 'completion_date',
    'as_received_date': 'as_received_date',
    'as_completed_date': 'as_completed_date',
    'shipping_scheduled_date': 'shipping_scheduled_date',
    'payment_amount': 'payment_amount',
    'is_cabinet': 'is_cabinet',
    # 플래그 3종. path 이름이 PUT /structured(ORDER-FLAG-01)와 **같으므로** 경로가 2벌이 되지
    # 않고 오히려 통일된다 — 이 폼만 빼 두면 다른 경로에서 메운 구멍이 여기에만 그대로 남는다.
    # is_regional·construction_type 은 권한 게이트를 통과한 값만 바뀌므로(무권한이면 기존값이
    # 강제되어 변경 자체가 없다) 무권한 저장에서는 행이 생기지 않는 것이 정상이다.
    'is_regional': 'is_regional',
    'construction_type': 'construction_type',
    'is_self_measurement': 'is_self_measurement',
}

#: bool 컬럼. 양쪽을 bool 로 맞춰야 컬럼 NULL(``None``) → ``False`` 가 허위 변경으로 남지 않는다.
_LEDGER_BOOL_KEYS: frozenset[str] = frozenset({
    'is_cabinet', 'is_regional', 'is_self_measurement',
})

#: 금액 경로. 빈 금액 칸이 ``0`` 으로 채워지는 것을 변경으로 읽지 않기 위한 표식이다
#: (``structured_diff._is_unset`` 의 numeric 규칙과 같은 뜻 — 경로에 점이 없어 그 판정을 못 탄다).
_LEDGER_NUMERIC_PATHS: frozenset[str] = frozenset({'payment_amount'})

#: 지방 체크리스트 6종 — 이 폼은 ``changes`` dict 에 담지 않고 setattr 만 한다(순서 = 저장 루프 순서).
_REGIONAL_CHECKLIST_FIELDS: tuple[str, ...] = (
    'measurement_completed',
    'regional_sales_order_upload',
    'regional_blueprint_sent',
    'regional_order_upload',
    'regional_cargo_sent',
    'regional_construction_info_sent',
)


def _compare_value(value: Any) -> Any:
    """변경 여부 **판정용** 값(절단 없음).

    저장 표현은 :func:`normalize_for_ledger` 가 120자에서 자르지만, 판정까지 잘린 값으로 하면
    120자 뒤만 바뀐 저장이 '무변경'으로 사라진다(그게 곧 무기록이다). 그래서 판정은 원문으로 한다.

    :param value: 컬럼에서 읽은 원시 값.
    :return: 비교 가능한 값(빈 문자열은 ``None``).
    """
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return normalize_for_ledger(value, '')
    return str(value).strip() or None


def _is_ledger_unset(value: Any, *, numeric: bool) -> bool:
    """정규 값이 "지정하지 않음"과 같은 뜻인지(``structured_diff._is_unset`` 과 같은 규칙).

    체크 안 한 체크박스(``False``)·빈 금액 칸(``0``)이 컬럼 기본값으로 채워지는 것을 변경으로
    적으면 저장 한 번마다 소음이 쌓여 진짜 변경이 묻힌다 — **양쪽이 모두** 이 상태일 때만 뺀다.

    :param value: :func:`normalize_for_ledger` 를 거친 값.
    :param numeric: 금액 경로면 ``True`` — 이때만 ``"0"`` 을 미지정과 같게 본다.
    :return: 미지정과 같은 뜻이면 ``True``.
    """
    if value is None or value is False:
        return True
    return bool(numeric and value == "0")


def _flat_change(path: str, before: Any, after: Any) -> dict[str, Any] | None:
    """평면 컬럼 변경 1건을 원장 change dict 로 만든다.

    저장 값은 sd diff 와 **같은 함수**(:func:`normalize_for_ledger`)를 거친다 — 빈값 동치와
    길이 절단 규칙이 갈라지면 같은 원장 안에서 두 갈래가 서로 다른 뜻으로 읽힌다.

    :param path: 원장 경로(점 없는 컬럼명).
    :param before: 저장 전 값.
    :param after: 저장 후 값.
    :return: ``{'path','before','after','op'}``. 실제 변경이 아니면 ``None``.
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


def _flat_ledger_changes(changes: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    """폼이 모은 ``changes`` 중 sd 쌍둥이가 없는 평면 컬럼만 원장 change 목록으로 옮긴다.

    :param changes: ``{필드: {'old','new'}}`` — 사람이 읽는 메시지용으로 이 라우트가 모은 dict.
    :return: 원장 change dict 목록(:data:`_LEDGER_FLAT_PATHS` 순서).
    """
    rows: list[dict[str, Any]] = []
    for field, path in _LEDGER_FLAT_PATHS.items():
        values = changes.get(field)
        if not values:
            continue
        before, after = values.get('old'), values.get('new')
        if field in _LEDGER_BOOL_KEYS:
            before, after = bool(before), bool(after)
        row = _flat_change(path, before, after)
        if row:
            rows.append(row)
    return rows


def _checklist_ledger_changes(order: Order, before: dict[str, bool]) -> list[dict[str, Any]]:
    """지방 체크리스트 6종 변경을 원장 change 목록으로 만든다.

    이 6종은 ``changes`` dict 에 담기지 않고 setattr 만 되므로, 쓰기 **직전**에 뜬 스냅샷과
    대조하는 것 말고는 before 를 알 방법이 없다.

    :param order: 저장 대상 주문(체크리스트 쓰기가 끝난 상태).
    :param before: 쓰기 직전 스냅샷(``{컬럼: bool}``).
    :return: 원장 change dict 목록.
    """
    rows: list[dict[str, Any]] = []
    for field in _REGIONAL_CHECKLIST_FIELDS:
        row = _flat_change(field, before.get(field, False), bool(getattr(order, field, False)))
        if row:
            rows.append(row)
    return rows


def _erp_sd_customer(order) -> dict:
    """ERP 주문의 ``structured_data.parties.customer`` (없으면 빈 dict).

    비ERP 주문은 sd 자체가 없으므로 늘 빈 dict 다 — 호출부가 flat 컬럼으로 떨어진다.

    Args:
        order: 주문 ORM 인스턴스.

    Returns:
        고객 dict. 모양이 어긋나면 빈 dict.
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
