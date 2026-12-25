"""탭과 미완료 묶음마다 건수를 세는 조건."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_

from foms.areas.as_board.queries.expr import (
    _as_billing_confirmed_expr,
    _as_billing_type_expr,
    _as_pending_expr,
    _as_visit_date_expr,
    _count_cases,
    _erp_as_completed_condition,
    _erp_as_incomplete_condition,
    _has_text_value,
    _sales_delivery_expr,
    _sales_delivery_true_filter,
)

AS_INCOMPLETE_BUCKET_KEYS = ('visit_confirmed', 'pending', 'unassigned', 'paid_unconfirmed')


def build_as_incomplete_bucket_conditions(
    *,
    incomplete_non_sales_condition,
    as_pending_true,
    as_visit_date_present,
    paid_unconfirmed_condition,
):
    """미완료 하위 버킷 조건(SSOT) — 탭 카운트·목록 필터·지도 쿼리가 공유한다.

    Args:
        incomplete_non_sales_condition: 미완료(영업/택배 제외) 조건.
        as_pending_true: `shipment.as_pending` true 조건.
        as_visit_date_present: `schedule.as_visit.date` 존재 조건.
        paid_unconfirmed_condition: 유상 미확정 조건.

    Returns:
        {bucket_key: SQLAlchemy 조건} — 키는 ``AS_INCOMPLETE_BUCKET_KEYS``.
    """
    return {
        'visit_confirmed': and_(incomplete_non_sales_condition, ~as_pending_true, as_visit_date_present),
        'pending': and_(incomplete_non_sales_condition, as_pending_true),
        'unassigned': and_(incomplete_non_sales_condition, ~as_pending_true, ~as_visit_date_present),
        'paid_unconfirmed': and_(incomplete_non_sales_condition, paid_unconfirmed_condition),
    }


def build_as_tab_query_conditions(*, dialect_name=''):
    """AS 탭 필터와 카운트가 공유하는 SQL 조건 context를 만든다."""
    sales_delivery = _sales_delivery_expr(dialect_name=dialect_name)
    sales_delivery_true = _sales_delivery_true_filter(sales_delivery)
    as_pending_true = _sales_delivery_true_filter(_as_pending_expr(dialect_name=dialect_name))
    as_visit_date_present = _has_text_value(_as_visit_date_expr(dialect_name=dialect_name))
    incomplete_non_sales_condition = and_(
        _erp_as_incomplete_condition(),
        ~sales_delivery_true,
    )
    sales_delivery_condition = and_(
        _erp_as_incomplete_condition(),
        sales_delivery_true,
    )
    # 비용(무상/유상/미정) 판정: JSONB ->> 등호 비교(ILIKE 금지). confirmed는 dialect별
    # boolean 표현 차이(postgres 'true' / sqlite 1) 때문에 true 집합 필터로 판정한다.
    billing_type = _as_billing_type_expr(dialect_name=dialect_name)
    billing_confirmed_true = _sales_delivery_true_filter(
        _as_billing_confirmed_expr(dialect_name=dialect_name)
    )
    paid_unconfirmed_condition = and_(billing_type == 'paid', ~billing_confirmed_true)
    billing_filters = {
        'free': billing_type == 'free',
        'paid': billing_type == 'paid',
        'undecided': billing_type == 'undecided',
    }
    return {
        "as_pending_true": as_pending_true,
        "as_visit_date_present": as_visit_date_present,
        "incomplete_non_sales_condition": incomplete_non_sales_condition,
        "sales_delivery_condition": sales_delivery_condition,
        "paid_unconfirmed_condition": paid_unconfirmed_condition,
        "billing_filters": billing_filters,
    }


def _pick_bucket(tab: str, bucket: str | None, incomplete_buckets: dict[str, Any]) -> str:
    """미완료 탭에서 누른 묶음 이름. 'total' · 빈 값 · 다른 탭이면 빈 글자(묶음으로 거르지 않음)."""
    as_bucket = (bucket or '').strip()
    return as_bucket if tab == 'incomplete' and as_bucket in incomplete_buckets else ''


def _split_counts(counts: dict[str, int]) -> dict[str, dict[str, int]]:
    """한 번에 센 건수를 탭 건수와 미완료 요약으로 나눈다. 요약의 'total' 은 미완료 탭과 같은 수다."""
    return {
        "as_tab_counts": {name: counts[name] for name in ('sales_delivery', 'incomplete', 'completed')},
        "as_incomplete_summary": {
            'total': counts['incomplete'],
            **{name: counts[name] for name in AS_INCOMPLETE_BUCKET_KEYS},
        },
    }


def build_as_tab_count_context(
    filtered_base_query,
    *,
    tab,
    bucket,
    incomplete_non_sales_condition,
    sales_delivery_condition,
    as_pending_true,
    as_visit_date_present,
    paid_unconfirmed_condition,
):
    """AS 탭 카운트와 미완료 summary count context를 계산한다.

    Returns:
        {
            "incomplete_buckets": {...},
            "as_bucket": str,
            "as_tab_counts": {...},
            "as_incomplete_summary": {...},
        }
    """
    # 요약 건수와 목록 거르기가 같은 조건을 써서, 칩에 적힌 수와 눌러서 나온 목록이 늘 맞는다.
    incomplete_buckets = build_as_incomplete_bucket_conditions(
        incomplete_non_sales_condition=incomplete_non_sales_condition,
        as_pending_true=as_pending_true,
        as_visit_date_present=as_visit_date_present,
        paid_unconfirmed_condition=paid_unconfirmed_condition,
    )
    # 탭 건수와 미완료 요약은 같은 모집단을 세므로 한 쿼리로 합쳐 표를 한 번만 훑는다.
    counts = _count_cases(
        filtered_base_query,
        ('sales_delivery', sales_delivery_condition),
        ('incomplete', incomplete_non_sales_condition),
        ('completed', _erp_as_completed_condition()),
        *((name, incomplete_buckets[name]) for name in AS_INCOMPLETE_BUCKET_KEYS),
    )
    return {
        "incomplete_buckets": incomplete_buckets,
        "as_bucket": _pick_bucket(tab, bucket, incomplete_buckets),
        **_split_counts(counts),
    }
