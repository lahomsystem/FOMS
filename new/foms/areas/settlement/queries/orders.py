"""정산이 셈하는 주문을 읽는다. 주문 문서(`structured_data`)는 셈에 쓰는 자리만 남겨 가져온다.

정산은 기간과 상관없이 주문을 모두 읽는다. 문서를 통째로 실으면 느려서, PostgreSQL 이 필요한
자리만 골라 보내게 한다. 남긴 자리는 원본과 똑같아야 돈 셈이 달라지지 않는다.

- 원본에 없는 키는 만들지 않는다. "없음"과 `null` 은 예약금 셈에서 다르다.
- 묶음이나 목록이 있어야 할 자리에 다른 값이 있으면 그대로 둔다.
- 목록은 개수와 차례를 그대로 두고 안쪽만 줄인다. 품목이 하나도 없는 주문은 "금액을 모름"이다.
"""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any

from sqlalchemy import Select, case, cast, column, func, literal_column, select
from sqlalchemy.dialects.postgresql import JSON as PG_JSON
from sqlalchemy.dialects.postgresql import JSONB, aggregate_order_by
from sqlalchemy.orm import Session, scoped_session

from foms.areas.settlement.schemas import DocSpec
from foms.services.common.jsonb_projection import (
    json_object_absent,
    jsonb_key_order,
    supports_sql_projection,
)
from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.orders.erp_policy_constants import ORDER_SETTLEMENT_ALERT_TARGET_STATUSES
from models import ExternalOrderLink, Order

__all__ = [
    "ARRAY_ITEMS",
    "DEFAULT_CHANNEL",
    "SETTLEMENT_DOC_SPEC",
    "channel_map",
    "fetch_order_rows",
    "for_partner",
    "list_order_filters",
    "live_order_filters",
    "order_rows_statement",
    "trim_doc",
]

#: 바깥 판매 채널과 이어지지 않은 주문의 채널 이름.
DEFAULT_CHANNEL = "일반"

#: 목록 자리의 표시. `{ARRAY_ITEMS: 원소에서 남길 자리}` 로 적는다.
ARRAY_ITEMS = "[]"

#: 키는 SQL 에 글자 그대로 들어가므로 영문자와 밑줄만 받는다.
_KEY_PATTERN = re.compile(r"^[A-Za-z_]+$")

#: 정산 요약과 실무 목록이 읽는 자리. 값이 `None` 이면 그 자리를 통째로 남긴다.
SETTLEMENT_DOC_SPEC: DocSpec = {
    "items": {ARRAY_ITEMS: {"price": None}},
    "totals": None,
    "parties": {"manager": {"name": None}, "customer": {"name": None}, "orderer": {"name": None}},
    "payment": None,
    "payments": None,
    "schedule": {"construction": {"date": None}},
    "shipment": {"as_billing": None},
    "settlement": None,
}


def for_partner(filters: tuple[Any, ...], partner_org: str) -> tuple[Any, ...]:
    """협력사를 골랐으면 그 협력사 주문만 남기는 조건을 맨 뒤에 붙인다."""
    return (*filters, partner_order_clause(partner_org)) if partner_org else filters


def live_order_filters(partner_org: str = "") -> tuple[Any, ...]:
    """지우지 않은 ERP 주문 전부. 정산 요약은 이것으로 읽고, 시공을 마친 주문은 읽은 뒤에 고른다.

    아직 시공하지 않은 주문도 예상 매출에 들어가기 때문이다.

    `Order.dashboard_active_filter()` 를 쓰면 완료하고 60일이 지난 주문이 빠져 지난달 매출이 사라진다.
    """
    return for_partner((Order.active_filter(), Order.is_erp_order.is_(True)), partner_org)


def list_order_filters(partner_org: str = "") -> tuple[Any, ...]:
    """정산 실무 목록이 보는 주문. 시공 완료 · AS 접수 · AS 완료 주문만이다."""
    settled = Order.status.in_(ORDER_SETTLEMENT_ALERT_TARGET_STATUSES)
    return for_partner((*live_order_filters(), settled), partner_org)


def trim_doc(raw: Any, spec: DocSpec | None = None) -> Any:
    """주문 문서에서 `spec` 에 적힌 자리만 남긴다. `spec` 을 안 주면 `SETTLEMENT_DOC_SPEC` 을 쓴다.

    SQL 로 줄이지 못하는 DB(SQLite · PostgreSQL 16 미만)에서 쓴다. SQL 이 줄인 결과도 이 함수와 같아야 한다.
    """
    return _trim(raw, SETTLEMENT_DOC_SPEC if spec is None else spec)


def _trim(value: Any, spec: DocSpec | None) -> Any:
    if spec is None:
        return value
    if ARRAY_ITEMS in spec:
        if not isinstance(value, list):
            return value
        return [_trim(item, spec[ARRAY_ITEMS]) for item in value]
    if not isinstance(value, dict):
        return value
    return {key: _trim(item, spec[key]) for key, item in value.items() if key in spec}


