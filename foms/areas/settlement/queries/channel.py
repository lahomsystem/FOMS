"""네이버 정산 표에서 화면이 쓸 행과 합계를 읽는다. 셈은 하지 않는다."""

from __future__ import annotations

import datetime
from collections.abc import Sequence
from typing import Any, NamedTuple

from sqlalchemy import ColumnElement, Row, case, func, select
from sqlalchemy.orm import Session, scoped_session

from foms.services.integrations.naver_commerce.settle_enums import NEGATIVE_SETTLE_TYPES
from models import (
    NaverSettleCase,
    NaverSettleCommission,
    NaverSettleDaily,
    NaverSettleSyncRun,
    NaverVatDaily,
    Order,
)

__all__ = [
    "Span",
    "case_scope",
    "commission_scope",
    "last_started_run",
    "read_case_groups",
    "read_commission_types",
    "read_daily_rows",
    "read_holdback_sums",
    "read_interlock_cap",
    "read_interlock_charged",
    "read_matched_orders",
    "read_order_docs",
    "read_order_settlements",
    "read_unmatched_rows",
    "read_vat_days",
]


class Span(NamedTuple):
    """어느 채널의 어느 날부터 어느 날까지인지. 끝나는 날도 들어간다."""

    channel: str
    date_from: datetime.date
    date_to: datetime.date


def _case_day() -> ColumnElement[Any]:
    """건별 정산의 날짜. 정산 예정일이 아직 없으면 조회일을 쓴다."""
    return func.coalesce(NaverSettleCase.settle_expect_date, NaverSettleCase.search_date)


def case_scope(
    channel: str, date_from: datetime.date, date_to: datetime.date
) -> tuple[ColumnElement[bool], ...]:
    """건별 정산을 기간으로 거르는 조건. 예정일이 없는 행도 조회일로 걸리게 한다."""
    day = _case_day()
    return NaverSettleCase.channel == channel, day >= date_from, day <= date_to


def commission_scope(
    channel: str, date_from: datetime.date, date_to: datetime.date
) -> tuple[ColumnElement[bool], ...]:
    """수수료 상세를 기간으로 거르는 조건. 예정일이 없으면 조회일로 본다."""
    table = NaverSettleCommission
    day = func.coalesce(table.settle_expect_date, table.search_date)
    return table.channel == channel, day >= date_from, day <= date_to


def last_started_run(db: Session | scoped_session, channel: str) -> NaverSettleSyncRun | None:
    """시작 시각이 가장 늦은 동기화 실행. 한 번도 돌지 않았으면 None 이다.

    진행 상황을 보는 `queries.sync.latest_run` 은 번호가 가장 큰 실행을 고르므로 둘은 다를 수 있다.
    """
    runs = select(NaverSettleSyncRun).where(NaverSettleSyncRun.channel == channel)
    newest_first = runs.order_by(NaverSettleSyncRun.started_at.desc(), NaverSettleSyncRun.id.desc())
    return db.scalars(newest_first.limit(1)).first()


def read_daily_rows(db: Session | scoped_session, span: Span) -> Sequence[NaverSettleDaily]:
    """정산 예정일이 기간 안에 드는 일별 정산 행을 예정일 차례로 읽는다."""
    table = NaverSettleDaily
    rows = select(table).where(
        table.channel == span.channel,
        table.settle_expect_date >= span.date_from,
        table.settle_expect_date <= span.date_to,
    )
    return db.scalars(rows.order_by(table.settle_expect_date.asc(), table.id.asc())).all()


def _signed_sum(column: Any, wanted: ColumnElement[bool]) -> ColumnElement[Any]:
    """조건에 맞는 값만 더한 합. 하나도 없으면 0 이다."""
    return func.coalesce(func.sum(case((wanted, column), else_=0)), 0)


def read_holdback_sums(db: Session | scoped_session, channel: str) -> Row[Any]:
    """받아 둔 모든 날의 보류 합계를 읽는다. 조회 기간과는 상관없다.

    Returns:
        (잡힌 지급 보류, 풀린 지급 보류, 잡힌 한도 보류, 풀린 한도 보류, 첫 예정일, 끝 예정일).
        잡힌 금액은 음수, 풀린 금액은 양수다.
    """
    hold = NaverSettleDaily.pay_holdback_amount
    limit = NaverSettleDaily.settlement_limit_amount
    expect = NaverSettleDaily.settle_expect_date
    sums = select(
        _signed_sum(hold, hold < 0),
        _signed_sum(hold, hold > 0),
        _signed_sum(limit, limit < 0),
        _signed_sum(limit, limit > 0),
        func.min(expect),
        func.max(expect),
    )
    return db.execute(sums.where(NaverSettleDaily.channel == channel)).one()


def _aging_bucket(today: datetime.date) -> ColumnElement[str]:
    """정산 예정일이 오늘에서 얼마나 지났는지 다섯 갈래로 나눈다.

    날짜를 빼지 않고 기준일과 견주기만 해서 PostgreSQL 과 SQLite 에서 똑같이 돈다.
    """
    day = _case_day()
    ago = {days: today - datetime.timedelta(days=days) for days in (30, 60, 90)}
    return case(
        (day > today, "future"),
        (day > ago[30], "lt30"),
        (day > ago[60], "d30_59"),
        (day > ago[90], "d60_89"),
        else_="d90_plus",
    )


