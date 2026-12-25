"""모두 다시 읽기의 대상과 진행을 셈할 값을 읽는다.

``state_key`` 는 연결 줄의 ``triage_state`` 안에서 다시 읽은 기록이 든 칸 이름이다.
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy.engine import Row
from sqlalchemy.orm import Session

from models import ExternalOrderLink, SecurityLog, User


def refresh_stamps(session: Session, *, channel: str, state_key: str,
                   order_nos: Optional[list[str]]) -> list[Row]:
    """상품주문마다의 ``(바깥 주문번호, 다시 읽은 시각)``. ``order_nos`` 가 ``None`` 이면 모든 집을 읽는다."""
    refreshed_at = ExternalOrderLink.triage_state[state_key]["refreshed_at"].as_string()
    query = (session.query(ExternalOrderLink.external_order_no, refreshed_at)
             .filter(ExternalOrderLink.channel == channel,
                     ExternalOrderLink.external_order_no.isnot(None)))
    if order_nos is not None:
        query = query.filter(ExternalOrderLink.external_order_no.in_(order_nos))
    return query.all()  # perf-ok: 글자 칸 둘만 읽는다. 관리자 화면만 부른다


def last_request(session: Session, action: str, *, since: datetime, until: datetime) -> Optional[Row]:
    """그 사이에 남은 마지막 요청 기록의 ``(시각, 누른 사람, 내용)``. 없으면 ``None``."""
    return (session.query(SecurityLog.timestamp, SecurityLog.user_id, SecurityLog.detail)
            .filter(SecurityLog.action == action,
                    SecurityLog.timestamp >= since,
                    SecurityLog.timestamp <= until)
            .order_by(SecurityLog.timestamp.desc(), SecurityLog.id.desc())
            .first())  # perf-ok: (timestamp, id) 색인으로 몇 분 치만 본다


def user_name(session: Session, user_id: int) -> Optional[str]:
    """직원 이름. 없는 번호면 ``None``."""
    return session.query(User.name).filter(User.id == user_id).scalar()


def refresh_axes(session: Session, *, channel: str, state_key: str) -> list[Row]:
    """상품주문마다 다시 읽을지 가리는 데 쓰는 값.

    네이버 원본(``raw_snapshot``)은 읽지 않는다. 칸 하나만 꺼내도 줄마다 큰 값을 통째로 읽어 수십 배 느려진다.

    Returns:
        ``(id, 바깥 주문번호, 수집 시각, 주문 상태, 클레임 상태, 다시 읽은 시각)`` 목록.
    """
    saved = ExternalOrderLink.triage_state[state_key]
    return (session.query(ExternalOrderLink.id,
                          ExternalOrderLink.external_order_no,
                          ExternalOrderLink.created_at,
                          ExternalOrderLink.product_order_status,
                          saved["last_status"].as_string(),
                          saved["refreshed_at"].as_string())
            .filter(ExternalOrderLink.channel == channel,
                    ExternalOrderLink.external_order_no.isnot(None))
            .all())  # perf-ok: 작은 칸만 읽는다. 관리자가 눌렀을 때만 부른다


def order_statuses_in_snapshots(session: Session, link_ids: list[int]) -> dict[int, str]:
    """연결 줄마다 네이버 원본에 적힌 주문 상태. 원본에도 없으면 빈 글자다."""
    nested = ExternalOrderLink.raw_snapshot["productOrder"]["productOrderStatus"].as_string()
    flat = ExternalOrderLink.raw_snapshot["productOrderStatus"].as_string()
    rows = (session.query(ExternalOrderLink.id, nested, flat)
            .filter(ExternalOrderLink.id.in_(link_ids))  # perf-ok: 상태를 옮겨 적지 않은 줄만 읽는다
            .all())
    return {int(link_id): (nested_status or flat_status or "") for link_id, nested_status, flat_status in rows}
