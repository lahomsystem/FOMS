"""주문 한 줄에 보일 금액 · 단계 · 알림 표시를 붙인다."""

import logging
from foms.areas.order_rules.service.construction_dates import pick_nearest_date, split_date_text
from foms.areas.order_rules.service.display_names import (
    normalize_date_to_yyyymmdd,
    clean_dict_like_name,
    manager_display_name,
    normalize_manager_name,
)
from foms.areas.order_rules.service.manager_names import order_manager_match_names
from foms.areas.order_rules.service.order_flags import is_erp_order_record
from foms.areas.order_rules.service.permissions import can_modify_domain, get_assignee_ids
from foms.areas.order_rules.service.policy_constants import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.common.business_calendar import business_days_until
from foms.services.datetime_kst import get_today_kst, now_utc_naive, to_utc_naive
from foms.services.error_logging import log_handled_exception
from foms.services.estimate_service import _extract_discount_amount, _extract_free_input_amount
from foms.services.orders.drawing_confirm_partial import drop_cancelled

logger = logging.getLogger(__name__)


def _erp_coerce_item_price_krw(item: dict) -> int:
    """structured_data.items[] 행에서 단가(원) 정수 추출. 클라이언트 erpRecalcItemsTotal과 동일하게 숫자만 파싱."""
    if not isinstance(item, dict):
        return 0
    raw = item.get('price')
    if raw is None or raw is False:
        return 0
    if isinstance(raw, bool):
        return 0
    try:
        if isinstance(raw, (int, float)):
            if raw < 0:
                return 0
            return int(raw) if raw == int(raw) else int(float(raw))
        digits = ''.join(c for c in str(raw) if c.isdigit())
        return int(digits) if digits else 0
    except (TypeError, ValueError):
        return 0


def _whole_won(number) -> int | None:
    """숫자를 원 단위 정수로 바꾼다. 음수면 None."""
    if number < 0:
        return None
    return int(number) if number == int(number) else int(float(number))


def _erp_coerce_items_total_krw(raw) -> int | None:
    """structured_data.totals.items_total 단일 값 정규화. 불가 시 None."""
    if raw is None or raw is False:
        return None
    if isinstance(raw, bool):
        return None
    try:
        if isinstance(raw, (int, float)):
            return _whole_won(raw)
        s = str(raw).strip().replace(',', '')
        if not s:
            return None
        v = int(float(s))
        return max(0, v)
    except (TypeError, ValueError):
        return None


def _erp_coerce_payment_deposit_krw(raw) -> int | None:
    """structured_data.payment.deposit / payments.deposit 값을 원화 정수로 정규화."""
    if raw is None or raw is False:
        return None
    if isinstance(raw, dict):
        if 'amount' in raw:
            return _erp_coerce_payment_deposit_krw(raw.get('amount'))
        if 'raw' in raw:
            return _erp_coerce_payment_deposit_krw(raw.get('raw'))
        return None
    if isinstance(raw, bool):
        return None
    try:
        if isinstance(raw, (int, float)):
            return _whole_won(raw)
        digits = ''.join(c for c in str(raw) if c.isdigit())
        return int(digits) if digits else None
    except (TypeError, ValueError):
        return None


def erp_deposit_amount_from_structured(sd: dict) -> int | None:
    """ERP 주문 structured_data에서 예약금(선금) 원화 금액을 산출한다.
    웹 클라이언트 `#erp-deposit-amount`와 동일한 payment.deposit 소스.
    """
    if not isinstance(sd, dict):
        return None
    for payment_key in ('payment', 'payments'):
        payment_data = sd.get(payment_key)
        if not isinstance(payment_data, dict) or 'deposit' not in payment_data:
            continue
        coerced = _erp_coerce_payment_deposit_krw(payment_data.get('deposit'))
        if coerced is None:
            return None
        return max(0, coerced)
    return None


def erp_payment_amount_from_structured(sd: dict) -> int | None:
    """ERP 주문 structured_data에서 품목 합계(원)를 산출한다.
    웹 클라이언트 `#erp-items-total`은 totals.items_total 또는 품목 price 합과 일치한다.
    """
    if not isinstance(sd, dict):
        return None
    totals = sd.get('totals')
    if isinstance(totals, dict) and 'items_total' in totals:
        coerced = _erp_coerce_items_total_krw(totals.get('items_total'))
        if coerced is not None:
            return coerced
    items = sd.get('items')
    if not isinstance(items, list) or not items:
        return None
    return sum(_erp_coerce_item_price_krw(it) for it in items)


