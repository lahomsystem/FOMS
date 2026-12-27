"""공유 링크를 찾아 살아 있는지 가리고, 회수와 열람 횟수를 적는다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from foms.areas.share.schemas.token import VERIFY_EXPIRED, VERIFY_NOT_FOUND, VERIFY_OK, VERIFY_REVOKED, hash_token
from foms.core.clock import now_utc_naive
from models import OrderShareToken


def verify_token(
    session: Session, token: str
) -> tuple[Optional[OrderShareToken], str]:
    """토큰 원문을 검증한다(해시 조회 → 회수 → 만료 순).

    Args:
        session: DB 세션.
        token: URL 경로로 받은 토큰 원문.

    Returns:
        (row 또는 None, 상태코드). 회수·만료 판정에도 row 를 함께 반환한다
        (안내 페이지가 kind·주문 맥락을 알 수 있게). 상태코드는
        ``VERIFY_OK``/``VERIFY_NOT_FOUND``/``VERIFY_REVOKED``/``VERIFY_EXPIRED``.
    """
    row = (
        session.query(OrderShareToken)
        .filter(OrderShareToken.token_hash == hash_token(token))
        .one_or_none()
    )
    if row is None:
        return None, VERIFY_NOT_FOUND
    if row.revoked_at is not None:
        return row, VERIFY_REVOKED
    if row.expires_at <= now_utc_naive():
        return row, VERIFY_EXPIRED
    return row, VERIFY_OK


def revoke_token(row: OrderShareToken) -> None:
    """토큰 회수 — ``revoked_at`` 을 찍는다(멱등: 최초 회수 시각 보존).

    Args:
        row: 대상 토큰 row(commit 은 호출자 소관).
    """
    if row.revoked_at is None:
        row.revoked_at = now_utc_naive()


def record_view(row: OrderShareToken) -> None:
    """열람 1회 기록 — ``view_count`` 증가 + ``last_viewed_at`` 갱신.

    Args:
        row: 대상 토큰 row(commit 은 호출자 소관).
    """
    row.view_count = (row.view_count or 0) + 1
    row.last_viewed_at = now_utc_naive()
