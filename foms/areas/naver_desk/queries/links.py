"""워크벤치가 쓰는 연결 줄을 얇게 읽는다."""

from __future__ import annotations

from sqlalchemy import func

from foms.areas.naver.service.claim_blocks import CLAIM_BLOCK_KEYS, RETURN_BLOCK_KEYS
from foms.areas.naver_desk.queries.list_snapshot import fetch_list_links, thin_snapshot_statement
from models import ExternalOrderLink, Order


class _ThinLink:
    """상태를 가릴 때만 쓰는 얇은 연결 줄. ``raw_snapshot`` 에는 원본 대신 줄인 문서가 들어간다.

    메뉴 배지가 모든 화면에서 이 줄을 읽으므로 원본을 통째로 싣지 않는다. ORM 객체로 만들지 않는 까닭은 같은 요청에서 통째로
    읽어 둔 연결 줄과 섞이지 않게 하려는 것이다. 읽는 함수들이 그대로 받도록 칸 이름은 ``ExternalOrderLink`` 와 같다.
    """

    __slots__ = ("id", "external_id", "external_order_no", "order_id", "sync_status",
                 "place_order_status", "relation", "group_key", "created_at",
                 "triage_state", "reviewed_at", "raw_snapshot")

    def __init__(self, id, external_id, external_order_no, order_id, sync_status,
                 place_order_status, relation, group_key, created_at, triage_state,
                 reviewed_at, raw_snapshot):
        self.id = id
        self.external_id = external_id
        self.external_order_no = external_order_no
        self.order_id = order_id
        self.sync_status = sync_status
        self.place_order_status = place_order_status
        self.relation = relation
        self.group_key = group_key
        self.created_at = created_at
        self.triage_state = triage_state
        # 확인할 집과 발주확인이 아직인 집을 한 번에 읽은 뒤 이 값으로 가른다.
        self.reviewed_at = reviewed_at
        self.raw_snapshot = raw_snapshot


#: 얇은 연결 줄에 싣는 칸. 맨 끝에 :func:`_snapshot_projection` 이 만든 줄인 원본이 붙는다.
_THIN_COLUMNS = (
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
)

#: 줄인 원본에 통째로 남기는 취소 · 반품 · 교환 덩이. 읽는 쪽(``claim_blocks``)의 이름표에서 만든다.
#: 하나라도 빠지면 배지에서만 클레임이 없는 것으로 보인다. ``beforeClaim`` 은 네이버가 옛 클레임 칸 대신 주는 자리다.
SNAPSHOT_PROJECTION_BLOCK_KEYS = tuple(dict.fromkeys(
    tuple(CLAIM_BLOCK_KEYS) + tuple(RETURN_BLOCK_KEYS)
    + ("currentClaim", "beforeClaim")))

#: 줄인 원본에 남기는 맨 위 칸 전부. ``delivery`` 가 없으면 배지에서 반품 대기가 늘 0 이 된다.
SNAPSHOT_PROJECTION_KEYS = ("order", "productOrder", "delivery") + SNAPSHOT_PROJECTION_BLOCK_KEYS


def _snapshot_projection(db, raw=None):
    """상태를 가리는 데 필요한 자리만 담은 줄인 원본을 만드는 SQL 식.

    원본과 같은 모양이라 뒤의 함수들이 원본을 읽을 때와 똑같이 읽는다. 상태를 가리는 함수를 따로 두면 배지와 목록의 수가
    갈라진다. ``COALESCE`` 는 ``productOrder`` 없이 평평하게 온 원본을 ``unwrap_detail`` 처럼 읽는다.
    제품 이름 · 금액처럼 화면에 보여 주기만 하는 값은 싣지 않는다.

    Args:
        db: DB 세션.
        raw: 원본 식. 안 주면 ``raw_snapshot`` 칸이다. 식이 원본을 스무 번 넘게 읽으니 :func:`_fetch_links` 는 한 번만
            풀어 둔 사본을 넘긴다(:func:`thin_snapshot_statement`).

    Returns:
        SQL 식. PostgreSQL 이 아니면 ``raw_snapshot`` 칸 그대로다.
    """
    bind = db.get_bind()
    if getattr(getattr(bind, "dialect", None), "name", "") != "postgresql":
        return ExternalOrderLink.raw_snapshot
    raw = ExternalOrderLink.raw_snapshot if raw is None else raw
    return func.jsonb_build_object(
        "order", func.jsonb_build_object(
            "orderId", raw["order"]["orderId"],
            "claimStatus", raw["order"]["claimStatus"],
            "placeOrderStatus", raw["order"]["placeOrderStatus"]),
        "productOrder", func.jsonb_build_object(
            "shippingAddress", func.coalesce(raw["productOrder"]["shippingAddress"],
                                             raw["shippingAddress"]),
            "claimStatus", func.coalesce(raw["productOrder"]["claimStatus"],
                                         raw["claimStatus"]),
            "claimType", func.coalesce(raw["productOrder"]["claimType"],
                                       raw["claimType"]),
            "placeOrderStatus", func.coalesce(raw["productOrder"]["placeOrderStatus"],
                                              raw["placeOrderStatus"])),
        # 발송 사실과 취소 · 반품 · 교환 덩이. 빼면 배지와 목록의 답이 달라진다.
        "delivery", raw["delivery"],
        *[arg for key in SNAPSHOT_PROJECTION_BLOCK_KEYS for arg in (key, raw[key])],
    )


def _fetch_links(db, *criteria, display: bool, order_by=None, limit=None):
    """연결 줄을 읽는다. ``display`` 는 ``raw_snapshot`` 에 무엇을 담을지만 바꾼다.

    Args:
        db: DB 세션.
        *criteria: WHERE 조건.
        display: 참이면 목록에 보여 줄 값까지 담은 :class:`ListLink`, 거짓이면 상태만 가리는 :class:`_ThinLink` 를 준다.
        order_by: 정렬식 튜플.
        limit: 읽을 줄 수의 상한.

    Returns:
        연결 줄 목록.
    """
    if display:
        return fetch_list_links(db, *criteria, order_by=order_by, limit=limit)
    if getattr(db.get_bind().dialect, "name", "") == "postgresql":
        statement = thin_snapshot_statement(
            _THIN_COLUMNS, lambda raw: _snapshot_projection(db, raw), criteria,
            order_by=order_by, limit=limit)
        return [_ThinLink(*row) for row in db.execute(statement).all()]
    query = db.query(*_THIN_COLUMNS,
                     _snapshot_projection(db).label("raw_snapshot")).filter(*criteria)
    if order_by:
        query = query.order_by(*order_by)
    if limit is not None:
        query = query.limit(limit)
    return [_ThinLink(*row) for row in query.all()]


def _orders_by_id(db, links: list[ExternalOrderLink]) -> dict[int, Order]:
    """연결 줄이 가리키는 주문을 한 번에 읽어 ``{주문 id: 주문}`` 으로 준다. 없으면 빈 dict 다."""
    order_ids = [int(row.order_id) for row in links if row.order_id]
    if not order_ids:
        return {}
    return {order.id: order
            for order in db.query(Order).filter(Order.id.in_(order_ids)).all()}
