"""우리 주문에 붙지 않은 네이버 주문과, 그 짝을 기다리는 실측 주문을 읽는다."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import false, or_
from sqlalchemy.orm import Query, Session

from models import ExternalOrderLink, Order


def order_contacts(session: Session, order_ids: list[int]) -> list[Any]:
    """주문마다 id · 고객명 · 숫자만 남긴 전화 · 적힌 그대로의 전화."""
    return (
        session.query(Order.id, Order.customer_name, Order.erp_phone_digits, Order.phone)
        .filter(Order.id.in_(order_ids))  # perf-ok: 당일 실측분을 한꺼번에 읽음
        .all()
    )


def _unlinked_since(session: Session, since: datetime, *, channel: str) -> Query:
    return (
        session.query(ExternalOrderLink)
        .filter(ExternalOrderLink.channel == channel,
                ExternalOrderLink.order_id.is_(None),
                ExternalOrderLink.created_at >= since)
    )


def unlinked_with(session: Session, *, digits: list[str], names: list[str], since: datetime,
                  channel: str) -> list[ExternalOrderLink]:
    """전화나 받는 사람 이름이 맞는, 아직 붙지 않은 연결 줄.

    최신 줄부터 몇 개만 훑으면 지난 주문을 한꺼번에 들여온 날 정작 찾는 줄이 밀려난다. 그래서 DB 에서 바로 좁힌다.
    """
    return (
        _unlinked_since(session, since, channel=channel)
        .filter(or_(
            ExternalOrderLink.recipient_phone_digits.in_(digits) if digits else false(),
            ExternalOrderLink.orderer_phone_digits.in_(digits) if digits else false(),
            ExternalOrderLink.recipient_name.in_(names) if names else false(),
        ))
        .all()  # perf-ok: 오늘 실측한 주문 중 연결 안 된 것만 찾고 인덱스를 탄다
    )


def unlinked_without_keys(session: Session, *, since: datetime, channel: str,
                          limit: int) -> list[ExternalOrderLink]:
    """전화와 이름을 따로 옮겨 적지 않은 옛 연결 줄. 최신 것부터 ``limit`` 개까지다."""
    return (
        _unlinked_since(session, since, channel=channel)
        .filter(ExternalOrderLink.recipient_name.is_(None),
                ExternalOrderLink.recipient_phone_digits.is_(None),
                ExternalOrderLink.orderer_phone_digits.is_(None))
        .order_by(ExternalOrderLink.id.desc())
        .limit(limit)
        .all()
    )


def snapshots_by_order_no(session: Session, order_nos: set[str], *,
                          channel: str) -> list[Any]:
    """그 주문번호의 모든 연결 줄에서 주문번호와 네이버 원본."""
    return (
        session.query(ExternalOrderLink.external_order_no,
                      ExternalOrderLink.raw_snapshot)
        .filter(ExternalOrderLink.channel == channel,
                ExternalOrderLink.external_order_no.in_(sorted(order_nos)))  # perf-ok: 후보 주문번호만 한꺼번에 읽음
        .all()
    )
