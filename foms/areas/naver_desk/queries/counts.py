"""워크벤치 탭마다 몇 집인지 센다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import and_, case, exists, or_
from sqlalchemy.sql.elements import ColumnElement

from foms.areas.naver.service.dispatch_targets import dispatch_pending_clause
from foms.areas.naver.service.grouping import group_key_expression, resolve_group_key
from foms.areas.naver_desk.queries.history_scope import _apply_history_scope
from foms.areas.naver_desk.schemas.labels import CONFIRMED_PLACE_VALUES, VALID_STATUSES
from models import ExternalOrderLink, Order


def _history_group_key(link: ExternalOrderLink) -> str:
    """전체 내역에서 한 집으로 묶는 열쇠. 저장된 ``group_key`` 를 쓰고, 비어 있으면 주문번호로 대신한다.

    주소까지 넣은 열쇠는 원본에서 조립해야 나와 SQL 로 셀 수 없다. 그래서 수집할 때 칸에 적어 둔다.
    """
    return resolve_group_key(link)


def _group_key_col():
    """한 집으로 묶는 열쇠의 SQL 식. :func:`_history_group_key` 와 같은 규칙이다.

    전체 수 · 상태별 수 · 쪽 나누기 · 메뉴 배지가 모두 이 식을 써야 화면마다 집 수가 같다.

    Returns:
        묶음 열쇠(없으면 주문번호, 그것도 없으면 ``link:<id>``). 이름은 ``gk`` 다.
    """
    return group_key_expression()


def _linked_order_trashed_clause() -> ColumnElement[bool]:
    """연결된 주문이 휴지통에 있는지 보는 조건.

    줄의 배지(:func:`_history_foms_state`)가 휴지통 주문을 `주문 접음` 이라 부르므로, `주문 만듦` 을 셀 때 이 조건으로 뺀다.
    휴지통인지는 :func:`orders.state_axes.read_deleted` 와 똑같이 본다(``deleted_at`` 이 있거나 ``status`` 가 ``DELETED``).
    """
    return exists().where(
        Order.id == ExternalOrderLink.order_id,
        or_(Order.deleted_at.isnot(None), Order.status == "DELETED"),
    )


def _status_group_counts(db, *, find: str = "",
                         mine_user_id: Optional[int] = None,
                         mine_is_freelancer: bool = False) -> dict[str, int]:
    """수집 상태마다 몇 집인지 센다.

    단추를 누르면 그 상태의 연결 줄이 하나라도 있는 집이 나오므로(:func:`_link_rows`) 숫자도 집으로 센다. 연결 줄로 세면
    부분이 전체보다 커 보인다.

    Args:
        db: DB 세션.
        find: 찾는 말. 목록과 같은 말로 좁혀야 숫자가 목록과 맞는다.
        mine_user_id: 내 것만 볼 때 그 사용자 id.
        mine_is_freelancer: 그 사용자가 프리랜서인지.

    Returns:
        ``{상태: 집 수}``. :data:`VALID_STATUSES` 의 상태가 모두 들어 있다.
    """
    key_col = _group_key_col()
    # 휴지통 주문에 붙은 줄은 단추가 없는 값(``CLOSED``)으로 바꿔 아래에서 세지 않는다. 조회는 한 번으로 끝난다.
    status_col = case(
        (and_(ExternalOrderLink.sync_status == "LINKED", _linked_order_trashed_clause()),
         "CLOSED"),
        else_=ExternalOrderLink.sync_status,
    )
    query = (
        db.query(key_col, status_col)
        .filter(ExternalOrderLink.channel == "NAVER")
    )
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id,
                                 mine_is_freelancer=mine_is_freelancer)
    pairs = query.group_by(key_col, status_col).all()
    counts = {name: 0 for name in VALID_STATUSES}
    for _key, link_status in pairs:
        if link_status in counts:
            counts[link_status] += 1
    return counts


def _place_pending_clause():
    """발주확인이 아직인 연결 줄의 조건. 상태를 모르는 줄(NULL)도 아직으로 본다.

    원본(JSONB)으로 거르면 인덱스를 못 타므로 따로 적어 둔 ``place_order_status`` 칸을 본다.
    """
    return or_(ExternalOrderLink.place_order_status.is_(None),
               ExternalOrderLink.place_order_status.notin_(CONFIRMED_PLACE_VALUES))


def _place_pending_group_count(db, *, find: str = "",
                               mine_user_id: Optional[int] = None,
                               mine_is_freelancer: bool = False) -> int:
    """발주확인이 아직인 연결 줄이 하나라도 있는 집을 센다. 인자는 :func:`_status_group_counts` 와 같다."""
    key_col = _group_key_col()
    query = (
        db.query(key_col)
        .filter(ExternalOrderLink.channel == "NAVER", _place_pending_clause())
    )
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id,
                                 mine_is_freelancer=mine_is_freelancer)
    return query.group_by(key_col).count()


def _dispatch_pending_clause() -> ColumnElement[bool]:
    """발송처리가 아직인 연결 줄의 조건. 한꺼번에 발송할 집을 고를 때와 같은 조건을 쓴다.

    부분 인덱스의 조건식과 같은지 보는 시험이 이 이름을 부른다.
    """
    return dispatch_pending_clause()


def _dispatch_pending_group_count(db, *, find: str = "",
                                  mine_user_id: Optional[int] = None,
                                  mine_is_freelancer: bool = False) -> int:
    """발송 기록이 아직 없는 연결 줄이 하나라도 있는 집을 센다. 인자는 :func:`_status_group_counts` 와 같다."""
    key_col = _group_key_col()
    query = (
        db.query(key_col)
        .filter(ExternalOrderLink.channel == "NAVER", _dispatch_pending_clause())
    )
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id,
                                 mine_is_freelancer=mine_is_freelancer)
    return query.group_by(key_col).count()


def _relation_clause() -> ColumnElement[bool]:
    """추가 결제나 재결제로 들어온 연결 줄의 조건."""
    return ExternalOrderLink.relation.in_(("ADDON", "REPAY"))


def _relation_group_count(db, *, find: str = "",
                          mine_user_id: Optional[int] = None,
                          mine_is_freelancer: bool = False) -> int:
    """추가 결제나 재결제 연결 줄이 하나라도 있는 집을 센다. 인자는 :func:`_status_group_counts` 와 같다."""
    key_col = _group_key_col()
    query = (
        db.query(key_col)
        .filter(ExternalOrderLink.channel == "NAVER", _relation_clause())
    )
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id,
                                 mine_is_freelancer=mine_is_freelancer)
    return query.group_by(key_col).count()