def _trim_sql(doc: Any, spec: DocSpec | None) -> Any:
    """`_trim` 과 같은 일을 하는 SQL 식. 원본에 없는 키는 NULL 이 되어 바깥에서 빠진다.

    Raises:
        ValueError: 남길 키에 영문자와 밑줄이 아닌 글자가 있다.
    """
    if spec is None:
        return doc
    if ARRAY_ITEMS in spec:
        elements = func.jsonb_array_elements(doc).table_valued(
            column("value", JSONB), with_ordinality="ord").render_derived(name="settle_el")
        reduced = select(func.json_agg(aggregate_order_by(
            _trim_sql(elements.c.value, spec[ARRAY_ITEMS]), elements.c.ord))).scalar_subquery()
        # json_agg 는 빈 목록에 NULL 을 주므로 '[]' 로 되돌린다.
        return case((func.jsonb_typeof(doc) == "array",
                     func.coalesce(reduced, cast(literal_column("'[]'"), PG_JSON))),
                    else_=cast(doc, PG_JSON))
    entries: list[Any] = []
    for key in sorted(spec, key=jsonb_key_order):
        if not _KEY_PATTERN.match(key):
            raise ValueError(f"투영 키는 영문자·밑줄만 허용한다: {key!r}")
        entries += [literal_column(f"'{key}'"), _trim_sql(doc[key], spec[key])]
    # 남길 키가 없으면 JSON_OBJECT 가 문법 오류를 내므로 빈 묶음을 바로 적는다.
    picked = json_object_absent(*entries) if entries else cast(literal_column("'{}'"), PG_JSON)
    return case((func.jsonb_typeof(doc) == "object", picked), else_=cast(doc, PG_JSON))


def order_rows_statement(
    columns: tuple[Any, ...], criteria: tuple[Any, ...], spec: DocSpec | None = None
) -> Select[Any]:
    """`columns` 와 줄인 문서를 읽는 PostgreSQL 문장.

    PostgreSQL 은 큰 문서를 쓸 때마다 압축을 다시 푼다. 안쪽 조회가 `#> '{}'` 로 한 번만 풀고,
    `OFFSET 0` 이 안쪽 조회와 바깥 조회를 합치지 못하게 막는다.
    """
    unpacked = Order.structured_data.op("#>", return_type=JSONB)(literal_column("'{}'::text[]"))
    inner = (select(*columns, unpacked.label("sd")).where(*criteria)
             .offset(0).subquery("settle_src"))
    document = _trim_sql(inner.c.sd, SETTLEMENT_DOC_SPEC if spec is None else spec)
    return select(*[inner.c[col.key] for col in columns], document.label("structured_data"))


def fetch_order_rows(
    db: Session | scoped_session,
    columns: tuple[Any, ...],
    criteria: tuple[Any, ...],
    spec: DocSpec | None = None,
) -> list[Any]:
    """조건에 맞는 주문을 읽는다. 차례는 정해져 있지 않다.

    Args:
        db: DB 세션.
        columns: 함께 읽을 `Order` 칸. 돌려주는 줄에서 같은 이름으로 읽는다.
        criteria: 주문을 고르는 조건.
        spec: 문서에서 남길 자리. 안 주면 `SETTLEMENT_DOC_SPEC` 이다.

    Returns:
        `columns` 의 값과 줄인 `structured_data` 가 든 줄.
    """
    if supports_sql_projection(db):
        return list(db.execute(order_rows_statement(columns, criteria, spec)).all())
    rows = db.query(*columns, Order.structured_data).filter(*criteria).all()
    keys = [col.key for col in columns]
    return [
        SimpleNamespace(**dict(zip(keys, row[:-1], strict=True)), structured_data=trim_doc(row[-1], spec))
        for row in rows
    ]


def channel_map(db: Session | scoped_session, criteria: tuple[Any, ...]) -> dict[int, str]:
    """주문이 들어온 바깥 판매 채널. 바깥 채널과 이어지지 않은 주문은 들어 있지 않다.

    한 주문에 연결이 여럿이면 먼저 만든 것을 쓴다. 주문을 읽는 조회에 합치지 않고 따로 읽는 까닭은,
    합치면 연결 수만큼 줄이 늘어 매출을 겹쳐 세기 때문이다.
    """
    links = (
        db.query(ExternalOrderLink.order_id, ExternalOrderLink.channel)
        .join(Order, ExternalOrderLink.order_id == Order.id)
        .filter(*criteria)
        .order_by(ExternalOrderLink.id.asc())
        .all()
    )
    channels: dict[int, str] = {}
    for order_id, channel in links:
        if order_id is not None:
            channels.setdefault(int(order_id), str(channel or "").strip() or DEFAULT_CHANNEL)
    return channels
