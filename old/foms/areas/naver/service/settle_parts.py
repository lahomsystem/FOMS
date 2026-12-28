"""정산 자료를 날짜 구간으로 나눠 종류마다 받아 넣는다."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Optional

from foms.areas.naver.queries.settle import replace_partition
from foms.areas.naver.schemas.settle_fields import (
    BACKFILL_WINDOW_DAYS,
    CASE_FIELDS,
    COMMISSION_FIELDS,
    DAILY_FIELDS,
    DAILY_RANGE_MAX_DAYS,
    VAT_CASE_FIELDS,
    VAT_DAILY_FIELDS,
    VAT_FINAL_DAY,
)
from foms.areas.naver.service.client_base import DEFAULT_SETTLE_PERIOD_TYPE
from foms.areas.naver.service.settle_pages import SyncContext, fetch_pages, apply_matching
from foms.areas.naver.service.settle_rows import build_row
from models import NaverSettleCase, NaverSettleCommission, NaverSettleDaily, NaverVatCase, NaverVatDaily


def iter_days(start: date, end: date) -> list[date]:
    """``[start, end]`` 의 날짜를 하루씩(끝 포함)."""
    if end < start:
        return []
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def split_windows(start: date, end: date, size_days: int = BACKFILL_WINDOW_DAYS
                  ) -> list[tuple[date, date]]:
    """긴 기간을 ``size_days`` 일씩 나눈다. 시작일과 끝일을 모두 포함한다.

    Args:
        start: 구간 시작.
        end: 구간 끝.
        size_days: 한 구간의 날짜 수.

    Returns:
        ``(구간 시작, 구간 끝)`` 목록.
    """
    if end < start:
        return []
    windows: list[tuple[date, date]] = []
    cursor = start
    step = max(1, int(size_days))
    while cursor <= end:
        finish = min(cursor + timedelta(days=step - 1), end)
        windows.append((cursor, finish))
        cursor = finish + timedelta(days=1)
    return windows


def last_month_bounds(today: date) -> tuple[date, date]:
    """지난달 1일과 말일을 준다. 부가세는 지난달 말일까지만 조회된다."""
    first_of_this_month = today.replace(day=1)
    last_day = first_of_this_month - timedelta(days=1)
    return (last_day.replace(day=1), last_day)


def resolve_vat_months(state: dict[str, Any], today: date, *,
                       backfill_from: Optional[date]) -> list[tuple[date, date]]:
    """이번에 부가세를 받을 달을 정한다.

    매달 10일부터 지난달의 확정된 값을 한 번만 받고, 받은 달을 ``vat_final_month`` 에 적어 둔다.
    지난 기간을 다시 받을 때는 ``backfill_from`` 이 든 달부터 지난달까지 한 달씩 전부 다시 받는다.

    Args:
        state: 현재 상태 dict.
        today: 오늘.
        backfill_from: 지난 기간을 다시 받을 때의 시작일(아니면 None).

    Returns:
        ``(달 첫날, 달 말일)`` 목록(할 일이 없으면 빈 목록).
    """
    month_start, month_end = last_month_bounds(today)
    if backfill_from is not None:
        months: list[tuple[date, date]] = []
        cursor = backfill_from.replace(day=1)
        while cursor <= month_start:
            _, cursor_end = last_month_bounds(cursor + timedelta(days=32))
            months.append((cursor, min(cursor_end, month_end)))
            cursor = cursor_end + timedelta(days=1)
        return months
    if today.day < VAT_FINAL_DAY:
        return []
    if str(state.get("vat_final_month") or "") == month_start.strftime("%Y-%m"):
        return []
    return [(month_start, month_end)]


def sync_settle_daily(ctx: SyncContext, start: date, end: date) -> None:
    """일별 정산을 기간으로 받아 ``settle_expect_date`` 날짜마다 옛 줄을 새 줄로 바꾼다.

    응답에 없는 날짜의 줄도 지운다. 그래야 네이버에서 줄이 통째로 사라진 소급 변경을 놓치지 않는다.
    """
    elements: list[dict] = []
    for win_start, win_end in split_windows(start, end, DAILY_RANGE_MAX_DAYS):
        elements.extend(fetch_pages(
            ctx, "settle/daily",
            lambda page, a=win_start, b=win_end: ctx.client.get_settle_daily(a, b, page=page)))
    grouped: dict[date, list[dict]] = {}
    for element in elements:
        row = build_row(element, DAILY_FIELDS)
        axis = row.get("settle_expect_date")
        if axis is None:
            ctx.stats["skipped_no_axis"] += 1
            continue
        grouped.setdefault(axis, []).append(row)
    ctx.note_rows("naver_settle_daily", sum(len(v) for v in grouped.values()))
    ctx.note_coverage("settle/daily", end)
    if ctx.dry_run:
        return
    for day in sorted(set(iter_days(start, end)) | set(grouped)):
        if ctx.skip_day(day):
            continue
        ctx.note_retro(replace_partition(
            ctx.session, NaverSettleDaily, channel=ctx.channel,
            axis_column=NaverSettleDaily.settle_expect_date, axis_value=day,
            rows=grouped.get(day, []), run_id=ctx.run_id, now=ctx.now))
        ctx.stats["partitions"] += 1


def sync_settle_case(ctx: SyncContext, day: date) -> None:
    """건별 정산 하루치를 받아 우리 주문과 잇고, ``search_date`` 가 그날인 옛 줄을 새 줄로 바꾼다."""
    elements = fetch_pages(
        ctx, "settle/case",
        lambda page: ctx.client.get_settle_cases(day, page=page))
    rows = [build_row(element, CASE_FIELDS) for element in elements]
    for row in rows:
        row["search_date"] = day
        row["period_type"] = DEFAULT_SETTLE_PERIOD_TYPE
    ctx.note_rows("naver_settle_case", len(rows))
    ctx.note_coverage("settle/case", day)
    if ctx.dry_run:
        return
    apply_matching(ctx.session, rows, channel=ctx.channel)
    ctx.note_retro(replace_partition(
        ctx.session, NaverSettleCase, channel=ctx.channel,
        axis_column=NaverSettleCase.search_date, axis_value=day,
        rows=rows, run_id=ctx.run_id, now=ctx.now))
    ctx.stats["partitions"] += 1


def sync_settle_commission(ctx: SyncContext, day: date) -> None:
    """수수료 상세 하루치를 받아 ``search_date`` 가 그날인 옛 줄을 새 줄로 바꾼다."""
    elements = fetch_pages(
        ctx, "settle/commission-details",
        lambda page: ctx.client.get_settle_commission_details(day, page=page))
    rows = [build_row(element, COMMISSION_FIELDS) for element in elements]
    for row in rows:
        row["search_date"] = day
        row["period_type"] = DEFAULT_SETTLE_PERIOD_TYPE
    ctx.note_rows("naver_settle_commission", len(rows))
    ctx.note_coverage("settle/commission-details", day)
    if ctx.dry_run:
        return
    ctx.note_retro(replace_partition(
        ctx.session, NaverSettleCommission, channel=ctx.channel,
        axis_column=NaverSettleCommission.search_date, axis_value=day,
        rows=rows, run_id=ctx.run_id, now=ctx.now))
    ctx.stats["partitions"] += 1


def sync_vat_month(ctx: SyncContext, month_start: date, month_end: date) -> None:
    """부가세 한 달치를 일별 · 건별로 받아 ``settle_basis_date`` 날짜마다 옛 줄을 새 줄로 바꾼다.

    지난달 말일까지만 조회되므로 여기서 받는 값은 모두 확정된 값이다. 그래서 일별 줄에
    ``is_final=True`` 를 적는다.
    """
    for endpoint, fetch, model, fields in (
        ("vat/daily", ctx.client.get_vat_daily, NaverVatDaily, VAT_DAILY_FIELDS),
        ("vat/case", ctx.client.get_vat_cases, NaverVatCase, VAT_CASE_FIELDS),
    ):
        elements = fetch_pages(
            ctx, endpoint,
            lambda page, _fetch=fetch: _fetch(month_start, month_end, page=page))
        grouped: dict[date, list[dict]] = {}
        for element in elements:
            row = build_row(element, fields)
            axis = row.get("settle_basis_date")
            if axis is None:
                ctx.stats["skipped_no_axis"] += 1
                continue
            if model is NaverVatDaily:
                row["is_final"] = True
            grouped.setdefault(axis, []).append(row)
        ctx.note_rows(model.__tablename__, sum(len(v) for v in grouped.values()))
        ctx.note_coverage(endpoint, month_end)
        if ctx.dry_run:
            continue
        for day in sorted(set(iter_days(month_start, month_end)) | set(grouped)):
            ctx.note_retro(replace_partition(
                ctx.session, model, channel=ctx.channel,
                axis_column=model.settle_basis_date, axis_value=day,
                rows=grouped.get(day, []), run_id=ctx.run_id, now=ctx.now))
            ctx.stats["partitions"] += 1