def read_case_groups(
    db: Session | scoped_session, span: Span, today: datetime.date
) -> Sequence[Row[Any]]:
    """건별 정산을 주문 연결 상태로 묶어 건수와 금액 합을 읽는다.

    Returns:
        (연결 상태, 수집 링크가 있는지, 정산이 끝났는지, 지난 기간, 건수, 결제 정산액 합,
        정산 예정액 합) 목록.
    """
    keys = (
        NaverSettleCase.match_status,
        NaverSettleCase.link_id.isnot(None),
        NaverSettleCase.settle_complete_date.isnot(None),
        _aging_bucket(today),
    )
    groups = select(
        *keys,
        func.count(NaverSettleCase.id),
        func.sum(NaverSettleCase.pay_settle_amount),
        func.sum(NaverSettleCase.settle_expect_amount),
    )
    return db.execute(groups.where(*case_scope(*span)).group_by(*keys)).all()


def read_unmatched_rows(
    db: Session | scoped_session, span: Span, *, linked: bool, limit: int
) -> Sequence[NaverSettleCase]:
    """우리 주문과 이어지지 않은 정산 행을 예정일이 늦은 것부터 읽는다.

    Args:
        db: DB 세션.
        span: 채널과 기간.
        linked: True 면 수집된 주문만, False 면 아직 수집되지 않은 주문만 읽는다.
        limit: 많아야 몇 행까지 읽을지.
    """
    link = NaverSettleCase.link_id
    rows = select(NaverSettleCase).where(
        *case_scope(*span),
        NaverSettleCase.match_status == "UNMATCHED",
        link.isnot(None) if linked else link.is_(None),
    )
    newest_first = (NaverSettleCase.settle_expect_date.desc(), NaverSettleCase.id.desc())
    return db.scalars(rows.order_by(*newest_first).limit(limit)).all()


def read_matched_orders(db: Session | scoped_session, span: Span) -> Sequence[Row[Any]]:
    """기간 안에 정산이 있는 주문마다 그 주문의 정산 행을 모두 묶는다.

    한 주문의 정산과 취소는 날짜가 달라 기간을 넘나든다. 기간 안의 행만 더하면 출고가와
    견줄 수 없으므로 주문은 기간으로 고르고, 금액은 그 주문의 모든 행에서 더한다.

    Returns:
        (주문 번호, 결제 정산액 합, 행 수, 취소 행 수, 가장 늦은 날짜) 목록.
    """
    table = NaverSettleCase
    order_ids = select(table.foms_order_id).where(
        *case_scope(*span), table.match_status == "MATCHED", table.foms_order_id.isnot(None)
    )
    # 묶음(frozenset)은 도는 차례가 켤 때마다 달라서, 같은 SQL 이 나가도록 줄을 세운다.
    cancelled = case((table.settle_type.in_(sorted(NEGATIVE_SETTLE_TYPES)), 1), else_=0)
    groups = select(
        table.foms_order_id,
        func.sum(table.pay_settle_amount),
        func.count(table.id),
        func.sum(cancelled),
        func.max(_case_day()),
    ).where(table.channel == span.channel, table.foms_order_id.in_(order_ids))
    return db.execute(groups.group_by(table.foms_order_id)).all()


def read_order_docs(db: Session | scoped_session, order_ids: Sequence[int]) -> Sequence[Row[Any]]:
    """주문들의 (번호, 주문 문서)를 읽는다. 지운 주문도 들어가고, 번호가 없으면 읽지 않는다."""
    if not order_ids:
        return []
    return db.execute(
        select(Order.id, Order.structured_data).where(Order.id.in_(order_ids))
    ).all()


def read_order_settlements(
    db: Session | scoped_session, channel: str, order_ids: Sequence[int]
) -> Sequence[Row[Any]]:
    """주문마다 붙은 정산 행을 기간과 상관없이 모두 묶는다. 번호가 없으면 읽지 않는다.

    Returns:
        (주문 번호, 가장 늦은 완료일, 가장 이른 예정일, 정산 예정액 합, 결제 정산액 합) 목록.
        정산 행이 없는 주문은 빠진다.
    """
    if not order_ids:
        return []
    table = NaverSettleCase
    groups = select(
        table.foms_order_id,
        func.max(table.settle_complete_date),
        func.min(table.settle_expect_date),
        func.sum(table.settle_expect_amount),
        func.sum(table.pay_settle_amount),
    ).where(table.channel == channel, table.foms_order_id.in_(order_ids))
    return db.execute(groups.group_by(table.foms_order_id)).all()


def read_commission_types(db: Session | scoped_session, span: Span) -> Sequence[Row[Any]]:
    """수수료 종류마다 (종류, 금액 합)을 읽는다."""
    kind = NaverSettleCommission.commission_type
    sums = select(kind, func.sum(NaverSettleCommission.commission_amount))
    return db.execute(sums.where(*commission_scope(*span)).group_by(kind)).all()


def read_interlock_charged(db: Session | scoped_session, span: Span) -> Any:
    """건별 정산에 적힌 매출 연동 수수료의 합. 행이 없으면 None 이다."""
    charged = func.sum(NaverSettleCase.selling_interlock_commission_amount)
    return db.scalar(select(charged).where(*case_scope(*span)))


def read_interlock_cap(db: Session | scoped_session, span: Span) -> Any:
    """수수료 상세에 적힌 매출 연동 수수료 상한의 합. 상한이 적힌 행이 없으면 None 이다."""
    cap = NaverSettleCommission.maximum_selling_interlock_commission_amount
    return db.scalar(select(func.sum(cap)).where(*commission_scope(*span), cap.isnot(None)))


def read_vat_days(db: Session | scoped_session, span: Span) -> Sequence[NaverVatDaily]:
    """정산 기준일이 기간 안에 드는 부가세 일별 행을 날짜 차례로 읽는다."""
    table = NaverVatDaily
    rows = select(table).where(
        table.channel == span.channel,
        table.settle_basis_date >= span.date_from,
        table.settle_basis_date <= span.date_to,
    )
    return db.scalars(rows.order_by(table.settle_basis_date.asc())).all()
