"""실측 날짜가 없는 주문을 목록 줄로 만든다."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.measure.queries.undated import (
    MEASUREMENT_UNDATED_DISPLAY_CAP,
    MEASUREMENT_UNDATED_SCAN_BATCH,
    MEASUREMENT_UNDATED_SCAN_LIMIT,
    _build_measurement_undated_query,
    read_next_undated,
)
from foms.areas.measure.schemas.dates import extract_all_measurement_dates
from foms.services.erp_display import (
    _ensure_dict,
    apply_erp_display_fields_to_orders,
    normalize_manager_name,
    self_measurement_four_checks_done,
)
from foms.services.erp_order_flags import is_erp_order_record
from foms.services.erp_policy import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.orders.manager_names import order_manager_match_names
from foms.services.orders.status_constants import STATUS

logger = logging.getLogger(__name__)


def is_measurement_undated(order: Any) -> bool:
    """실측일이 하나도 정해지지 않은 주문인지 판정한다.

    '추후통보'/'미정' 같은 텍스트는 날짜 정규화에 실패해 빈 리스트가 되므로
    여기서 True 가 된다 — 이것이 이 기능의 목표 집합이다.

    파라미터:
        order: Order ORM 행 (schedule_dates 관계가 로드돼 있어야 N+1 이 안 난다).
    반환값:
        실측일이 하나도 없으면 True.
    """
    return not extract_all_measurement_dates(order)


def resolve_manager_name(order: Any) -> str:
    """담당자 표시명을 해석한다(실측 대시보드 담당자 필터와 동일 규칙).

    ERP 주문은 structured_data.parties.manager 를 우선하고 Order.manager_name 을 폴백한다.

    파라미터:
        order: Order ORM 행.
    반환값:
        정규화된 담당자명(없으면 빈 문자열).
    """
    sd = getattr(order, 'structured_data', None)
    # truthiness 로 판정한다 — 대시보드 get_manager_name_for_sort 와 1:1 일치시키기 위함.
    # isinstance 로 보면 sd == {} 인 ERP 주문이 ERP 분기로 들어가, 대시보드는 raw
    # manager_name 을 쓰는데 여기만 사용자 id 를 이름으로 해석해 집합이 갈린다.
    if getattr(order, 'is_erp_order', False) and isinstance(sd, dict) and sd:
        parties = sd.get('parties')
        raw_manager = parties.get('manager') if isinstance(parties, dict) else None
        erp_manager = normalize_manager_name(raw_manager, getattr(order, 'manager_name', '') or '')
        if erp_manager:
            return erp_manager
    return getattr(order, 'manager_name', '') or ''


def resolve_measurement_undated_status_label(order: Any) -> str:
    """목록에 표시할 상태 라벨(ERP 주문은 단계, 그 외는 legacy 상태).

    파라미터:
        order: Order ORM 행.
    반환값:
        표시용 라벨 문자열(없으면 빈 문자열).
    """
    if not is_erp_order_record(order):
        status = getattr(order, 'status', None) or ''
        return STATUS.get(status, status)

    sd = _ensure_dict(getattr(order, 'structured_data', None))
    workflow = sd.get('workflow')
    workflow_stage = workflow.get('stage') if isinstance(workflow, dict) else None
    raw = str(getattr(order, 'erp_stage_code', None) or workflow_stage or '').strip().strip('"')
    if not raw:
        return '주문접수'
    if raw in STAGE_LABELS:
        return STAGE_LABELS[raw]
    if raw in STAGE_NAME_TO_CODE:
        return STAGE_LABELS.get(STAGE_NAME_TO_CODE[raw], raw)
    return raw


def build_measurement_undated_row(order: Any) -> dict[str, Any]:
    """목록 한 줄. 주문을 여는 주소는 routes 가 붙인다.

    파라미터:
        order: 표시 필드가 이미 적용된(`apply_erp_display_fields_to_orders`) Order 행.
    반환값:
        JSON 직렬화 가능한 dict.
    """
    return {
        'id': order.id,
        'customer_name': order.customer_name or '',
        'phone': order.phone or '',
        'address': order.address or '',
        'manager_name': resolve_manager_name(order),
        'status_label': resolve_measurement_undated_status_label(order),
        'received_date': order.received_date or '',
        'product': order.product or '',
        'is_regional': bool(order.is_regional),
        'is_self_measurement': bool(order.is_self_measurement),
    }


def _passes_measurement_undated_python_filters(order: Any, manager_filter: str) -> bool:
    """파이썬 정밀 판정(자가실측 완료 제외 → 실측일 미정 → 담당자 일치).

    파라미터:
        order: 표시 필드가 적용된 Order 행.
        manager_filter: 담당자 정확 일치 필터(빈 문자열이면 미적용).
    반환값:
        목록에 남길 주문이면 True.
    """
    if self_measurement_four_checks_done(order):
        return False
    if not is_measurement_undated(order):
        return False
    if manager_filter:
        key = manager_filter.strip().lower()
        # MULTI-MGR-01: 대표가 아닌 담당자로 걸러도 나온다.
        if resolve_manager_name(order).strip().lower() != key and key not in order_manager_match_names(
            getattr(order, 'structured_data', None), getattr(order, 'manager_name', None)
        ):
            return False
    return True


def collect_measurement_undated_orders(
    db: Session,
    *,
    search_q: str = '',
    manager_filter: str = '',
    current_user: Any = None,
    mine_filter_active: bool = False,
) -> tuple[list[Any], bool]:
    """실측일 미정 주문을 수집한다.

    반환값:
        (판정 통과 주문 리스트, 스캔 상한 발동 여부). 표시 상한은 여기서 자르지 않는다.
    """
    base_query = _build_measurement_undated_query(
        db,
        search_q=search_q,
        current_user=current_user,
        mine_filter_active=mine_filter_active,
    )

    matched: list[Any] = []
    scanned = 0
    scan_capped = False
    cursor_id: int | None = None

    while chunk := read_next_undated(base_query, cursor_id, MEASUREMENT_UNDATED_SCAN_BATCH):
        cursor_id = chunk[-1].id
        scanned += len(chunk)

        for row in chunk:
            row.structured_data = _ensure_dict(row.structured_data)
        apply_erp_display_fields_to_orders(chunk)
        matched.extend(
            o for o in chunk
            if _passes_measurement_undated_python_filters(o, manager_filter)
        )

        if len(chunk) < MEASUREMENT_UNDATED_SCAN_BATCH:
            break
        if scanned >= MEASUREMENT_UNDATED_SCAN_LIMIT:
            scan_capped = True
            logger.warning(
                '[MEAS_UNDATED] 스캔 backstop 발동 scanned=%s limit=%s',
                scanned, MEASUREMENT_UNDATED_SCAN_LIMIT,
            )
            break

    return matched, scan_capped


def build_measurement_undated_payload(
    db: Session,
    *,
    search_q: str = '',
    manager_filter: str = '',
    current_user: Any = None,
    mine_filter_active: bool = False,
) -> dict[str, Any]:
    """API `data` 페이로드를 만든다(표시 상한 적용 + 절단 사실 노출).

    파라미터:
        db: SQLAlchemy 세션.
        search_q: 검색어(선택).
        manager_filter: 담당자 정확 일치 필터(선택).
        current_user: 로그인 사용자(mine 필터용).
        mine_filter_active: True 면 내 담당 주문만.
    반환값:
        {rows, count, total, truncated, scan_capped, display_cap} dict.
    """
    orders, scan_capped = collect_measurement_undated_orders(
        db,
        search_q=search_q,
        manager_filter=manager_filter,
        current_user=current_user,
        mine_filter_active=mine_filter_active,
    )
    total = len(orders)
    truncated = total > MEASUREMENT_UNDATED_DISPLAY_CAP
    visible = orders[:MEASUREMENT_UNDATED_DISPLAY_CAP]
    return {
        'rows': [build_measurement_undated_row(o) for o in visible],
        'count': len(visible),
        'total': total,
        'truncated': truncated,
        'scan_capped': scan_capped,
        'display_cap': MEASUREMENT_UNDATED_DISPLAY_CAP,
    }
