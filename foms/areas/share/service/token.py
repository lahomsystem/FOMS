"""공유 링크를 새로 만들고 며칠 뒤에 끝나는지 정한다."""

from __future__ import annotations

import datetime
import os
import secrets
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.share.schemas.token import SHARE_KINDS, _DEFAULT_TOKEN_DAYS, hash_token
from foms.core.clock import now_utc_naive
from models import OrderShareToken


def token_days() -> int:
    """공유 토큰 유효기간(일).

    Returns:
        env ``FOMS_SHARE_TOKEN_DAYS`` 의 양의 정수 값, 아니면 기본 30(사용자 결정 D3).
    """
    try:
        days = int(os.environ.get('FOMS_SHARE_TOKEN_DAYS', ''))
    except ValueError:
        return _DEFAULT_TOKEN_DAYS
    return days if days > 0 else _DEFAULT_TOKEN_DAYS


def create_share_token(
    session: Session,
    order_id: int,
    kind: str,
    created_by_user_id: Optional[int] = None,
    snapshot: Optional[dict[str, Any]] = None,
) -> tuple[OrderShareToken, str]:
    """공유 토큰 발급 — 토큰 원문은 이 반환값에서 1회만 노출된다.

    Args:
        session: DB 세션(commit 은 호출자 소관).
        order_id: 대상 주문 id.
        kind: ``SHARE_KINDS`` 중 하나('drawing'|'estimate').
        created_by_user_id: 발급 직원 id(감사 표시용, 선택).
        snapshot: estimate 전용 동결 렌더 데이터(T6 빌더 산출물, 선택).

    Returns:
        (저장된 row, 토큰 원문) 튜플. row 는 flush 되어 id 가 있다.

    Raises:
        ValueError: kind 가 ``SHARE_KINDS`` 밖일 때.
    """
    if kind not in SHARE_KINDS:
        raise ValueError(f"unknown share kind: {kind!r}")
    token = secrets.token_urlsafe(32)
    row = OrderShareToken(
        order_id=order_id,
        kind=kind,
        token_hash=hash_token(token),
        created_by_user_id=created_by_user_id,
        expires_at=now_utc_naive() + datetime.timedelta(days=token_days()),
        snapshot=snapshot,
    )
    session.add(row)
    session.flush()
    return row, token
