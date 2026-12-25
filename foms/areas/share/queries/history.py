"""고객이 본 계약서 기록을 읽는다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from foms.areas.share.schemas.history import LIST_LIMIT
from models import OrderShareSnapshot


def latest_row(session: Session, share_token_id: int) -> Optional[OrderShareSnapshot]:
    """그 링크의 가장 최근 열람 원장 행(없으면 ``None``).

    중복 판정은 **최신 행과만** 한다. 전체에서 같은 해시를 찾으면 금액이 A→B→A 로
    되돌아갔을 때 세 번째 상태가 첫 행에 흡수돼 시간축이 무너진다.

    :param session: DB 세션.
    :param share_token_id: 공유 토큰 id.
    :return: 최신 행 또는 ``None``.
    """
    return (
        session.query(OrderShareSnapshot)
        .filter(OrderShareSnapshot.share_token_id == int(share_token_id))
        .order_by(OrderShareSnapshot.id.desc())
        .first()
    )


def list_rows(session: Session, share_token_id: int, *,
              limit: int = LIST_LIMIT) -> list[OrderShareSnapshot]:
    """그 링크의 열람 원장(최신순).

    :param session: DB 세션.
    :param share_token_id: 공유 토큰 id.
    :param limit: 최대 행 수.
    :return: 원장 행 목록.
    """
    return (
        session.query(OrderShareSnapshot)
        .filter(OrderShareSnapshot.share_token_id == int(share_token_id))
        .order_by(OrderShareSnapshot.id.desc())
        .limit(int(limit))
        .all()
    )
