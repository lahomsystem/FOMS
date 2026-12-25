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
    """이력 표의 페이지·묶음 키 — 확인 큐와 **같은 정의**(주문번호·수취인 전화·주소).

    값은 수집 시점에 ``group_key`` 컬럼에 복사해 둔다. 주소는 ``raw_snapshot`` 안에서
    파이썬으로 조립해야 나오므로 SQL 이 못 세기 때문이다(:func:`_group_key_col`).

    컬럼이 비면 예전 규칙(주문번호)으로 떨어진다 — 이 컬럼이 생기기 전 행과 backfill 전
    행을 위한 폴백이다. 정확도는 예전만 못해도 화면은 죽지 않는다.
    """

    return resolve_group_key(link)


def _group_key_col():
    """이력 표의 묶음 키 SQL 식 — 파이썬 :func:`_history_group_key` 와 같은 규칙.

    총계·상태별 건수·페이지 키가 **모두 같은 식**을 써야 숫자가 갈리지 않는다.
    식 자체는 nav 뱃지와도 공유한다(`grouping` 모듈) — 두 벌로 갈라지면 지금 고친
    "화면마다 집 수가 다르다" 결함이 그대로 재발한다.

    Returns:
        묶음키(없으면 주문번호, 그것도 없으면 ``link:<id>``) 라벨 ``gk`` 컬럼 식.
    """

    return group_key_expression()


def _linked_order_trashed_clause() -> ColumnElement[bool]:
    """링크가 가리키는 주문이 **휴지통**인가 — 이력 칩 `주문 만듦` 에서 빼는 술어 (2026-11-12).

    행 배지(:func:`_history_foms_state`)는 휴지통 주문을 `주문 접음` 이라 말하는데, 칩은
    ``sync_status == 'LINKED'`` 만 세서 같은 집을 `주문 만듦` 에 넣었다(운영 #6098 정광호:
    행은 접음, 칩은 만듦 2주문). 휴지통 판정은 :func:`orders.state_axes.read_deleted` 와 같다
    (``deleted_at`` 또는 legacy ``status='DELETED'``).
    """

    return exists().where(
        Order.id == ExternalOrderLink.order_id,
        or_(Order.deleted_at.isnot(None), Order.status == "DELETED"),
    )


def _status_group_counts(db, *, find: str = "",
                         mine_user_id: Optional[int] = None) -> dict[str, int]:
    """상태별 **묶음 수**를 센다 — 필터 버튼 숫자를 표 총계와 같은 단위로 맞춘다.

    링크 행으로 세면 "전체 36 · 수집됨(주문 전) 102" 처럼 부분이 전체보다 커 보인다
    (2026-08-19 스테이징 실화면). 필터는 "그 상태 링크가 하나라도 있는 집"을 고르므로
    (:func:`_link_rows`), 숫자도 같은 술어로 세야 한다 — ``(묶음키, 상태)`` 쌍을 한 번씩만
    세면 정확히 그 값이다.

    Args:
        db: 요청 스코프 DB 세션.
        find: 이력 탭 찾기 낱말(:func:`_history_find_clause`). 목록을 좁히면 칩 숫자도
            함께 좁혀야 한다 — 3주문만 보이는 화면에서 칩이 743주문이라고 말하면
            사람은 나머지 740을 찾아 헤맨다(칩 단위 불일치와 같은 실패 모양).

    Returns:
        ``{상태: 그 상태 링크를 하나 이상 가진 묶음 수}`` (VALID_STATUSES 전 키 포함).
    """

    key_col = _group_key_col()
    # 휴지통 주문에 붙은 LINKED 는 `주문 만듦` 이 아니다 — 행 배지(`주문 접음`)와 같은 판정.
    # 칩이 없는 값(``CLOSED``)으로 접어 아래 루프가 세지 않게 한다(쿼리 1회 유지).
    status_col = case(
        (and_(ExternalOrderLink.sync_status == "LINKED", _linked_order_trashed_clause()),
         "CLOSED"),
        else_=ExternalOrderLink.sync_status,
    )
    query = (
        db.query(key_col, status_col)
        .filter(ExternalOrderLink.channel == "NAVER")
    )
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id)
    pairs = query.group_by(key_col, status_col).all()
    counts = {name: 0 for name in VALID_STATUSES}
    for _key, link_status in pairs:
        if link_status in counts:
            counts[link_status] += 1
    return counts