def erp_shipping_price_from_structured(sd: dict) -> int | None:
    """주문의 출고가(원)를 구한다. 0 과 (품목 합계 + 직접 적은 금액(배송 등) - 할인) 가운데 큰 값이다.

    읽기만 하는 요약 화면에 보이는 총액이고, 여기서 예약금을 빼면 잔금이다. 저장된 품목 합계(totals.items_total)는
    바꾸지 않는다.

    :param sd: 주문의 structured_data.
    :return: 출고가(원). 품목 합계를 구할 수 없으면 None.
    """
    items_total = erp_payment_amount_from_structured(sd)
    if items_total is None:
        return None
    # 통합 관제판과 같은 곳에서 파생한다.
    free_input = _extract_free_input_amount(sd) if isinstance(sd, dict) else 0
    discount = _extract_discount_amount(sd) if isinstance(sd, dict) else 0
    return max(0, int(items_total) + int(free_input or 0) - int(discount or 0))


def _apply_parties(order, parties) -> None:
    """손님 · 담당 · 발주사 이름을 주문 칸에 덮어 적는다."""
    customer = (parties.get('customer') or {}).get('name')
    if customer:
        order.customer_name = customer
    phone = (parties.get('customer') or {}).get('phone')
    if phone:
        order.phone = phone
    raw_manager = parties.get('manager')
    manager_name = normalize_manager_name(raw_manager, getattr(order, 'manager_name', ''))
    if manager_name:
        order.manager_name = manager_name
    elif getattr(order, 'manager_name', None) and isinstance(order.manager_name, str):
        cleaned = clean_dict_like_name(order.manager_name)
        if cleaned != order.manager_name:
            order.manager_name = cleaned
    orderer = (parties.get('orderer') or {}).get('name')
    if orderer:
        order.orderer_name = orderer


def _apply_address(order, site) -> None:
    """현장 주소를 주문 칸에 덮어 적는다."""
    address_full = site.get('address_full')
    address_main = site.get('address_main')
    address_detail = site.get('address_detail')
    if address_full:
        order.address = address_full
    elif address_main:
        order.address = f"{address_main} {address_detail}".strip() if address_detail else address_main


def _apply_product_summary(order, items) -> None:
    """품목의 제품 이름을 쉼표로 이어 제품 칸에 적는다."""
    product_parts = []
    for item in items:
        if not isinstance(item, dict):
            continue
        product_name = item.get('product_name')
        if isinstance(product_name, str):
            product_name = product_name.strip()
        else:
            product_name = None
        if not product_name:
            continue
        product_parts.append(product_name)
    if product_parts:
        order.product = ", ".join(product_parts)


def _schedule_day(entry):
    """일정 칸 하나의 날짜를 YYYY-MM-DD 로. 비어 있으면 None."""
    raw = entry.get('date')
    return normalize_date_to_yyyymmdd(raw) if raw else None


def _apply_schedule(order, schedule) -> bool:
    """실측 · 시공 · AS 방문 일정을 주문 칸에 적는다.

    Returns:
        ERP 주문이면 True.
    """
    # 실측일: ERP Order일 때만 schedule.measurement.date 사용 (비 ERP 주문은 DB 컬럼 유지, 예: 1843)
    measurement = schedule.get('measurement') or {}
    measurement_date = _schedule_day(measurement)
    is_erp_order = is_erp_order_record(order)
    if is_erp_order and measurement_date:
        order.measurement_date = measurement_date
    measurement_time = measurement.get('time')
    if measurement_time:
        order.measurement_time = measurement_time
    # 시공일: ERP Order일 때만 schedule.construction.date 사용
    construction_date = _schedule_day(schedule.get('construction') or {})
    if is_erp_order and construction_date:
        order.scheduled_date = construction_date

    # AS 방문일: ERP Beta / 레거시 공통으로 structured_data의 schedule.as_visit.date 조회
    order.as_visit_date = _schedule_day(schedule.get('as_visit') or {})

    # 기존 주문(실측일 컬럼): ERP Beta가 아니거나 schedule.measurement.date 없을 때 DB measurement_date 정규화만
    if not (is_erp_order and measurement_date) and getattr(order, 'measurement_date', None):
        normalized_legacy = normalize_date_to_yyyymmdd(order.measurement_date)
        if normalized_legacy:
            order.measurement_date = normalized_legacy
    return is_erp_order


