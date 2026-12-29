"""완료 목록이 읽는 주문과 사진. 이 구역의 새 SQL 은 여기에만 둔다.

누구에게 어떤 주문을 보여 줄지도 여기서 거른다. `in_partner` 와 `only_mine` 을 빠뜨리면
남의 주문이 보이므로, 조회를 새로 만들 때는 두 함수를 꼭 거치게 한다.
"""

from __future__ import annotations

from collections.abc import Collection
from types import SimpleNamespace
from typing import Any

from sqlalchemy import ColumnElement, and_, or_
from sqlalchemy.orm import Query, Session, scoped_session

from foms.services.common.partner_order_filter import partner_order_clause
from foms.services.construction.photo_products import Uploader
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate
from foms.services.erp_permissions import build_mine_sql_filter, mine_membership_clause
from foms.services.orders.erp_policy_constants import ORDER_SETTLEMENT_ALERT_TARGET_STATUSES
from models import Order, OrderAttachment, User

__all__ = [
    "AS_CATEGORY",
    "CONSTRUCTION_CATEGORY",
    "completion_orders",
    "construction_team_ids",
    "first_chosung_candidates",
    "in_partner",
    "latest_built",
    "latest_numbered",
    "only_mine",
    "orders_in_sequence",
    "orders_of_people",
    "photo_uploaders",
    "photos_by_order",
    "with_every_word",
]

Db = Session | scoped_session

#: 완료 목록에 나오는 주문 상태. 고객 상담(CS)과 완료 · AS 단계다.
LIST_STATUSES = ("CS", *ORDER_SETTLEMENT_ALERT_TARGET_STATUSES)

CONSTRUCTION_CATEGORY = "construction"
AS_CATEGORY = "as"


def _live_orders(db: Db) -> Query:
    return db.query(Order).filter(Order.active_filter(), Order.is_erp_order.is_(True))


def in_partner(query: Query, partner_org: str) -> Query:
    """협력사를 고른 사람에게는 그 협력사 주문만 남긴다. 고르지 않았으면 그대로 둔다."""
    return query.filter(partner_order_clause(partner_org)) if partner_org else query


def only_mine(query: Query, user: User | None, *, mine_only: bool) -> Query:
    """'내 것만' 보는 사람에게는 자기가 맡은 주문만 남긴다.

    맡은 주문을 가릴 이름도 번호도 없는 사람에게는 한 건도 주지 않는다.
    """
    if not mine_only or not user:
        return query
    mine = build_mine_sql_filter(user)
    if not mine:
        return query.filter(Order.id == -1)
    return query.filter(mine_membership_clause(mine, scope_conds=[query.whereclause]))


def orders_of_people(db: Db, user: User | None, *, mine_only: bool, partner_org: str) -> Query:
    """단계를 가리지 않고, 이 사람이 볼 수 있는 주문을 모두 고른다."""
    return only_mine(in_partner(_live_orders(db), partner_org), user, mine_only=mine_only)


def completion_orders(db: Db, remake_open: ColumnElement[bool]) -> Query:
    """완료 목록에 나올 주문을 고른다. 다시 만들고 있는 주문은 단계와 상관없이 넣는다.

    Args:
        db: DB 세션.
        remake_open: 다시 만드는 일이 아직 끝나지 않은 주문을 가리는 조건.
    """
    return db.query(Order).filter(
        Order.active_filter(),
        Order.is_erp_order.is_(True),
        or_(Order.status.in_(LIST_STATUSES), remake_open),
    )


def latest_numbered(query: Query, limit: int) -> list[Order]:
    """주문 번호가 큰 것부터 `limit` 건을 읽는다."""
    return query.order_by(Order.id.desc()).limit(limit).all()


def latest_built(query: Query, limit: int) -> list[Order]:
    """시공일이 늦은 것부터 `limit` 건을 읽는다.

    번호순으로 자르면 옛 번호로 늦게 시공한 주문이 목록에서 빠진다.
    """
    return query.order_by(Order.erp_construction_date.desc().nullslast(), Order.id.desc()).limit(limit).all()


def with_every_word(query: Query, words: list[str]) -> Query:
    """찾는 낱말이 모두 들어 있는 주문만 남긴다. 낱말의 차례는 보지 않는다."""
    return query.filter(and_(*[erp_order_dashboard_search_predicate(f"%{word}%", raw_query=word) for word in words]))


def first_chosung_candidates(query: Query, limit: int) -> list[SimpleNamespace]:
    """초성을 맞춰 볼 주문을 번호가 큰 것부터 `limit` 건 읽는다.

    주문 문서는 손님 자리만 가져온다. 주문과 이름이 같은 칸을 두어 주문처럼 쓸 수 있다.
    """
    rows = (
        query.with_entities(
            Order.id, Order.customer_name, Order.phone, Order.erp_phone_digits,
            Order.product, Order.address, Order.manager_name,
            Order.structured_data["parties"]["customer"].label("customer_branch"),
        )
        .order_by(Order.id.desc())
        .limit(limit)
        .all()
    )
    return [
        SimpleNamespace(
            id=row.id,
            customer_name=row.customer_name,
            phone=row.phone,
            erp_phone_digits=row.erp_phone_digits,
            product=row.product,
            address=row.address,
            manager_name=row.manager_name,
            structured_data={"parties": {"customer": row.customer_branch}},
        )
        for row in rows
    ]


def orders_in_sequence(query: Query, order_ids: list[int]) -> list[Order]:
    """`order_ids` 에 적힌 주문을 적힌 차례대로 읽는다. 그사이 없어진 주문은 뺀다."""
    if not order_ids:
        return []
    by_id = {order.id: order for order in query.filter(Order.id.in_(order_ids)).all()}
    return [by_id[order_id] for order_id in order_ids if order_id in by_id]


def photos_by_order(db: Db, order_ids: list[int]) -> dict[int, list[OrderAttachment]]:
    """주문마다 올린 사진을 모은다. 시공 사진이 앞에, AS 사진이 뒤에 오고 저마다 올린 차례를 지킨다."""
    photos = (
        db.query(OrderAttachment)
        .filter(
            OrderAttachment.order_id.in_(order_ids),
            OrderAttachment.category.in_((CONSTRUCTION_CATEGORY, AS_CATEGORY)),
        )
        .order_by(OrderAttachment.order_id, OrderAttachment.created_at.asc())
        .all()
    )
    grouped: dict[int, list[Any]] = {}
    for photo in sorted(photos, key=lambda photo: photo.category != CONSTRUCTION_CATEGORY):
        grouped.setdefault(photo.order_id, []).append(photo)
    return grouped


def photo_uploaders(db: Db, user_ids: Collection[int]) -> dict[int, Uploader]:
    """시공 사진을 올린 사람의 이름과 시공팀인지를 찾는다. 볼 사람이 없으면 DB 를 읽지 않는다."""
    if not user_ids:
        return {}
    rows = db.query(User.id, User.name, User.username, User.team).filter(User.id.in_(user_ids)).all()
    return {row.id: Uploader(row.name or row.username or "", row.username or "", row.team == "CONSTRUCTION")
            for row in rows}


def construction_team_ids(db: Db, user_ids: Collection[int]) -> set[int]:
    """`user_ids` 가운데 시공팀 사람의 번호만 남긴다. 볼 사람이 없으면 DB 를 읽지 않는다."""
    if not user_ids:
        return set()
    return {row[0] for row in db.query(User.id).filter(User.id.in_(user_ids), User.team == "CONSTRUCTION").all()}
