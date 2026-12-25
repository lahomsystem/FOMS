"""목록에 필요한 칸만 골라 읽는 SQL 을 만든다."""

from __future__ import annotations

import re
from typing import Any, Optional

from sqlalchemy import case, cast, func, literal_column, select, true
from sqlalchemy.dialects.postgresql import JSON as PG_JSON, JSONB
from sqlalchemy.sql.util import ClauseAdapter

from foms.areas.naver.service.claim_blocks import CLAIM_BLOCK_KEYS, RETURN_BLOCK_KEYS
from foms.services.common.jsonb_projection import (
    json_object_absent as _json_object_absent,
    jsonb_key_order as _jsonb_key_order,
    supports_sql_projection,
)
from models import ExternalOrderLink

#: 상품주문(``productOrder``)에서 남기는 칸. 값은 통째로 싣는다.
LIST_PRODUCT_ORDER_KEYS = (
    "productOrderId", "productName", "productOption", "productClass", "productOrderStatus",
    "quantity", "totalPaymentAmount", "unitPrice", "optionPrice", "productDiscountAmount",
    "expectedSettlementAmount", "appliedCoupons", "appliedCardPromotion",
    "claimStatus", "claimType", "placeOrderStatus", "placeOrderDate", "shippingDueDate",
    "shippingAddress", "delivery", "holdbackStatus", "claimDeliveryFeePayMethod",
)

#: 주문(``order``)에서 남기는 칸.
LIST_ORDER_KEYS = (
    "orderId", "orderDate", "paymentDate", "paymentMeans", "payLocationType", "claimStatus",
    "placeOrderStatus", "delivery", "holdbackStatus", "claimDeliveryFeePayMethod",
)

#: 맨 위에서 통째로 남기는 덩이. 클레임 덩이는 읽는 쪽(``claim_blocks``)의 이름표에서 만들어 빠지지 않게 한다.
LIST_ROOT_WHOLE_KEYS = tuple(dict.fromkeys(
    ("delivery", "shippingAddress")
    + tuple(CLAIM_BLOCK_KEYS) + tuple(RETURN_BLOCK_KEYS)
    + ("currentClaim", "beforeClaim")))

#: 원본에서 남길 칸의 나무. 값이 ``None`` 이면 통째로, dict 면 그 칸들만 남긴다.
#: 맨 위에도 상품주문 칸을 둔다. ``productOrder`` 없이 평평하게 온 원본은 맨 위를 상품주문으로 읽고,
#: ``is_purchase_decided`` 는 늘 맨 위의 ``productOrderStatus`` 도 보기 때문이다.
LIST_SNAPSHOT_SPEC: dict[str, Any] = {
    **dict.fromkeys(LIST_PRODUCT_ORDER_KEYS),
    **dict.fromkeys(LIST_ROOT_WHOLE_KEYS),
    "productOrder": dict.fromkeys(LIST_PRODUCT_ORDER_KEYS),
    "order": dict.fromkeys(LIST_ORDER_KEYS),
}

#: 목록의 연결 줄에 싣는 칸. 맨 끝에 줄인 원본이 붙는다.
#: ``product_order_status`` 가 빠지면 ``is_purchase_decided`` 가 오류 없이 원본 값으로 답하므로 꼭 싣는다.
LIST_COLUMNS = (
    ExternalOrderLink.id,
    ExternalOrderLink.external_id,
    ExternalOrderLink.external_order_no,
    ExternalOrderLink.order_id,
    ExternalOrderLink.sync_status,
    ExternalOrderLink.place_order_status,
    ExternalOrderLink.relation,
    ExternalOrderLink.group_key,
    ExternalOrderLink.created_at,
    ExternalOrderLink.triage_state,
    ExternalOrderLink.reviewed_at,
    ExternalOrderLink.product_order_status,
)

#: :class:`ListLink` 의 칸 이름. ``LIST_COLUMNS`` 다음에 줄인 원본이 온다.
_LIST_FIELDS = tuple(column.key for column in LIST_COLUMNS) + ("raw_snapshot",)
_KEY_PATTERN = re.compile(r"^[A-Za-z]+$")