def _place_pending_clause():
    """'발주확인 전' 조건 — 완료값이 아니거나 아직 모르는(NULL) 링크.

    ``raw_snapshot`` (JSONB) 대신 ``place_order_status`` 컬럼을 본다. JSONB 로 필터하면
    인덱스 없는 스캔이 되고, 그건 이 저장소의 hot path 금지 규칙이다(T16-B).
    """

    return or_(ExternalOrderLink.place_order_status.is_(None),
               ExternalOrderLink.place_order_status.notin_(CONFIRMED_PLACE_VALUES))


def _place_pending_group_count(db, *, find: str = "",
                               mine_user_id: Optional[int] = None) -> int:
    """'발주확인 전' 묶음 수 — 필터 버튼 숫자(다른 버튼과 같은 집 단위).

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        발주확인이 아직인 링크를 하나 이상 가진 묶음 수.
    """
    key_col = _group_key_col()
    query = (
        db.query(key_col)
        .filter(ExternalOrderLink.channel == "NAVER", _place_pending_clause())
    )
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id)
    return query.group_by(key_col).count()


def _dispatch_pending_clause() -> ColumnElement[bool]:
    """'발송처리 전' 조건 — **정본은 서비스 계층**이다.

    본문은 :func:`foms.services.integrations.naver_commerce.bulk_dispatch.dispatch_pending_clause`
    로 옮겼다(2026-08-31, NAVER-BULKDISPATCH-01 T1). 일괄 발송처리 선별이 같은 술어를
    써야 하는데, 서비스가 web 을 import 할 수는 없어서다. 여기 한 벌을 더 적으면 두 술어가
    갈라지고, 그건 화면 큐(우리 표식만)와 워커(두 신호)가 이미 어긋나 있던 결함과 같은
    모양이다.

    이 이름을 남겨 두는 이유: 이력 탭 칩과 **부분 인덱스 조건식 일치 계약 테스트**가
    이 자리에서 import 한다.

    Returns:
        SQLAlchemy 불리언 식(``and_`` 두 조각).
    """

    return dispatch_pending_clause()


def _dispatch_pending_group_count(db, *, find: str = "",
                                  mine_user_id: Optional[int] = None) -> int:
    """'발송처리 전' 묶음 수 — 칩 숫자(다른 칩과 **같은 집 단위**).

    링크 행으로 세면 부분이 전체보다 커 보인다(2026-08-19 스테이징 실화면). 필터는
    "그 조건 링크가 하나라도 있는 집"을 고르므로(:func:`_link_rows`) 숫자도 같은 술어로
    ``(묶음키)`` 를 한 번씩만 세야 한다.

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        발송 기록이 아직 없는 링크를 하나 이상 가진 묶음 수.
    """
    key_col = _group_key_col()
    query = (
        db.query(key_col)
        .filter(ExternalOrderLink.channel == "NAVER", _dispatch_pending_clause())
    )
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id)
    return query.group_by(key_col).count()


def _relation_clause() -> ColumnElement[bool]:
    """추가결제·재결제 링크 조건 — 관계 컬럼 하나로 끝난다(JSONB 를 안 탄다).

    값은 ``CheckConstraint`` 가 이미 막는 닫힌집합이라 그대로 센다.

    Returns:
        SQLAlchemy 불리언 식(``relation IN ('ADDON','REPAY')``).
    """
    return ExternalOrderLink.relation.in_(("ADDON", "REPAY"))


def _relation_group_count(db, *, find: str = "",
                          mine_user_id: Optional[int] = None) -> int:
    """추가결제·재결제 묶음 수 — 칩 숫자(다른 칩과 같은 집 단위).

    Args:
        db: 요청 스코프 DB 세션.

    Returns:
        ``relation`` 이 ADDON·REPAY 인 링크를 하나 이상 가진 묶음 수.
    """
    key_col = _group_key_col()
    query = (
        db.query(key_col)
        .filter(ExternalOrderLink.channel == "NAVER", _relation_clause())
    )
    query = _apply_history_scope(query, find=find, mine_user_id=mine_user_id)
    return query.group_by(key_col).count()