def apply_erp_display_fields(order):
    """structured_data에서 Order 표시용 속성 채우기 (customer_name, phone, product 등)"""
    if not order or not order.structured_data:
        return
    sd = order.structured_data
    if not isinstance(sd, dict):
        return

    _apply_parties(order, sd.get('parties') or {})
    _apply_address(order, sd.get('site') or {})
    # 취소 품목은 제품 요약에서 뺀다
    _apply_product_summary(order, drop_cancelled(sd.get('items') or []))
    is_erp_order = _apply_schedule(order, sd.get('schedule') or {})

    # 결제금액: ERP는 structured payment.deposit(예약금)이 진실값 — #erp-deposit-amount와 동일
    if is_erp_order:
        pa = erp_deposit_amount_from_structured(sd)
        if pa is not None:
            order.payment_amount = pa


def _erp_get_urgent_flag(structured_data):
    try:
        return bool((structured_data or {}).get('flags', {}).get('urgent'))
    except Exception:  # noqa: BLE001 — 깨진 표시 칸은 긴급이 아닌 것으로 본다
        logger.info("긴급 표시 칸을 읽지 못해 긴급이 아닌 것으로 본다", exc_info=True)  # flags 칸이 빈 값인 옛 주문은 목록 줄마다 올 수 있어 info 로만 적는다
        return False


def _stage_label(stage):
    """저장된 단계 값을 화면 이름으로. 맞는 것이 없으면 저장된 값 그대로."""
    if stage in STAGE_LABELS:
        return STAGE_LABELS.get(stage)
    stage_code = STAGE_NAME_TO_CODE.get(stage, None)
    if stage_code and stage_code in STAGE_LABELS:
        return STAGE_LABELS.get(stage_code)
    for label in STAGE_LABELS.values():
        if stage.startswith(label) or label.startswith(stage.replace('(CS)', '')):
            return label
    return stage


def erp_get_stage(order, structured_data):
    try:
        st = ((structured_data or {}).get('workflow') or {}).get('stage')
        if st:
            return _stage_label(st)
    except Exception:  # noqa: BLE001, S110 — 이상한 단계 값 한 건은 '주문접수'로 보인다
        pass  # failopen: intentional
    return '주문접수'


def erp_has_media(order, attachments_count: int):
    return attachments_count > 0


def erp_alerts(order, structured_data, attachments_count: int):
    urgent = _erp_get_urgent_flag(structured_data)
    meas_text = (((structured_data or {}).get('schedule') or {}).get('measurement') or {}).get('date')
    cons_text = (((structured_data or {}).get('schedule') or {}).get('construction') or {}).get('date')
    today_kst = get_today_kst()
    # 날짜가 여럿이면 오늘 이후 가장 가까운 날(모두 지났으면 마지막 날)로 센다 — 글 통째로는 못 읽는다.
    # 주문 칸 글만 본다: 숫자판은 schedule 만 투영해 부르므로 제품 칸까지 보면 줄 배지와 수가 갈린다.
    meas_date = pick_nearest_date(split_date_text(meas_text), today_kst)
    cons_date = pick_nearest_date(split_date_text(cons_text), today_kst)
    meas_d = business_days_until(meas_date.isoformat(), today=today_kst) if meas_date else None
    cons_d = business_days_until(cons_date.isoformat(), today=today_kst) if cons_date else None
    measurement_d4 = meas_d is not None and 0 <= meas_d <= 4
    construction_d3 = cons_d is not None and 0 <= cons_d <= 3
    try:
        stage = ((structured_data or {}).get('workflow') or {}).get('stage')
    except Exception:  # noqa: BLE001 — 깨진 진행 칸은 단계 없음으로 본다
        log_handled_exception("주문의 진행 단계 칸을 읽다가 실패했다")
        stage = None
    production_d2 = cons_d is not None and 0 <= cons_d <= 2 and stage not in ('CONSTRUCTION',)
    drawing_overdue = False
    try:
        wf = (structured_data or {}).get('workflow') or {}
        st = wf.get('stage')
        stage_updated_at = wf.get('stage_updated_at')
        if st in ('DRAWING', 'CONFIRM') and stage_updated_at:
            ts = to_utc_naive(stage_updated_at)
            if ts is not None:
                delta = now_utc_naive() - ts
                drawing_overdue = delta.total_seconds() >= (48 * 3600)
    except Exception:  # noqa: BLE001 — 깨진 시각 값은 늦지 않은 것으로 본다
        log_handled_exception("도면 단계가 늦었는지 따지다가 실패했다")
        drawing_overdue = False
    return {
        'urgent': urgent,
        'measurement_d4': measurement_d4,
        'measurement_days': meas_d,
        'construction_d3': construction_d3,
        'construction_days': cons_d,
        'production_d2': production_d2,
        'production_days': cons_d,
        'drawing_overdue': drawing_overdue
    }