class ListLink:
    """처리 목록이 쓰는 읽기 전용 연결 줄. ``raw_snapshot`` 에는 목록에 필요한 칸만 담은 문서가 들어간다.

    ORM 객체로 만들지 않는 까닭은 같은 요청에서 통째로 읽은 연결 줄과 섞이지 않게 하려는 것이다.
    """

    __slots__ = _LIST_FIELDS

    def __init__(self, *values: Any):
        # 물려받은 클래스는 자기 ``__slots__`` 가 비어 있을 수 있어 모듈 상수를 쓴다.
        for name, value in zip(_LIST_FIELDS, values, strict=True):
            setattr(self, name, value)


def project_list_snapshot(raw: Any, spec: Optional[dict[str, Any]] = None) -> Any:
    """원본에서 :data:`LIST_SNAPSHOT_SPEC` 의 칸만 남긴다. SQL 로 줄인 결과의 기준이 되는 함수다.

    SQL 로 줄일 수 없는 DB(SQLite · PostgreSQL 16 미만)에서는 이 함수가 줄인다.

    Args:
        raw: 원본. dict 가 아니면 그대로 돌려준다.
        spec: 남길 칸의 나무. 안 주면 :data:`LIST_SNAPSHOT_SPEC`.

    Returns:
        남길 칸만 담은 새 dict. 칸 차례는 원본과 같다.
    """
    return _project(raw, LIST_SNAPSHOT_SPEC if spec is None else spec)


def _project(value: Any, spec: Optional[dict[str, Any]]) -> Any:
    """나무를 따라 내려가며 줄인다. ``spec`` 이 None 이면 통째로 남긴다."""
    if spec is None or not isinstance(value, dict):
        return value
    return {key: _project(item, spec[key]) for key, item in value.items() if key in spec}


def _pick(doc: Any, spec: dict[str, Any], prepared: Optional[dict[str, Any]] = None) -> Any:
    """``doc`` 에서 ``spec`` 의 칸만 담은 json 객체 식을 만든다.

    Args:
        doc: jsonb 식. dict 인지는 부르는 쪽이 확인한다.
        spec: 남길 칸의 나무.
        prepared: 미리 꺼내 둔 하위 문서. 칸마다 다시 꺼내면 그만큼 되풀이해 복사한다.

    Returns:
        ``JSON_OBJECT`` 식.
    """
    entries: list[Any] = []
    for key in sorted(spec, key=_jsonb_key_order):
        if not _KEY_PATTERN.match(key):
            raise ValueError(f"투영 키는 영문자만 허용한다: {key!r}")
        value = (prepared or {}).get(key)
        if value is None:
            value = doc[key]
        sub = spec[key]
        if sub is not None:
            value = case((func.jsonb_typeof(value) == "object", _pick(value, sub)),
                         else_=cast(value, PG_JSON))
        entries += [literal_column(f"'{key}'"), value]
    return _json_object_absent(*entries)


def list_snapshot_statement(criteria: tuple, order_by: Optional[tuple] = None,
                            limit: Optional[int] = None) -> Any:
    """목록에 보여 줄 연결 줄과 줄인 원본을 읽는 PostgreSQL 문장.

    줄이는 식이 원본을 수십 번 읽으므로 :func:`fenced_snapshot_source` 로 원본을 한 번만 푼다. ``productOrder`` 와 ``order`` 도
    LATERAL 에서 한 번만 꺼낸다.

    Args:
        criteria: WHERE 조건.
        order_by: 정렬식. 안쪽 차례는 바깥까지 이어지지 않아 바깥에서도 같은 식으로 정렬한다.
        limit: 읽을 줄 수의 상한.

    Returns:
        ``LIST_COLUMNS`` 의 칸과 ``raw_snapshot``(줄인 원본)을 내는 select.
    """
    inner, outer_order = fenced_snapshot_source(LIST_COLUMNS, criteria, order_by, limit,
                                                name="wb_list_src")
    parts = (select(inner.c.r["productOrder"].label("po"), inner.c.r["order"].label("o"))
             .correlate(inner).offset(0).lateral("wb_list_parts"))
    root = _pick(inner.c.r, LIST_SNAPSHOT_SPEC,
                 prepared={"productOrder": parts.c.po, "order": parts.c.o})
    document = case((func.jsonb_typeof(inner.c.r) == "object", root),
                    else_=cast(inner.c.r, PG_JSON))
    statement = (select(*[inner.c[column.key] for column in LIST_COLUMNS],
                        document.label("raw_snapshot"))
                 .select_from(inner.join(parts, true())))
    if outer_order:
        statement = statement.order_by(*outer_order)
    return statement


