"""지금 요청의 DB 세션."""

from __future__ import annotations

from sqlalchemy.orm import scoped_session

from db import get_db as _get_db
from foms.core.company import current_company

__all__ = ["get_db"]


def get_db() -> scoped_session:
    """지금 요청의 DB 세션을 돌려준다.

    등록되지 않은 회사 번호면 세션을 내주지 않는다. 회사를 따로 넣지 않았으면 1번 회사로 본다.

    Raises:
        LookupError: 지금 회사가 등록되지 않은 번호일 때.
    """
    current_company()
    return _get_db()