def _sales_domain_fallback_match(user, order, structured_data) -> bool:
    if not user:
        return False
    try:
        sales_assignee_ids = get_assignee_ids(order, 'SALES_DOMAIN')
    except Exception:  # noqa: BLE001 — 담당 칸을 못 읽으면 지정 담당이 없는 것으로 본다
        log_handled_exception("주문의 영업 담당 칸을 읽다가 실패했다")
        sales_assignee_ids = []
    if sales_assignee_ids:
        return False
    manager_names = set()
    parties = (structured_data.get('parties') or {}) if isinstance(structured_data, dict) else {}
    manager_name_sd = manager_display_name(parties)
    if manager_name_sd:
        manager_names.add(manager_name_sd.lower())
    # 대표가 아닌 담당자도 영업 담당이다.
    manager_names.update(order_manager_match_names(structured_data))
    manager_name_col = (order.manager_name or '').strip()
    if manager_name_col:
        manager_names.add(manager_name_col.lower())
    wf_tmp = (structured_data.get('workflow') or {}) if isinstance(structured_data, dict) else {}
    current_quest = (wf_tmp.get('current_quest') or {})
    owner_person = (current_quest.get('owner_person') or '').strip()
    if owner_person:
        manager_names.add(owner_person.lower())
    user_name = (user.name or '').strip().lower()
    user_username = (user.username or '').strip().lower()
    return (user_name in manager_names) or (user_username in manager_names)


def _can_modify_sales_domain(user, order, structured_data, emergency_override=False, override_reason=None) -> bool:
    if not user:
        return False
    if can_modify_domain(user, order, 'SALES_DOMAIN', emergency_override, override_reason):
        return True
    return _sales_domain_fallback_match(user, order, structured_data)


def _drawing_status_label(status: str) -> str:
    code = (status or '').upper()
    return {
        'PENDING': '작업중',
        'TRANSFERRED': '확정 대기',
        'RETURNED': '수정 요청됨',
        'CONFIRMED': '완료',
        'DONE': '완료',
    }.get(code, code or '-')


def _drawing_next_action_text(drawing_status: str, has_assignee: bool) -> str:
    """도면 단계 다음 액션 문구(도면팀 관점 — 누가 무엇을 해야 하는지).

    Args:
        drawing_status: 도면 상태 코드(PENDING/TRANSFERRED/RETURNED/CONFIRMED 등).
        has_assignee: 도면 담당자 지정 여부.

    Returns:
        표시용 한글 문구.
    """
    s = (drawing_status or 'PENDING').upper()
    if not has_assignee:
        return '도면 담당자 지정 필요'
    if s == 'TRANSFERRED':
        return '주문 담당 확정 대기'
    if s == 'RETURNED':
        return '도면 담당 수정본 재전달 필요'
    if s in ('CONFIRMED', 'DONE'):
        return '도면 완료 · 다음 단계 확인'
    return '도면 담당 전달 진행'


def apply_erp_display_fields_to_orders(orders, processed_ids=None):
    """주문 목록에 표시용 필드를 한 번씩만 적용한다."""
    if not orders:
        return
    if processed_ids is None:
        processed_ids = set()
    for order in orders:
        if order and order.id not in processed_ids:
            apply_erp_display_fields(order)