def fenced_snapshot_source(columns: tuple, criteria: tuple, order_by: Optional[tuple] = None,
                           limit: Optional[int] = None, *, name: str) -> tuple[Any, tuple]:
    """원본을 줄마다 한 번만 푸는 안쪽 조회와, 그 바깥에서 쓸 정렬식을 만든다.

    압축해 따로 저장된 원본(TOAST)은 식에서 읽을 때마다 다시 풀린다. ``raw_snapshot #> '{}'`` 가 풀린 사본을 만들고,
    ``OFFSET 0`` 이 PostgreSQL 이 안쪽 조회를 바깥에 합치지 못하게 막는다.

    Args:
        columns: 함께 읽을 칸. 정렬식이 쓰는 칸도 들어 있어야 한다.
        criteria: WHERE 조건.
        order_by: 정렬식. 안쪽은 상한까지 자르는 데, 바깥은 결과를 차례대로 내는 데 쓴다.
        limit: 읽을 줄 수의 상한.
        name: 안쪽 조회의 이름.

    Returns:
        ``(안쪽 조회, 바깥에서 쓸 정렬식 튜플)``. 안쪽 조회에서 풀린 원본은 ``r`` 이다.
    """
    detoasted = ExternalOrderLink.raw_snapshot.op("#>", return_type=JSONB)(
        literal_column("'{}'::text[]"))
    inner = select(*columns, detoasted.label("r")).where(*criteria)
    if order_by:
        inner = inner.order_by(*order_by)
    inner = inner.limit(limit).offset(0).subquery(name)
    adapter = ClauseAdapter(inner)
    outer_order = tuple(adapter.traverse(expr) for expr in order_by) if order_by else ()
    return inner, outer_order


def thin_snapshot_statement(columns: tuple, build_document: Any, criteria: tuple,
                            order_by: Optional[tuple] = None,
                            limit: Optional[int] = None) -> Any:
    """상태만 가리는 얇은 연결 줄과 줄인 원본을 읽는 PostgreSQL 문장.

    줄이는 식이 원본을 스무 번 넘게 읽으므로 :func:`fenced_snapshot_source` 로 원본을 한 번만 푼다.

    Args:
        columns: 읽을 칸.
        build_document: 원본 식을 받아 줄인 원본의 식을 주는 함수.
        criteria: WHERE 조건.
        order_by: 정렬식.
        limit: 읽을 줄 수의 상한.

    Returns:
        ``columns`` 의 칸과 ``raw_snapshot``(줄인 원본)을 내는 select.
    """
    inner, outer_order = fenced_snapshot_source(columns, criteria, order_by, limit,
                                                name="wb_thin_src")
    statement = select(*[inner.c[column.key] for column in columns],
                       build_document(inner.c.r).label("raw_snapshot"))
    if outer_order:
        statement = statement.order_by(*outer_order)
    return statement


def fetch_list_links(db: Any, *criteria: Any, order_by: Optional[tuple] = None,
                     limit: Optional[int] = None) -> list[ListLink]:
    """처리 목록에 쓸 연결 줄을 읽는다. 원본은 목록에 필요한 칸만 담는다.

    Args:
        db: DB 세션.
        *criteria: WHERE 조건.
        order_by: 정렬식 튜플.
        limit: 읽을 줄 수의 상한.

    Returns:
        :class:`ListLink` 목록.
    """
    if supports_sql_projection(db):
        rows = db.execute(list_snapshot_statement(criteria, order_by, limit)).all()
        return [ListLink(*row) for row in rows]
    query = db.query(*LIST_COLUMNS, ExternalOrderLink.raw_snapshot).filter(*criteria)
    if order_by:
        query = query.order_by(*order_by)
    if limit is not None:
        query = query.limit(limit)
    return [ListLink(*row[:-1], project_list_snapshot(row[-1])) for row in query.all()]
